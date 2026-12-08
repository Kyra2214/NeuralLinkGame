# Módulo 19 — Identificadores e metadados do envelope

**Data:** 2026-12-08
**Branch de trabalho:** `fix/musa-comparative-findings-2026-12-08`
**Base:** módulos 01–18 (branch da Musa em `79b65ba0`; Manus em `004c4e9a`, verificado antes de implementar e antes do push)
**Commit correspondente:** `d1e16a080b0b1533c3b8051419aafc45f033fb75`

## Problema original

Os identificadores e metadados do envelope do `WorldEvent` —
`experiment_id`, `episode_id`, `actor_id`, `target_id`, `decision_id`,
`action_id`, `provenance` — não eram classificados. A redação por metade
dos módulos 13/15/16/17/18 cobria payload e consequence, mas preservava
**todos** os identificadores em claro em **todas** as superfícies
legíveis: visão autorizada padrão, `__repr__`, `to_dict()` de falha,
snapshot do journal, gravação de episódio e retorno do despacho. E a
entrega a handlers (módulos 06/10) só olhava a classe do conteúdo. Um
identificador que codificasse B atravessava todas as fronteiras que os
módulos anteriores fecharam para o payload — e a restauração de
snapshots (`WorldEvent.from_dict` + `restore_failures_snapshot`) o
reintroduzia no barramento vivo sem nenhuma checagem. Era o item 11 das
limitações do resumo de implementação e o item 3 das limitações dos
relatórios dos módulos 17/18.

## Causa técnica

Auditoria dos produtores e revalidação empírica com sonda (valores
137/211/307) antes de implementar:

1. **A visão redigida preservava os identificadores verbatim**
   (`engine/events.py:543`, antes): `_redacted_event` redigia payload e
   consequence e copiava `experiment_id`/`episode_id`/`actor_id`/
   `target_id`/`decision_id`/`action_id`/`provenance` sem olhar os
   valores. Como `authorized_event_view` (`:613`), `WorldEvent.__repr__`,
   `DispatchFailure.to_dict` e `EpisodeRecorder._record_event` passam
   todos por ela, um único ponto sem classificação vazava em todas as
   superfícies ao mesmo tempo.
2. **A entrega só olhava o conteúdo** (`_deliver`, `events.py:890`,
   antes): o teto do handler era comparado com `_content_class(event)`
   — payload + consequence. Um evento declarado PUBLIC, de conteúdo
   PUBLIC, com `target_id="cell:137:211"` era entregue inteiro a
   qualquer handler PUBLIC. A sonda confirmou: o handler PUBLIC recebeu
   o evento com o alvo secreto em claro.
3. **A restauração não classificava identificadores**
   (`WorldEvent.from_dict`, `events.py:128`, e `_failure_from_dict`,
   `:668`, antes): um snapshot legado ou artesanal com identificador
   secreto era restaurado na fila interna, e o retry o reentregava —
   de novo — sem checar o envelope.
4. **A redação em dicionário da gravação também preservava os ids**
   (`engine/recording.py:34`, antes): `redact_recorded_event` redigia
   payload/consequence de arquivos legados v1, mas deixava os
   identificadores intactos na visão de leitura.

**Produtores auditados (valores de produção, todos opacos hoje):**

| Campo | Valor em produção | Fonte |
|---|---|---|
| `experiment_id` | rótulo do chamador ou `None` | `world.configure_event_context`, `episode.py:392` |
| `episode_id` | `uuid4().hex` | `episode.py:391` |
| `actor_id` | id da entidade-indivíduo (`agent_id`) | `episode.py:1554,1592,1951,2448` |
| `target_id` | **nunca preenchido em produção** — só `publish` direto / testes / artesanal | `world.py:162` (só repassa) |
| `decision_id` / `action_id` | `"{episode_id}:decision:{n}"` / `":action:{n}"` | `episode.py:1604–1610` |
| `provenance` | `("memory-policy","collective")`, `("memory-policy","episodic")`, `("neural-output",)`, `()` | `episode.py:1556,1594,1955,2452` |
| `sequence` / `tick` | ordinais do barramento / do mundo | `events.py:publish`, `world.py` |

