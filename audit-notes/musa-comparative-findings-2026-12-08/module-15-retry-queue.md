# Módulo 15 — Fila de retry do EventBus: retenção limitada e reavaliação de autorização

**Data:** 2026-12-08
**Branch de trabalho:** `fix/musa-comparative-findings-2026-12-08`
**Base:** módulos 01–14 (branch da Musa em `75617c1c`); corrige os módulos 10/13/14
**Commit correspondente:** `45b8ae063ce93839fbd4759eeb7bb2cf9a26f965` (push único final, módulo 15, 2026-12-08)

## Problema original

Os módulos 13 e 14 fecharam o journal do payload e o texto da exceção,
mas a fila interna de retry (`EventBus._failures`, em
`src/neural_link_game/engine/events.py`) continuava com quatro problemas,
documentados como limitação nos relatórios dos módulos 13 (§ Limitações,
item 1) e 14 (§ Limitações, item 2): o evento inteiro ficava retido em
memória sem limite, e a reavaliação de autorização no retry — que o
módulo 10 afirmava existir — não cobria todos os caminhos pelos quais a
autorização pode mudar.

## Causa técnica

Revalidado linha por linha em `src/neural_link_game/engine/events.py`
(antes deste módulo) e empiricamente com sonda (valores 137/211/307):

1. **`__repr__` vazava o segredo** (linhas ~40–100, ~330–360): `WorldEvent`
   e `DispatchFailure` são `@dataclass(frozen=True, slots=True)` — o
   `__repr__` gerado inclui TODOS os campos. `repr(event)`, `str(event)`
   e `repr(failure)` de uma falha secreta retida expunham `goal_distance
   137`, `cell (211, 307)` e a consequence secreta. Qualquer log,
   depuração ou `print` da fila interna vazava. A visão redigida da
   propriedade `.failures` já estava limpa (módulo 13) — mas o repr do
   registro interno, não.
2. **`DispatchFailure.to_dict()` serializava o evento inteiro** (linha
   ~355): `"event": self.event.to_dict()` com payload e consequence
   completos. Era a última superfície serializável com o segredo: quem
   lesse o registro — ou o alimentasse num snapshot artesanal — via o
   payload. (O `to_dict()` da *visão* já era limpo, porque a visão já
   trazia o evento redigido; o do registro interno, não.)
3. **Re-assinatura com conjunto menor era ignorada** (linhas ~640–650):
   `subscribe` descartava silenciosamente a segunda assinatura do mesmo
   handler (`if not any(registered == handler ...)`). Re-assinar com
   `{PUBLIC}` depois de `{ALL}` não reduzia a autorização: o retry
   continuava entregando o evento secreto com o conjunto antigo — zero
   recusas registradas. Confirmado empiricamente: o handler foi chamado
   no retry com `goal_distance 137` após a re-assinatura menor. É o
   buraco real deste módulo: a "reavaliação de autorização no retry" do
   módulo 10 recheca o conjunto *vigente*, mas o conjunto vigente nunca
   mudava.
4. **Retenção sem limite** (linhas ~852–877): uma falha de conteúdo
   secreto ficava na fila para sempre — sem teto de tentativas (10
   retries com handler autorizado que sempre falha: ainda retida) e sem
   expiração. O caso "handler some" já saía da fila interna, mas sem
   registro: `retry_failed()` punha a falha só no retorno (`remaining`
   local, nunca de volta a `_failures`) — o segredo sumia da memória,
   mas o descarte era invisível. E a perda da autorização da classe
   *declarada* no retry também sumia silenciosamente: `_deliver`
   retornava sem registro e a falha desaparecia da fila sem rastro.

Verificado e JÁ SEGURO (não precisou de correção, só de prova): handler
removido e recriado com o mesmo qualname e autorização menor — o retry
casa pelo nome, encontra o conjunto novo e recusa (1 recusa de conteúdo
registrada, handler nunca chamado). A checagem de conteúdo do módulo 10
(`_deliver` com a classe recalculada no retry) cobre esse caminho; o que
faltava era a re-assinatura (item 3) e o registro do descarte (item 4).

## Solução implementada

### 1. Repr redigido — mesma redação por metade do módulo 13

