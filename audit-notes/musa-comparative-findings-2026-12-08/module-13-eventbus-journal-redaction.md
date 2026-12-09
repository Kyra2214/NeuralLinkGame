# Módulo 13 — Redação do payload secreto no journal do EventBus

**Data:** 2026-12-08
**Branch de trabalho:** `fix/musa-comparative-findings-2026-12-08`
**Base:** módulos 01–12 (branch da Musa em `077d22ed`); corrige o módulo 10
**Commit correspondente:** `08bc95e8eb117bb21434180b6a9b8e4528b6f260` (push único final, módulo 13, 2026-12-08)

## Problema original

O módulo 10 fechou a entrega — um produtor que declara PUBLIC com
`goal_distance` ou a localização de B no payload não entrega o segredo a
nenhum handler sem MISSION_SECRET — mas deixou aberto o caminho do
journal. O usuário não aprovaria a integração assim: pelo critério
"testar conteúdo, não rótulos", o módulo 10 era PARCIAL, não resolvido.

## Causa técnica

Revalidado linha por linha em `src/neural_link_game/engine/events.py`
(antes deste módulo):

1. **Recusa com o evento inteiro** (linhas ~299–306): `_deliver`
   appendava `DispatchFailure(event=event, ...)` em `_content_refusals`
   quando o conteúdo excedia a autorização do handler. O registro
   guardava o `WorldEvent` INTEIRO, payload secreto incluído.
2. **Exposição sem autorização** (linhas ~327–336): a propriedade
   `content_refusals` devolvia esses registros a qualquer leitor, sem
   checagem de autorização.
3. **Snapshot com o segredo** (linhas ~359–370): `failures_snapshot()`
   serializava os registros via `DispatchFailure.to_dict()` →
   `WorldEvent.to_dict()` (`to_dict` em `DispatchFailure` inclui
   `"event": self.event.to_dict()`; `WorldEvent.to_dict()` serializa
   `"payload": dict(self.payload)` e `consequence` completos) — o payload
   secreto ia parar no snapshot, um journal externo e recuperável.
4. **Restauração ressuscita o segredo** (linhas ~372–389):
   `restore_failures_snapshot()` reconstruía os eventos completos a
   partir do snapshot — o segredo sobrevivia à persistência/recuperação.