Ou seja: o vazamento não existe nos valores de produção de hoje — ele
existe no **campo sem guarda**: `target_id` é um campo aberto que
nenhum produtor de produção preenche, e nada impede um produtor futuro,
um cenário, um importado ou um snapshot legado de escrever nele (ou em
qualquer outro identificador) a célula de B. A sonda provou o caminho:
evento PUBLIC com `target_id="cell:137:211"`,
`action_id="spatial-cell:map:1:137:211"`, `decision_id="ep-1:decision:goal"`,
`experiment_id="exp-goal-137-211"` e `provenance=("GoalVectorSensor", "world")`
apareceu inteiro na visão padrão, no `repr`, no `to_dict()` e no handler
PUBLIC.

## Classificação explícita de cada campo do envelope

A classificação é **por valor**, não por campo — o campo em si não decide
nada: `target_id="door-1"` é público, `target_id="cell:137:211"` é
segredo. A função é `classify_identifier()` (`memory/access_policy.py`,
nova, pública), que reutiliza os parsers do módulo 11
(`_parse_colon_pair`: `"137:211"`, `"spatial-cell:...:137:211"`), a
varredura de coordenadas do módulo 01 (`_contains_coordinate_text`:
`"(137, 211)"`, `"x=137, y=211"`, `"destino 137, 211"`) e a denotação
de segredo do módulo 08 (`label_denotes_secret`, tokens contra
`MISSION_SECRET_KEYS`: `"goal"`, `"GoalVectorSensor"`, `"cell-7"`).
Não há segunda denylist. `None` (ausente) é PUBLIC; não-texto é
classificado como conteúdo (`classify_payload`: número isolado PUBLIC,
forma espacial MISSION_SECRET).

| Campo | Classe por desenho | Justificativa |
|---|---|---|
| `sequence` | PUBLIC | Ordinal de ordem no barramento; necessário à correlação e ao diagnóstico; sozinho não codifica posição. Residual: ordem e tempo ficam visíveis; o *onde* é redigido. |
| `tick` | PUBLIC | Tempo lógico; idem. |
| `name` | PUBLIC por desenho | O fluxo de controle decide pelo nome (`entity.died` falha a fase, `collision.resolved` conta contato); revela *que* algo aconteceu, não *onde* — residual aceito desde os módulos 17/18, como o escalar +2 de vitória. |
| `experiment_id` | PUBLIC se opaco; MISSION_SECRET se codificar segredo | Rótulo de escopo — é o que permite verificar o isolamento entre experimentos; um valor que codifique o segredo é redigido. |
| `episode_id` | Idem | Idem. |
| `actor_id` | PUBLIC se opaco; MISSION_SECRET se codificar segredo | Identidade do indivíduo; necessária à correlação e à auditoria. |
| `target_id` | Idem | Identidade do alvo (entidade/item); idem. |
| `decision_id` | Idem | Cadeia decisão→ação; a forma de produção (`{ep}:decision:{n}`) é opaca. |
| `action_id` | Idem | Idem. |
| `provenance` | Cada entrada separadamente | Origem produtora; uma entrada opaca (`"world"`, `"neural-output"`) fica visível; uma que denota o segredo (`"GoalVectorSensor"`) vira o marcador `"[redacted]"`, sem apagar as demais. |
| `access_class` | PUBLIC | O rótulo declarado é metadado da política, não conteúdo. |
| `schema_version` | PUBLIC | Marcador de versão do esquema. |

Dois pontos de decisão documentados:

- **O sanitizador não distingue a célula de B de uma célula pública**
  (mesma decisão do módulo 11 para `block_id`): um identificador que
  codifica *qualquer* coordenada é tratado como segredo em visões não
  autorizadas. `"cell-7"` (identidade espacial, sem par) também é
  segredo pelo mesmo motivo.
- **`"12:30"` como valor de identificador é segredo, embora em texto
  livre passe** (módulo 11): em prosa não há como distinguir horário de
  coordenada; como valor de identificador não há contexto de prosa —
  identificadores nunca guardam legitimamente um horário — e a forma
  `"inteiro:inteiro"` é a de uma coordenada. Falha fechada.

## Solução implementada

### Política de acesso adotada

**Opaco fica, secreto some, autorizado vê tudo, nada some do fluxo.**
Os princípios são os dos módulos 17/18, estendidos ao envelope:

- **Classe efetiva decide entrega e retenção.** `_effective_class(event)`
  (nova, `events.py`) é o máximo entre a classe do CONTEÚDO (payload +
  consequence, módulos 01/10) e a classe do ENVELOPE (identificadores +
  provenance): o identificador viaja no mesmo envelope que o conteúdo,
  então um handler — ou um leitor direto — só recebe o evento inteiro
  quando está autorizado para os dois. É ela que é comparada com o teto
  em `_deliver` e em `authorized_event_view`, que é registrada nas
  recusas de conteúdo e nas mensagens de erro estruturadas, e que
  governa a retenção da fila de retry (`retry_failed`). A classe
  registrada é a que excedeu o teto, não um rótulo de onde o segredo
  mora — o formato das mensagens não muda (módulo 14 intacto).
- **Redação por valor na visão legível.** `_redacted_event` passa a
  redigir também os identificadores: campos escalares secretos viram
  `None` (o valor de "ausente" que os campos já admitem); entradas
  secretas de provenance viram `"[redacted]"` (constante
  `REDACTED_IDENTIFIER`, que classifica como PUBLIC — a redação é
  idempotente). A redação continua avaliada no momento da chamada.
  Como todas as superfícies legíveis passam por `_redacted_event`
  (visão autorizada, `__repr__` de `WorldEvent`, `to_dict`/`__repr__`
  de `DispatchFailure`, snapshot do journal, gravação), um único ponto
  fecha todas elas — sem segunda redação.
- **Exportação e importação preservam a classificação.**
  `WorldEvent.to_dict()` continua fiel (não é superfície legível — como
  o payload, que também é fiel nele); o que viaja para fora é a visão
  redigida. `from_dict` continua restaurando o evento interno fielmente
  — o barramento vivo é fronteira do processo (módulos 13–15) — mas
  toda superfície legível o redige de novo, e o retry só o reentrega a
  handler autorizado para a classe efetiva. Uma falha de conteúdo PUBLIC
  com identificador secreto continua retryável; o snapshot a armazena
  redigida, então o retry após restore entrega o evento com o
  identificador ausente (não ressuscitado) — contrapartida intencional,
  análoga à do marcador `{"redacted": True}` (módulo 15).
- **Leitura de legados redige identificadores.**
  `redact_recorded_event` (`recording.py`, versão em dicionário da mesma
  política) passa a redigir os identificadores com o mesmo
  `classify_identifier` — arquivos v1 com identificador secreto são
  redigidos na leitura e marcados como legados, como já acontecia com o
  conteúdo (módulo 16). Os campos e o marcador são as constantes
  públicas `ENVELOPE_IDENTIFIER_FIELDS` / `REDACTED_IDENTIFIER`
  (`events.py`) — um só lugar define o que é identificador.
- **Nada é rejeitado na produção.** `publish`/`emit_event` não barram
  identificadores secretos: a política é de exposição, não de produção
  — como o payload, que pode nascer secreto e é barrado na entrega.
  Produtores internos com autorização completa continuam funcionando sem
  mudança.

### Mudanças por arquivo

- **`memory/access_policy.py`**: nova `classify_identifier(value)` —
  classificação por valor de identificadores (reuso dos parsers do
  módulo 11, da varredura do módulo 01 e da denotação do módulo 08);
  exportada em `__all__`.
- **`engine/events.py`**: constantes `ENVELOPE_IDENTIFIER_FIELDS` e
  `REDACTED_IDENTIFIER`; `_identifier_class()` (import preguiçoso,
  mesmo padrão de `_classify_payload`); `_envelope_class()` /
  `envelope_class()` pública (diagnóstico/auditoria);
  `_effective_class()`; `_redacted_event()` com redação de
  identificadores por valor; `authorized_event_view()` com a classe
  efetiva no teto; `_deliver()` com `envelope_class` e classe efetiva
  (teto, recusa, mensagem de erro, teto de retenção);
  `_dispatch_pending_full()` calcula conteúdo e envelope uma vez por
  evento; `retry_failed()` reavalia a classe efetiva a cada tentativa;
  `_failure_from_dict()` reconstrói a mensagem com a classe efetiva;
  docstrings de `redacted_event`, `content_refusals` e
  `failures_snapshot` atualizadas.
- **`engine/recording.py`**: `redact_recorded_event()` redige
  identificadores em dicionários (leitura de legados v1); docstrings do
  módulo e de `_record_event` atualizadas.