`WorldEvent.__repr__` e `DispatchFailure.__repr__` agora mostram a visão
redigida (`_redacted_event` / `_failure_view`): cada metade (payload,
consequence) cuja classe própria não é PUBLIC vira o marcador
`{"redacted": True}`; metade PUBLIC, identidade (sequence, tick, nome,
ids, classe declarada, provenance) e diagnóstico continuam visíveis. O
formato de campos do dataclass é preservado (construído via
`dataclasses.fields`), então o repr continua parecendo o repr do
dataclass — só com o conteúdo redigido. `str(event)` herda a redação
(dataclass usa `__repr__` como `__str__`). A redação é avaliada no
momento da chamada, então um evento reclassificado depois tem o repr
coerente com a classe atual do conteúdo. `ContentRefusal` não precisou de
repr próprio: todos os seus campos já são metadados.

### 2. `to_dict()` do registro redigido

`DispatchFailure.to_dict()` serializa o evento pela visão redigida. Para
falhas de conteúdo PUBLIC a serialização continua fiel (nada é redigido)
— o snapshot e a restauração não mudam. `WorldEvent.to_dict()` NÃO foi
alterado: é a serialização fiel do evento, usada pelo produtor e pelo
`EpisodeRecorder`; a fronteira de redação é o registro de falha, não o
evento. A restauração ganhou a guarda correspondente (abaixo).

### 3. Re-assinatura atualiza a autorização vigente

`subscribe` agora SUBSTITUI o conjunto permitido quando o mesmo handler
já está registrado (na mesma posição da lista, sem mudar a ordem de
entrega): a declaração mais recente é a autorização vigente, nos dois
sentidos (reduzir e ampliar). Nenhum código de produção assina o mesmo
handler duas vezes (`recording.py:51` e `live_run.py:147` assinam uma vez
cada) e nenhum teste existente dependia do "primeiro vence" — a mudança
é de semântica documentada, sem teste existente alterado.

### 4. Retenção limitada — política adotada

Cada registro de falha carrega um contador `attempts` (1 na falha
inicial, +1 a cada retry falhado; viaja com o registro na visão, no
snapshot e na restauração — registros legados, sem a chave, voltam com
0). A política, para conteúdo **não-PUBLIC** (a mesma fronteira do
módulo 13):

| Situação no retry | Destino da falha secreta |
|---|---|
| Handler não existe mais | Descartada, registro `handler_missing` |
| Autorização da classe declarada perdida | Descartada, registro `authorization_lost` |
| Handler autorizado, mas falha de novo | Retida até 3 tentativas falhadas; na 3ª, descartada, registro `attempts_exhausted` |
| Handler autorizado e entrega com sucesso | Entregue, sem falha restante |

O teto de 3 tentativas falhadas (falha inicial + 2 retries) foi escolhido
porque cobre falhas transitórias — um handler quebrado, consertado e
retryado — sem reter o segredo por um handler que falha
deterministicamente. A contrapartida diagnóstica é o registro SÓ
METADADOS `SecretFailureDrop` (nome, sequência, tick, handler, classe do
conteúdo, motivo, tentativas — sem campo de evento): o descarte é
observável sem ressuscitar o segredo. Os registros vivem na propriedade
`dropped_secret_failures` e na chave `dropped_secret_failures` do snapshot
(aditiva; schema continua versão 1; snapshots antigos, sem a chave,
continuam válidos), e sobrevivem à restauração.

Falhas de conteúdo **PUBLIC não têm teto**: não carregam segredo, e o
retry após restore/re-assinatura precisa continuar funcionando. Uma
falha PUBLIC sem handler fica RETIDA na fila (antes, saía da fila no
primeiro retry com o handler ausente — o retorno a devolvia uma vez e o
bus a esquecia) e continua retryável quando o handler voltar. O retorno
de `retry_failed()` passa a ser exatamente a visão legível das falhas que
permanecem na fila (antes, incluía falhas que já não estavam mais nela).

Para registrar o descarte por perda de autorização declarada, `_deliver`
passou a devolver um desfecho (`"delivered"`, `"refused_declared"`,
`"refused_content"`, `"failed"`, `"failed_dropped"`) em vez de `None`:
é interno, só `dispatch_pending` (que ignora o retorno) e `retry_failed`
o chamam, e nenhum teste o chamava diretamente. A decisão de entrega
continua só em `_deliver`; o retorno só informa `retry_failed` do que
aconteceu. A reavaliação de autorização a cada tentativa continua sendo
a do módulo 10 (`_deliver` com o conjunto vigente e a classe do conteúdo
recalculada no retry) — este módulo garante que o conjunto vigente é de
fato o atual (item 3) e que a perda de autorização deixa rastro (item 4).

### 5. Restauração não ressuscita artefato de redação