5. **A afirmação do relatório do módulo 10** ("nunca incluir conteúdo
   do payload no registro") valia só para `error_message`, não para o
   registro: o campo `event` do registro carregava o payload.
6. **Agravante pré-existente no mesmo arquivo** (linha ~314): o journal
   de falhas de handler (`_failures`) também guardava o evento inteiro —
   um handler que lança exceção sobre um evento de conteúdo secreto
   deixava o payload completo no journal de retry, legível via
   propriedade `.failures` e via snapshot. O retry precisa do evento
   para reentregar, então o desenho precisou distinguir a fila de retry
   transitória em memória (autorizada) do journal persistido/exposto.

## Solução implementada

### 1. Recusas de conteúdo: SÓ METADADOS

Novo tipo `ContentRefusal` (frozen dataclass, em `events.py`): `event_name`,
`sequence`, `tick`, `handler_name`, `error_type`, `error_message`,
`declared_class`, `content_class`, `allowed_classes` — **sem campo de
evento**. Uma recusa nunca precisa reentregar nada, então não há motivo
para guardar o payload. `_deliver` appenda `ContentRefusal`; a propriedade
`content_refusals` devolve `tuple[ContentRefusal, ...]`; o snapshot
serializa só os metadados (sem chave `"event"`); a restauração reconstrói
só metadados.

`ContentRefusal.from_dict` aceita ainda o formato legado do módulo 10
(recusa com o evento inteiro embutido sob `"event"`): extrai só
sequência, tick, nome e classe declarada do envelope e **descarta** o
payload e a `consequence` — snapshots antigos não ressuscitam o segredo
(classe do conteúdo e conjunto permitido são recuperados da
`error_message`, com fallback `"unknown"`/`()` quando ilegíveis).

### 2. Journal de falhas de handler: retry vivo, journal exposto redigido

A fila interna `_failures` continua guardando o `DispatchFailure` com o
evento inteiro — é transitória, em memória, e o retry precisa reentregar
o evento ao mesmo handler (que já estava autorizado; `_deliver` recheca
o conteúdo no retry, módulo 10). O que muda é tudo o que sai do bus:

- **Propriedade `.failures`**: devolve visões redigidas (`_failure_view` /
  `_redacted_event`): cada metade do evento (payload, consequence) é
  redigida **independentemente** — só a metade cuja classe própria não é
  PUBLIC vira o marcador `{"redacted": True}`; uma metade PUBLIC legítima
  continua visível. Identidade (sequence, tick, nome, ids, classe
  declarada, provenance) é preservada: é metadado, não conteúdo.
- **`retry_failed()`**: o retry em si usa a fila interna intacta (o
  handler autorizado recebe o evento real); o **retorno** (falhas
  restantes) é a visão legível redigida — o evento inteiro vai só ao
  handler, nunca ao chamador.
- **`failures_snapshot()`**: fronteira de confiança explícita — o snapshot
  é um journal externo e persistido, legível sem autorização, por isso só
  carrega o evento inteiro quando o conteúdo é PUBLIC. Falhas de conteúdo
  não-PUBLIC são **excluídas** do snapshot e contadas em
  `excluded_secret_failures` (chave aditiva; schema continua versão 1).
  O retry dessas exige o barramento vivo; um snapshot nunca é um canal
  de retry para conteúdo secreto.
- **`restore_failures_snapshot()`**: um registro de falha cujo conteúdo
  não é PUBLIC é **descartado** na restauração — snapshots legados do
  módulo 10 (ou artesanais) que tragam o evento inteiro com payload
  secreto não o ressuscitam num registro legível nem numa entrada
  retryável. Snapshots antigos sem `content_refusals` ou sem
  `excluded_secret_failures` continuam válidos (chaves ignoradas quando
  ausentes).

A fronteira é a **classe do conteúdo, não a classe declarada**: um evento
declarado MISSION_SECRET com payload de conteúdo PUBLIC continua no
snapshot com o evento inteiro (o payload em si não é secreto pelas regras
do módulo 01); um evento declarado PUBLIC com `goal_distance` no payload
é excluído/redigido. A regra é a mesma que a entrega do módulo 10 já
aplicava, estendida ao journal.

### 3. Retry legítimo PUBLIC preservado

Nada muda para falhas de conteúdo PUBLIC: o evento inteiro continua no
snapshot, a restauração o recria retryável e `retry_failed()` reentrega
— provado pelo teste de regressão positiva e pelos testes existentes de
`test_event_failure_journal.py` (intactos, sem alteração).

## Arquivos alterados/criados

| Arquivo | Alteração |
|---|---|
| `src/neural_link_game/engine/events.py` | `ContentRefusal` (só metadados, `to_dict`/`from_dict` com suporte a legado); `_redacted_event()` / `_failure_view()`; `_refusal_from_dict()`; `_deliver` registra `ContentRefusal`; `.failures` e retorno de `retry_failed()` devolvem visões redigidas; `failures_snapshot()` exclui falhas de conteúdo não-PUBLIC (`excluded_secret_failures`); `restore_failures_snapshot()` descarta falhas não-PUBLIC e recusas legadas viram metadados |
| `tests/test_musa_eventbus_content_check.py` | **alterado como mudança intencional** (ver abaixo): 1 asserção do teste 10 + docstring — o registro de recusa não tem mais campo `event` |
| `tests/test_musa_eventbus_journal_redaction.py` | **criado** — 12 testes |
| `audit-notes/musa-comparative-findings-2026-12-08/module-13-eventbus-journal-redaction.md` | **criado** — este documento |
| `audit-notes/musa-comparative-findings-2026-12-08/module-10-eventbus-content-check.md` | Adendo (módulo 13) registrando a correção do journal |
| `IMPLEMENTACAO-RESUMO.md` (nesta pasta, fora da branch) | Módulo 10: PARCIAL → RESOLVIDO (com a nota do journal); módulo 12: status com a limitação explícita; tabela e totais atualizados |

Nenhum outro teste existente foi alterado.

## Mudança intencional em teste existente

`tests/test_musa_eventbus_content_check.py`, teste 10
(`test_content_refusal_is_distinguishable_from_handler_error`): a
asserção `bus.content_refusals[0].event.payload == {"goal_distance": 5}`
**consagrava o vazamento** — era exatamente o caminho que este módulo
fecha. Substituída por asserções de ausência e de metadados:
`not hasattr(refusal, "event")`, `event_name == "x"`, `sequence == 1`,
`content_class == "mission_secret"`, `declared_class == "public"`. A
docstring do arquivo ganhou o adendo do módulo 13. Nenhum outro teste
existente precisou de alteração: os demais só usam `event_name`,
`error_type`, contagens e round-trip — todos preservados pelo novo tipo.

## Testes novos

`tests/test_musa_eventbus_journal_redaction.py` — 12 testes (valores
secretos distintivos 137 / 211 / 307, buscados nas formas serializadas):

1. Registro de recusa secreta não tem payload: `ContentRefusal`, sem
   atributo `event`, metadados completos; segredo ausente do `to_dict()`.
2. Recusa secreta nunca chega ao JSON do snapshot; `failures == []`.
3. Round-trip snapshot→restore de recusa secreta: registro restaurado
   sem campo `event`; snapshot do bus restaurado também limpo.
4. Snapshot legado do módulo 10 (recusa com o evento inteiro embutido)
   é restaurado só com metadados; o segredo não sobrevive.
5. Falha de handler sobre evento secreto: `.failures` devolve o evento
   redigido (`payload == {"redacted": True}`), segredo ausente do
   `to_dict()`; identidade preservada (sequence 1).
6. Falha de handler de conteúdo secreto é excluída do snapshot
   (`failures == []`, `excluded_secret_failures == 1`); JSON limpo.
7. Snapshot legado/artesanal com falha secreta em `failures`: a
   restauração descarta a entrada — nada retryável com o segredo.
8. Retry de entrega falha de conteúdo secreto: reentrega só ao handler
   autorizado (o PUBLIC nunca é chamado), não duplica a recusa, journal
   e snapshot limpos.
9. Retorno de `retry_failed()` (falhas restantes) é visão redigida; a
   falha permanece no journal de retry.
10. Redação por metade: payload PUBLIC visível com consequence secreta
    redigida, e vice-versa.
11. Regressão positiva: falha PUBLIC legítima continua no snapshot com
    o evento inteiro e o retry funciona após restore.
12. Snapshot misto (uma falha PUBLIC + uma secreta): a PUBLIC fica, a
    secreta é excluída e contada; restore recria só a PUBLIC.

## Testes executados

Ambiente: venv `/home/hatch/workspace/nlg-musa-venv/bin/python`,
`PYTHONPATH=src`, na worktree.

```text
PYTHONPATH=src python -m pytest -q tests/test_musa_eventbus_journal_redaction.py \
    tests/test_musa_eventbus_content_check.py tests/test_event_failure_journal.py \
    tests/test_event_dispatch_failures.py tests/test_musa_access_class.py \
    tests/test_musa_alternate_spatial_representations.py
# 52 passed

PYTHONPATH=src python -m pytest -q
# 2472 passed, 33 subtests passed
```

Suíte completa verde: **2.472 passed** (base dos módulos 09–12: 2.460 +
12 novos), 33 subtests, 0 falhas. Também executados:
`python -m compileall -q` no arquivo tocado e `git diff --check` —
aprovados.

## Limitações restantes

1. **A fila interna de retry guarda o evento inteiro em memória.**
   É o desenho documentado (o retry precisa reentregá-lo), mas é uma
   fronteira de confiança: quem obtiver acesso à memória do processo (ou
   a um dump) vê o payload. O que este módulo garante é que **nenhuma
   superfície legível** (propriedade, retorno de retry, snapshot,
   restauração) o exponha. Não há hoje expiração/poda dessa fila além do
   retry explícito.
2. **Falhas de conteúdo secreto perdem o retry ao cruzar um snapshot.**
   É a contrapartida intencional da exclusão: um journal persistido não
   é canal de retry para segredo. O contador `excluded_secret_failures`
   registra quantas foram excluídas, mas não quais — a auditoria do
   *que* falhou vive só no bus vivo (visão redigida, sem conteúdo).
3. **O journal de recusas continua append-only por vida do bus**,
   como o de falhas (limitação já registrada no módulo 10, item 3):
   cada recusa acrescenta um registro (agora só metadados — o custo de
   armazenamento caiu, o acúmulo não).
4. **Fronteiras fora do escopo, documentadas como follow-up (não
   corrigidas aqui):**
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
   - Identificadores do envelope (`actor_id`, `target_id`,
     `decision_id`, `action_id`) não são classificados (limitação já
     registrada no módulo 10, item 4): um identificador que codifique B
     não é barrado aqui nem no journal — a redação cobre payload e
     consequence, não a identidade do envelope.
5. **Limites herdados da política do módulo 01** (texto livre sem
   delimitadores, coordenadas por extenso, escalar único sob chave
   desconhecida): conteúdo que a política não classifica como segredo
   continua PUBLIC — e, portanto, continua no snapshot. A redação do
   journal é tão forte quanto a classificação que a alimenta.