- **`tests/test_musa_envelope_identifiers.py`**: novo — 23 testes.
- **`audit-notes/musa-comparative-findings-2026-12-08/module-19-envelope-identifiers.md`**: este relatório.

## Arquivos alterados/criados

| Arquivo | Mudança |
|---|---|
| `src/neural_link_game/memory/access_policy.py` | `classify_identifier()` (nova, pública) |
| `src/neural_link_game/engine/events.py` | Classificação do envelope, classe efetiva, redação de identificadores, entrega/retenção/restauração pela classe efetiva |
| `src/neural_link_game/engine/recording.py` | `redact_recorded_event()` com redação de identificadores |
| `tests/test_musa_envelope_identifiers.py` | Novo — 23 testes |
| `audit-notes/musa-comparative-findings-2026-12-08/module-19-envelope-identifiers.md` | Este relatório |

## Mudanças intencionais em testes existentes

**Nenhuma.** Todos os valores de identificadores usados nos testes
existentes são opacos (`"agent-a"`, `"door-1"`, `"decision-3"`,
`"episode-1:decision:1"`, `"world"`, `"neural-output"`, uuid hex) e
classificam como PUBLIC — a suíte completa passa sem alteração. A única
mudança de comportamento observável é para identificadores que codificam
o segredo, que nenhum teste existente usava.

## Testes novos

`tests/test_musa_envelope_identifiers.py` — **23 testes**, todos
provando conteúdo com valores secretos distintivos (coordenadas 137/211,
`goal_distance` 307, identificadores `"cell:137:211"`,
`"spatial-cell:map:1:137:211"`, `"goal"`, `"GoalVectorSensor"`),
buscando os valores no repr e nos `to_dict()` das saídas:

| # | Teste | Prova |
|---|---|---|
| 1 | Cada campo secreto classifica o envelope como MISSION_SECRET | um campo por vez + uma entrada de provenance |
| 2 | Identificadores opacos classificam PUBLIC | envelope opaco e envelope vazio |
| 3 | Formas de valor do identificador | 15 valores secretos (par `"int:int"`, spatial-cell, parênteses, colchetes, rotulado, `"goal"`, `"GoalVectorSensor"`, `"cell-7"`, `"12:30"`) e 15 públicos |
| 4 | Identificadores não-texto classificados como conteúdo | `42` PUBLIC; `{"x":137,"y":211}` MISSION_SECRET |
| 5 | Visão padrão redige identificadores secretos | `target`/`decision`/`action`/`experiment` → `None`, provenance com marcador; `"137"`/`"211"`/`"goal"`/`"GoalVectorSensor"` ausentes do dump; payload PUBLIC e opacos preservados |
| 6 | Identificadores opacos preservados e correlacionáveis | visão redigida é o próprio evento; mesmo ator/decisão/experimento em dois eventos |
| 7 | Visão autorizada integral preserva identificadores | `authorized_event_view(FULL)` é o evento; todos os secretos intactos |
| 8 | Alvo secreto com conteúdo PUBLIC | payload fica, alvo some |
| 9 | Ids opacos com conteúdo secreto | payload redigido, ids ficam (independência) |
| 10 | Combinação: identificadores + payload + consequence secretos | tudo redigido na visão padrão, tudo intacto na autorizada |
| 11 | `experiment_id`/`episode_id` secretos redigidos | `None` na visão padrão; intactos na autorizada |
| 12 | Provenance mista: só as entradas secretas | `("world", "[redacted]", "neural-output")` |
| 13 | `repr` e `to_dict` da visão redigida escondem os identificadores | valores ausentes do repr; `to_dict` com `None`/marcador |
| 14 | Handler PUBLIC recusado por envelope secreto | não recebe; recusa com `content_class == "mission_secret"`; nada secreto no registro |
| 15 | Handler autorizado recebe o envelope inteiro | `target`/`action`/provenance intactos |
| 16 | `dispatch_pending` padrão redige; `dispatch_pending_for(FULL)` preserva | duas instâncias do barramento |
| 17 | `recent_events` redige; `recent_events_for(FULL)` preserva | via `World.emit_event` + `finish_step` |
| 18 | Snapshot não ressuscita identificadores redigidos | snapshot sem valores secretos; restore mantém redação; retry entrega o evento restaurado (alvo `None`) |
| 19 | Restore não transforma restrito em público | snapshot artesanal com evento inteiro e ids secretos: `failures` redigido; retry com handler PUBLIC recusa (não entrega) e registra a recusa |
| 20 | Retry público continua funcionando | handler falha 1× e recebe de novo com ids opacos intactos; retorno vazio |
| 21 | Falhas parciais continuam diagnosticáveis | um handler falha, outro recebe; `error_message` com sequência/tick/classe efetiva; nada secreto no dump |
| 22 | Experimentos não se misturam | `exp-A`/`ep-A`/`agent-A` vs `exp-B`/`ep-B`/alvo secreto: escopos preservados, segredo de B ausente da visão de A |
| 23 | Gravação redige identificadores na escrita e na leitura | JSON gravado sem segredo; arquivo legado v1 lido redigido e marcado (`legacy_unredacted`) |