Um registro cuja metade (payload ou consequence) é exatamente o marcador
`{"redacted": True}` veio da serialização de uma visão redigida — não é
um evento real — e é descartado na restauração: o marcador nunca vira
uma entrega ao handler. (Antes, um snapshot artesanal montado com o
`to_dict()` de uma visão redigida restaurava o marcador como evento
PUBLIC retryável e o retry o entregava ao handler.) Contrapartida
documentada: um produtor que publicasse exatamente esse payload teria a
falha descartada neste ponto — o marcador é propriedade da redação desde
o módulo 13, e nenhum produtor o publica.

### O que NÃO mudou (verificado)

- A fronteira de confiança do módulo 13: o snapshot só carrega o evento
  inteiro quando o conteúdo é PUBLIC; falhas secretas continuam
  excluídas (`excluded_secret_failures`) e a restauração continua
  descartando payload secreto de snapshots legados.
- `dispatch_pending()` continua devolvendo os eventos despachados ao
  chamador e `world.recent_events` continua legível — fronteiras fora do
  escopo, documentadas nos módulos 13/14 (ver Limitações).
- A classificação continua sendo a do módulo 01 (`classify_payload` /
  `_content_class`): nenhuma segunda classificação foi criada. A única
  duplicação continua sendo a ordem `_CLASS_RANK` (módulo 10).
- `ContentRefusal` não mudou: recusas de conteúdo continuam SÓ METADADOS.

## Arquivos alterados/criados

| Arquivo | Alteração |
|---|---|
| `src/neural_link_game/engine/events.py` | `__repr__` redigido em `WorldEvent` e `DispatchFailure`; `DispatchFailure.to_dict()` redigido + campo `attempts`; novo tipo `SecretFailureDrop` (só metadados, `to_dict`/`from_dict`); `_failure_view` preserva `attempts`; `_failure_from_dict` lê `attempts`; `subscribe` atualiza o conjunto na re-assinatura; `_deliver` devolve desfecho + teto de tentativas para conteúdo não-PUBLIC; `_record_secret_drop()`; propriedade `dropped_secret_failures`; `retry_failed()` reestruturado (retenção PUBLIC, descarte secreto com registro, retorno = fila restante); `failures_snapshot()` inclui `dropped_secret_failures`; `restore_failures_snapshot()` restaura descartes e descarta artefato de redação |
| `tests/test_musa_retry_queue.py` | **criado** — 15 testes |
| `audit-notes/musa-comparative-findings-2026-12-08/module-15-retry-queue.md` | **criado** — este documento |

Nenhum teste existente foi alterado. Nenhum outro arquivo de produção
foi tocado.

## Testes novos

`tests/test_musa_retry_queue.py` — 15 testes (valores secretos
distintivos 137 / 211 / 307, buscados nas formas serializadas):

1. Repr do evento e da falha secretos não expõe nada (`repr`, `str`,
   repr da visão, repr da propriedade, snapshot); identidade preservada
   (nome, sequência, tick, handler); o registro interno ainda guarda o
   evento (a garantia é sobre as superfícies, não sobre a memória).
2. Redação por metade no repr: payload PUBLIC visível com consequence
   secreta redigida, e vice-versa.
3. `to_dict()` do registro interno é redigido (leitura white-box de
   `bus._failures`); `attempts == 1` na falha inicial.
4. Retry não entrega a handler re-assinado com conjunto menor (o buraco
   do item 3): 1 recusa de conteúdo; a re-assinatura vale também para
   despachos futuros.
5. Retry não entrega a handler removido e recriado com mesmo qualname e
   autorização menor (prova o caminho que já era seguro).
6. Mudança de autorização entre tentativas (mesmo objeto, desinscrito e
   re-inscrito menor): recusa de conteúdo registrada, sem vazar.
7. Re-assinatura com conjunto maior restaura a entrega e mantém a ordem
   de entrega.
8. Perda da autorização da classe declarada no retry: descarte registrado
   (`authorization_lost`, SÓ METADADOS), sem recusa de conteúdo (a recusa
   declarada continua silenciosa por desenho).
9. Falha secreta sem handler autorizado: descartada no retry
   (`handler_missing`), nada retido na fila interna, nada no retorno,
   registro de descarte sem segredo; retries seguintes não duplicam o
   registro.
10. Falha PUBLIC sem handler: retida após vários retries e retryável
    quando o handler voltar.
11. Falha secreta descartada após 3 tentativas falhadas
    (`attempts_exhausted`, `attempts == 3`); o handler foi chamado
    exatamente 3 vezes.
12. Falha PUBLIC não tem teto de tentativas: retida após 5 retries
    (`attempts == 6`); o retorno do retry é a fila restante.
13. Regressão positiva: falha PUBLIC continua no snapshot com o evento
    inteiro e o contador de tentativas, e o retry funciona após restore
    e múltiplas tentativas.
