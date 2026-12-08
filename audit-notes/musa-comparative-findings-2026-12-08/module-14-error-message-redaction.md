# Módulo 14 — Redação de mensagens de erro do EventBus

**Data:** 2026-12-08
**Branch de trabalho:** `fix/musa-comparative-findings-2026-12-08`
**Base:** módulos 01–13 (branch da Musa em `499e1166`); corrige o módulo 13
**Commit correspondente:** `75617c1c7eef0c0d3b2af305225929f965263c10` (push único final, módulo 14, 2026-12-08)

## Problema original

O módulo 13 fechou o journal do payload — recusas viraram só metadados,
`.failures` e o retorno de `retry_failed()` devolvem visões redigidas, o
snapshot exclui falhas de conteúdo não-PUBLIC e a restauração descarta
payload secreto. Mas a afirmação do relatório do módulo 13 ("nenhum
payload secreto acessível por recusas, snapshots ou recuperação") era
FALSA enquanto `error_message` carregasse `str(exc)` sem redação: um
handler pode lançar uma exceção que inclua coordenadas, conteúdo do
payload, estado próprio ou qualquer dado de missão, e a propriedade
`failures` devolvia o evento redigido e ao mesmo tempo expunha o segredo
na mensagem de erro. O segredo entrava pelo texto da exceção — não pelo
evento.

## Causa técnica

Revalidado linha por linha em `src/neural_link_game/engine/events.py`
(antes deste módulo):

1. **Texto cru da exceção no registro** (linha ~480): `_deliver`
   appendava `DispatchFailure(..., error_message=str(exc))` no `except`
   da entrega. `str(exc)` é texto livre arbitrário do handler: pode
   citar o payload (`f"não consegui processar {event.payload!r}"`),
   coordenadas do estado do handler (`"falhou na célula (137, 211)"`)
   ou dados de missão (`"goal_distance 307"`).
2. **Exposição em todas as superfícies**: o registro ia para a
   propriedade `.failures` (visão redigida do *evento*, mas com a
   mensagem intacta), para `to_dict()` / `failures_snapshot()` (falhas
   de conteúdo PUBLIC entram no snapshot com o evento inteiro — e a
   mensagem junto) e para o retorno de `retry_failed()`. Redigir o
   evento sem redigir a mensagem deixava o segredo em todas elas.
3. **Nome de handler por repr** (linhas ~460, ~478, ~518): `handler_name`
   usava `getattr(handler, "__qualname__", repr(handler))` — e o
   `repr(handler)` era avaliado **ansiosamente** como default do
   `getattr`, em todo despacho. Verificado empiricamente: instâncias
   chamáveis e `functools.partial` **não têm** `__qualname__`, então o
   fallback é o caminho normal para eles, não uma raridade. O repr de
   um `partial` inclui os argumentos vinculados
   (`functools.partial(<function f at 0x...>, 137, 211)`); o de uma
   instância chamável pode incluir qualquer atributo. O nome ainda
   carregava endereço de memória — não determinístico e impossível de
   casar após restauração de snapshot.
4. **Restauração confiava no texto livre do snapshot**: `_failure_from_dict`
   copiava `str(item["error_message"])` e `str(item["handler_name"])`
   sem validar — um snapshot legado (módulos 10/13, que gravavam
   `str(exc)`) ou artesanal ressuscitava o segredo no registro
   restaurado. `ContentRefusal.from_dict` fazia o mesmo com a mensagem
   de recusa (que, na prática, já era só rótulos — mas nada no código
   garantia isso para registros artesanais).
5. **Mensagens de recusa**: verificadas e **seguras** — a mensagem é
   montada só com rótulos de classe (`conteúdo X excede...; classe
   declarada Y; handler permite Z`), sem nenhuma interpolação de
   payload ou consequence. Nenhum outro ponto de montagem de mensagem
   de recusa existe no arquivo. `event_name`, `tick` e `sequence` são
   metadados de roteamento/identidade (o nome é a chave de assinatura;
   tick/sequência são inteiros) — não carregam conteúdo; a limitação
   conhecida de identificadores de envelope não classificados (módulos
   10/13) continua valendo para eles e não é reaberta aqui.

## Solução implementada

### 1. Política de mensagens de erro: estruturada, nunca texto livre

A mensagem de erro exposta é construída **só de metadados
estruturados** (`_structured_error_message`, em `events.py`):

```text
RuntimeError em <handler> ao entregar <evento>
(sequência N, tick T; classe declarada public, conteúdo mission_secret)
```

**O que é preservado e por quê** — tipo da exceção (identifica a
natureza da falha), identificação do handler (localiza quem falhou),
nome do evento, sequência e tick (localizam a entrega exata) e classes
declarada/de conteúdo (contexto de autorização da entrega). É o
diagnóstico suficiente para localizar a falha e decidir o retry sem ler
nenhum conteúdo.

**O que é redigido e por quê** — o texto livre da exceção (`str(exc)`),
descartado, não redigido. A decisão foi avaliada, não automática: a
alternativa considerada (redigir o texto com `_scrub_free_text` e
manter o que classificasse PUBLIC via `classify_payload`, reutilizando
a política do módulo 01) foi **rejeitada com contraexemplo concreto**
— as regras de texto do módulo 01 redigem pares de coordenadas
delimitados ou rotulados, mas um número isolado (`"goal_distance 307"`),
uma coordenada sem delimitadores (`"137 211"`) ou uma palavra da
denylist passam como PUBLIC. Redigir o texto seria provar conteúdo com
um classificador que não cobre o caso; o teste 2 deste módulo prova
que esses dois casos vazariam sob a política de redação. Não foi criada
segunda classificação divergente: a classificação continua sendo a do
módulo 01 (ela decide a classe do conteúdo que vai para a mensagem e
para a redação por metade do evento); o que muda é que texto livre de
exceção não é classificado para exposição — é descartado.

**Nenhum canal restrito para o texto completo.** Não existe, no
barramento, canal legível só por quem tem autorização para o conteúdo:
toda superfície que poderia guardar o texto (propriedade, snapshot,
retorno de retry) é legível sem autorização. Por isso nenhum canal foi
inventado — o texto completo não é guardado em lugar nenhum do
barramento. Quem depura a falha do handler a reproduz no barramento
vivo, onde a exceção é observável no ponto do raise. O texto também não
é guardado na fila interna de retry: o registro interno é o mesmo
`DispatchFailure` das superfícies expostas, então guardar o texto ali
seria guardá-lo em todas elas.

### 2. Nome de handler seguro, sem repr (`_handler_name`)

- `__qualname__` quando existe e é texto (funções, métodos, classes);
- instância chamável: `__qualname__` do tipo (o nome da classe);
- `functools.partial`: `partial(<qualname do embrulhado>)` — os
  argumentos vinculados nunca entram, e o nome continua dizendo qual
  função falhou;
- `repr(handler)` nunca é chamado: nem o valor nem o efeito colateral
  entram no registro (o código antigo o avaliava ansiosamente em todo
  despacho).
- O nome é determinístico (sem endereço de memória): o retry continua
  encontrando o handler pelo nome — inclusive após restauração, o que o
  repr com endereço não permitia.

Aplicado nos três pontos que usavam o padrão antigo: construção da
recusa e da falha em `_deliver` e casamento de handler em
`retry_failed()`.

### 3. Restauração não confia em texto livre do snapshot

- `_failure_from_dict` reconstrói `error_message` a partir dos
  metadados do registro (tipo, handler, evento, classes) e valida o
  nome com `_handler_name_from_record`: só é mantido se tiver forma de
  qualname (segmentos identificadores ou `<...>` sem espaços, como
  `<lambda>`/`<locals>`, com embrulho `partial(...)` permitido); caso
  contrário vira `"unknown"`. O texto armazenado é descartado. Nomes
  qualname legítimos são preservados, então o retry após restauração
  continua funcionando.
- `ContentRefusal.from_dict` reconstrói a mensagem a partir dos campos
  (classe declarada, classe do conteúdo, conjunto permitido) com
  `_refusal_message` — idempotente para registros bem formados (o
  formato é o mesmo desde o módulo 10) e sanitizante para registros
  artesanais — e valida o nome do handler da mesma forma. A leitura de
  snapshots legados do módulo 10 (recusa com o evento embutido) continua
  extraindo classe do conteúdo e conjunto permitido da mensagem antiga
  antes da reconstrução.

### 4. Mensagem de recusa: formato mantido, construção centralizada

A mensagem de recusa já era só rótulos de classe; o formato não mudou
(nenhum teste existente depende de mudá-lo, e o parser legado de
`from_dict` o lê por regex). A montagem foi centralizada em
`_refusal_message()` e reutilizada na construção em `_deliver` e na
reconstrução em `from_dict` — um só formato, sem duplicação.

## Arquivos alterados/criados

| Arquivo | Alteração |
|---|---|
| `src/neural_link_game/engine/events.py` | `_handler_name()` (sem repr, com `partial`); `_structured_error_message()` (mensagem só de metadados); `_refusal_message()` (montagem canônica da recusa); `_handler_name_from_record()` + regex de forma de qualname; `_deliver` usa nome seguro e mensagem estruturada/canônica; `retry_failed()` casa handler pelo nome seguro; `_failure_from_dict()` e `ContentRefusal.from_dict()` reconstroem mensagem e validam o nome na restauração; docstrings de `DispatchFailure`/`ContentRefusal` atualizadas |
| `tests/test_musa_error_message_redaction.py` | **criado** — 11 testes |
| `audit-notes/musa-comparative-findings-2026-12-08/module-14-error-message-redaction.md` | **criado** — este documento |

Nenhum teste existente foi alterado. Nenhum outro arquivo de produção
foi tocado: `str(exc)` fora do EventBus (CLI, verificações de
integridade, `CoreService`) continua existindo em outros subsistemas e
não é escopo deste módulo (ver Limitações).

## Testes novos

`tests/test_musa_error_message_redaction.py` — 11 testes (valores
secretos distintivos 137 / 211 / 307, buscados nas formas serializadas):

1. Exceção com coordenadas e `goal_distance`: nenhuma superfície expõe
   os valores (`error_message`, `.failures`, `to_dict()`, snapshot,
   retorno de `retry_failed()`); diagnóstico preservado.
2. Números secretos **sem delimitadores** (`"goal_distance 307"`,
   `"célula 137 211"`): não expostos — o caso que a redação de texto
   não cobre e que justifica descartar o texto em vez de redigi-lo.
3. Exceção com o repr do payload secreto: visão redigida, snapshot e
   retorno do retry limpos; falha secreta segue excluída do snapshot
   (`excluded_secret_failures == 1`).
4. Handler `functools.partial` com (137, 211) vinculados: `handler_name`
   é `partial(<qualname>)`, sem os argumentos; retry continua
   encontrando o handler e entregando os valores vinculados.
5. Instância chamável com `__qualname__` bloqueado e repr com estado
   secreto: `handler_name` é o nome da classe; nada vaza.
6. Handler cujo `__repr__` explode: prova que o repr nunca é invocado
   (o código antigo o avaliava ansiosamente em todo despacho).
7. Mensagem de recusa com payload e consequence secretos: só rótulos de
   classe; campos preservados (`mission_secret`/`public`).
8. Recusa de handler parcial: nome seguro, sem argumentos vinculados.
9. Round-trip snapshot→restore com exceção secreta: registro restaurado
   limpo, diagnóstico preservado, retry funcionando após restore.
10. Snapshot legado/artesanal com `error_message` secreto e
    `handler_name` com repr: restauração reconstrói a mensagem e troca
    o nome por `"unknown"`; recusa legada reconstruída sem o segredo.
11. Regressão positiva: falha PUBLIC com mensagem limpa continua
    diagnosticável (tipo, handler, evento) e o retry funciona; o texto
    `"boom"` não é preservado nem quando limpo — por desenho.

## Testes executados

Ambiente: venv `/home/hatch/workspace/nlg-musa-venv/bin/python`,
`PYTHONPATH=src`, na worktree.

```text
PYTHONPATH=src python -m pytest -q tests/test_musa_error_message_redaction.py \
    tests/test_musa_eventbus_content_check.py tests/test_musa_eventbus_journal_redaction.py \
    tests/test_event_failure_journal.py tests/test_event_dispatch_failures.py \
    tests/test_event_envelope.py
# 55 passed

PYTHONPATH=src python -m pytest -q
# 2483 passed, 33 subtests passed
```

Suíte completa verde: **2.483 passed** (base do módulo 13: 2.472 +
11 novos), 33 subtests, 0 falhas. Também executados:
`python -m compileall -q` no arquivo tocado e `git diff --check` —
aprovados.

## Limitações restantes

1. **O texto livre da exceção não é preservado em lugar nenhum.**
   É a contrapartida intencional da política: um operador que depura
   uma falha de handler precisa reproduzi-la no barramento vivo para
   ver a mensagem original. O registro diz exatamente qual handler
   falhou, em qual evento, com qual tipo de exceção — mas não o detalhe
   da mensagem. Se no futuro existir um canal de log restrito por
   autorização (hoje não existe), o texto poderia ser registrado lá;
   inventar um agora criaria outra superfície sem guarda.
2. **A fila interna de retry guarda o evento inteiro em memória**
   (módulo 13, desenho documentado) — mas, a partir deste módulo, o
   registro interno já não carrega o texto da exceção: o segredo que
   chegava pelo `str(exc)` não está nem na fila interna.
3. **`event_name`, `tick` e `sequence` continuam expostos como
   metadados** (módulo 14 avaliou: tick/sequência são inteiros; o nome
   é a chave de roteamento e assinatura). Um produtor que codificasse B
   no nome do evento ou num identificador de envelope continuaria
   visível — é a limitação já registrada nos módulos 10/13
   (identificadores de envelope não classificados), fora do escopo
   deste módulo.
4. **`str(exc)` fora do EventBus não foi tocado**: CLI
   (`__main__.py`), verificações de integridade
   (`memory/integrity.py`, `persistence/*`), `CoreService` e exemplos
   continuam expondo texto de exceção em seus próprios canais (logs,
   issues de integridade, respostas de serviço). São outros
   subsistemas, com outras superfícies de exposição — cada um precisaria
   da sua própria avaliação de política.
5. **Nomes de handler `"unknown"` após restauração de snapshot legado
   com repr**: a falha restaurada perde o nome (e, com ele, o casamento
   no retry — o registro fica como falha restante). É a contrapartida
   intencional do fail-closed na restauração: registros do código atual
   nunca geram esse caso, porque o nome seguro já é gravado na origem.
6. **Limites herdados da política do módulo 01** (texto livre sem
   delimitadores, coordenadas por extenso, escalar único sob chave
   desconhecida): continuam valendo para a *classificação do conteúdo
   do evento* — e, portanto, para a decisão de snapshot/redação por
   metade. A política deste módulo não depende deles para a mensagem de
   erro (o texto é descartado qualquer que seja a classificação), mas a
   classe do conteúdo exibida na mensagem herda esses limites.