## Testes executados

```text
cd ~/workspace/nlg-musa-worktree
PYTHONPATH=src /home/hatch/workspace/nlg-musa-venv/bin/python -m pytest tests/test_musa_envelope_identifiers.py -q
# 23 passed, 33 subtests passed

PYTHONPATH=src /home/hatch/workspace/nlg-musa-venv/bin/python -m pytest -q
# 2570 passed, 66 subtests passed, 0 falhas (base 2547 + 23 novos)
```

`git diff --check` limpo. Nenhum teste existente foi alterado.

## Limitações restantes

1. **O nome do evento continua visível na visão redigida**
   (`goal.reached`, `phase.won`): revela *que* algo aconteceu, não
   *onde* — o mesmo residual do escalar +2 de vitória (módulos 02–04).
   Não há redação que preserve o fluxo de controle e esconda o nome.
2. **Sequência e tick continuam visíveis**: ordem e tempo dos eventos
   permitem correlacionar eventos e reconstruir a *ordem* da trajetória
   — as posições continuam redigidas, mas quem conhece a trajetória
   do próprio indivíduo sabe onde ele estava em cada tick. É o mesmo
   residual do nome (item 1): sem ordem e tempo não há auditoria nem
   diagnóstico.
3. **Identificadores de payload não são classificados por este módulo.**
   Um `entity_id: "goal"` ou `zone_id: "goal"` dentro do payload continua
   PUBLIC pela política de conteúdo (módulo 01: escalares seguros sob
   chaves desconhecidas) — o envelope `target_id` espelharia esse valor
   e seria redigido aqui, mas o payload em si não é. É follow-up da
   política de conteúdo, não do envelope: classificar valores de
   identificador dentro de payloads exigiria decidir, por chave, o que é
   identidade — e `target_id` já é chave pública garantida
   (`PUBLIC_SCALAR_KEYS`, módulo 01).
4. **O evento interno continua íntegro em memória** (fronteira do
   processo, módulos 13–15/17): a fila de retry, o tuplo `_recent_events`
   e o barramento vivo guardam os identificadores secretos — quem tem
   acesso à memória do processo os vê. O que este módulo garante é que
   nenhuma superfície legível — entrega, visão, repr, snapshot, gravação
   — os exponha sem autorização declarada.
5. **Uma falha de conteúdo PUBLIC com identificador secreto perde o
   identificador ao cruzar um snapshot** (contrapartida intencional):
   o snapshot armazena a visão redigida e o restore não ressuscita o
   valor — o retry entrega o evento com o identificador ausente. O
   conteúdo e a contagem de tentativas sobrevivem; a identidade, não.
6. **`world.events` continua sendo acesso direto ao barramento**
   (módulos 13–18, inalterado): quem alcança o barramento pode chamar
   `subscribe()`/`publish()` e `_dispatch_pending_full()`. O que os
   módulos 17–19 garantem é que as superfícies **públicas** — retorno
   de despacho, leitura de eventos, entrega a handlers — não entregam
   conteúdo nem identificadores secretos sem autorização declarada.
7. **`entities` / `get_entity()` / `get_transform()` continuam sem
   autorização** (módulo 17, inalterado): a posição de B é alcançável
   por quem segura o `World` — a exclusão hoje é por sensor, não pelo
   ponto de acesso. Follow-up fora deste módulo.
8. **Fronteiras fora do escopo, documentadas como follow-up (não
   corrigidas aqui):** o módulo 20 (a confirmar na missão). A regressão
   F3.17 continua aberta.