14. Registro com o marcador de redação não é ressuscitado pelo restore:
    descartado, nada entregue.
15. Registros de descarte sobrevivem ao round-trip do snapshot
    (JSON limpo); snapshot antigo, sem a chave, continua válido.

## Testes executados

Ambiente: venv `/home/hatch/workspace/nlg-musa-venv/bin/python`,
`PYTHONPATH=src`, na worktree.

```text
PYTHONPATH=src python -m pytest -q tests/test_musa_retry_queue.py \
    tests/test_musa_eventbus_content_check.py tests/test_musa_eventbus_journal_redaction.py \
    tests/test_musa_error_message_redaction.py tests/test_event_failure_journal.py \
    tests/test_event_dispatch_failures.py tests/test_event_envelope.py \
    tests/test_musa_access_class.py
# 77 passed

PYTHONPATH=src python -m pytest -q
# 2498 passed, 33 subtests passed
```

Suíte completa verde: **2.498 passed** (base do módulo 14: 2.483 +
15 novos), 33 subtests, 0 falhas. Também executados:
`python -m compileall -q` no arquivo tocado e `git diff --check` —
aprovados. Sonda empírica pré-implementação (`/tmp/probe_m15.py`,
não commitada) confirmou cada lacuna antes da correção e a ausência
delas depois.

## Limitações restantes

1. **O registro interno ainda guarda o evento inteiro em memória**
   (fronteira de confiança do processo, módulos 13/14): quem obtiver
   acesso à memória do processo (ou a um dump, `deepcopy`/`pickle` da
   fila interna) vê o payload. O que este módulo garante é que **nenhuma
   superfície legível** (propriedade, retorno de retry, snapshot,
   restauração, repr, `to_dict`) o exponha — e que a retenção agora é
   limitada (teto de 3 tentativas, descarte sem handler autorizado).
2. **Falha secreta sem nenhum retry continua retida.** O bus não tem
   relógio: o descarte acontece no retry (ou no snapshot, por exclusão).
   Uma falha secreta que nunca é retryada fica na fila até que alguém
   chame `retry_failed()` — o operador dirige o retry explicitamente.
   Um TTL por tick seria arbitrário sem um "agora" no bus; é follow-up,
   não implementado aqui.
3. **Falhas de conteúdo secreto continuam perdendo o retry ao cruzar um
   snapshot** (módulo 13, contrapartida intencional): o journal persistido
   não é canal de retry para segredo. O contador `excluded_secret_failures`
   e os registros de descarte dizem quantas, não quais.
4. **O journal de recusas e de descartes continua append-only por vida
   do bus** (limitação já registrada no módulo 10, item 3): cada recusa
   e cada descarte acrescenta um registro (só metadados — o custo de
   armazenamento é pequeno, o acúmulo não foi resolvido).
5. **Fronteiras fora do escopo, documentadas como follow-up (não
   corrigidas aqui, como nos módulos 13/14):**
   - `EpisodeRecorder` (`engine/recording.py:51,186–189`): assina `"*"`
     com todas as classes e appenda `event.to_dict()` — o arquivo de
     auditoria guarda envelopes completos, sem filtro por consumidor.
   - `world.recent_events` (`engine/world.py:50–51,135`): devolve todos
     os eventos despachados (WorldEvents inteiros) a qualquer leitor
     direto; `episode.py` os consome em vários pontos sem filtro por
     consumidor.
   - `dispatch_pending()` (`engine/events.py`): devolve a tupla de
     eventos despachados ao chamador (o mundo/runner), sem filtro por
     consumidor — mesma fronteira de confiança do `recent_events`.
   - Identificadores do envelope (`actor_id`, `target_id`, `decision_id`,
     `action_id`) não são classificados (módulos 10/13/14): a redação
     cobre payload e consequence, não a identidade do envelope — e o
     repr preserva esses campos como metadados, pelo mesmo motivo.
6. **Um produtor que publicasse exatamente `{"redacted": True}` como
   payload (ou consequence) teria a falha descartada na restauração**
   (o marcador é indistinguível do artefato de redação). Nenhum produtor
   publica esse payload; o caso é contrived e está documentado aqui.
7. **Limites herdados da política do módulo 01** (texto livre sem
   delimitadores, coordenadas por extenso, escalar único sob chave
   desconhecida): continuam valendo para a *classificação do conteúdo do
   evento* — e, portanto, para a decisão de snapshot/redação por metade
   e para o teto de retenção. A política deste módulo não depende deles
   para o repr (o repr redige por classe, como a propriedade), mas a
   classe exibida herda esses limites.
