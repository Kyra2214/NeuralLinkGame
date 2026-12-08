# Módulo 11 — Representações espaciais alternativas da célula secreta

**Data:** 2026-12-08
**Branch de trabalho:** `fix/musa-comparative-findings-2026-12-08`
**Base:** auditoria comparativa de 2026-12-08; módulos 01 (política unificada),
04 (célula secreta), 09 (INDIVIDUAL fail-closed) e 10 (EventBus verifica conteúdo)
**Commit correspondente:** `077d22ed071a8b4b5d7b8e0d5d83defed242ba96` (push único final, módulos 09–12, 2026-12-08)

## Problema original

O filtro de herança do módulo 04 (`_payload_cell_is_secret`,
`engine/episode.py`) só reconhecia `payload["cell"]` como dicionário
`{"x", "y"}` de inteiros. Mas o código produz a mesma célula em outros
formatos, e registros antigos/importados podem trazê-la em ainda outros:

- `block_id` `"7:200"` — gravado pelo próprio código em
  `record_world_observation`, `_record_spatial_visit` e
  `accept_collective_map_message` (episode.py:1493, 1581, 1598, 1765);
- `knowledge_key` `"spatial-cell:<mapa>:<camada>:<x>:<y>"` — a chave do
  próprio registro (episode.py:1488, 1593, 1760), que nem sempre está
  dentro do payload;
- `cell` como lista/tupla `[x, y]` ou string `"x:y"`;
- coordenada em subdicionário (ex.: `{"data": {"block_id": "7:200"}}`).

Nenhuma dessas formas era filtrada: um registro herdado/importado com a
célula de B em `block_id` semeava o mapa do filho com B.

O segundo lado do mesmo problema estava no sanitizador unificado
(`memory/access_policy.py`): `_scrub_free_text()` só redige pares
`(3, 4)`, `[3.0, 0.0]` e `x=3, y=4`, e `block_id` não estava na denylist —
`{"block_id": "7:200"}` atravessava `sanitize_for_agent()` intacto.

## Causa técnica

Os dois lados liam a célula por forma literal única em vez de extrair a
coordenada da representação: o filtro só conhecia o dicionário `{"x","y"}`
e o sanitizador só conhecia pares delimitados em texto livre. Não havia
uma função de extração reutilizável nem uma regra para valores `"x:y"`
sob chaves que denotam espaço.

## Solução implementada

### 1. Extração única de coordenadas — `episode.py`

- `_extract_cell_coordinates(value) -> frozenset[tuple[int, int]]`: percorre
  o valor em qualquer profundidade e extrai as coordenadas de:
  - dicionário só de componentes de coordenada (`{"x","y"}`,
    `{"target_x","target_y"}`, `{"lon","lat"}`, `{"longitude","latitude"}`);
  - valor sob chave de identidade espacial (`cell`, `area`, `block_id`,
    `cell_id`, `tile_id`, `block`, `tile`, `cell_key`, `block_key`,
    `coordinates`, `coordinate`, `position`): dicionário `{"x","y"}`,
    lista/tupla `[x, y]` ou string `"x:y"`;
  - chave `knowledge_key` com coordenadas (`"spatial-cell:..."`, forma
    completa, curta `"spatial-cell:7:200"` e embutida em outra chave).
- `_payload_cell_is_secret(payload, secret_cells, *, knowledge_key=None)`
  usa a extração e confere também a chave do próprio registro, que nem
  sempre está dentro do payload. `spatial_map_knowledge` passa a chave do
  registro (`knowledge_key=key`).
- `_ensure_individual_map_seeded` usa a mesma extração: antes só o
  dicionário `{"x","y"}` semeava o mapa, então um registro legítimo
  herdado em formato alternativo passava no filtro mas nunca chegava ao
  mapa — conhecimento legítimo perdido. O semeamento lê a visão já
  filtrada, então nenhuma coordenada ali é secreta: não há risco de
  vazamento, só devolução de conhecimento legítimo.

Decisões de extração, documentadas no código:

- Componentes aceitam int, float integral (`7.0`, comum em importações
  JSON) e string de dígitos (`"7"`); booleanos nunca são coordenadas.
- `previous_cell` / `last_entry_from` / `entry_from` / `from_cell` /
  `previous` / `origin` / `entry_direction` não são descidos: denotam de
  onde o indivíduo veio, não a célula do registro. Um registro antigo
  cuja célula é legítima mas cuja origem é B continua válido.
- `(dx, dy)` não é coordenada: é deslocamento/direção, não posição.
- Strings arbitrárias nunca são varridas à procura de `"x:y"`: só valores
  sob chaves que denotam espaço (ou `knowledge_key` com o prefixo
  `spatial-cell`) são interpretados como coordenadas.

### 2. Sanitizador: `"x:y"` sob chave espacial — `access_policy.py`

- `_SPATIAL_ID_KEYS = {"block_id", "cell_id", "tile_id", "block", "tile",
  "cell_key", "block_key"}` — chaves que denotam identidade espacial e
  ainda não estavam na denylist (`cell`/`coordinates`/`coordinate`/
  `position` já eram removidas pela regra 1 qualquer que fosse o valor).
  Sob uma dessas chaves, uma string no formato inteiro:inteiro é uma
  coordenada: o campo é removido por `sanitize_for_agent()` e classificado
  como `MISSION_SECRET` por `classify_field()`/`classify_payload()`.
- **Decisão documentada — remoção sempre:** o sanitizador não sabe se a
  coordenada é secreta ou pública, então remove `block_id` coordenado
  sempre — inclusive o de célula pública. Um valor não coordenado sob a
  mesma chave (`"abc"`, `123`) sobrevive: não é coordenada.
- **Decisão documentada — `knowledge_key`:** chaves de dicionário não
  passam pela redação de texto, mas `"spatial-cell:<mapa>:<camada>:<x>:<y>"`
  codifica a célula no próprio identificador. O campo é **descartado
  inteiro** (não redigido — o identificador sem a coordenada não
  identifica nada) e classificado como `MISSION_SECRET`. Outras chaves de
  conhecimento (`"discovery:..."`, `"transition:..."`) sobrevivem: são
  identificadores opacos, não coordenadas.
- **Texto livre genérico não é tocado:** um par `"inteiro:inteiro"` em
  texto livre NÃO é redigido — horários como `"12:30"` passam intactos.
  Em texto livre não há como distinguir `"12:30"` (horário) de `"7:200"`
  (coordenada), por isso o par com dois-pontos só vale como coordenada sob
  uma chave/estrutura que denota espaço. `_scrub_free_text()` não mudou.
- Os dois parsers (`_parse_colon_pair`, `_parse_spatial_cell_key`) existem
  nos dois módulos com a mesma semântica, documentada como tal; um import
  de `episode.py` em `access_policy.py` seria circular e pesado demais
  para dois parsers puros.

### 3. Reparo do módulo 10 (item separado) — o produtor projeta o evento

**O que foi feito.** `EpisodeRunner.report_discovery` publicava o evento
`discovery.new/known` no bus com o `metadata` completo (`state`, `action`,
`consequence` com `cell`/`previous_cell`) — conteúdo MISSION_SECRET que o
barramento (módulo 10) recusava ao coletor do `LiveRunService`
(PUBLIC+INDIVIDUAL+RESTRICTED). O produtor agora publica no bus só
identidade e validação:

```python
{"individual_id", "discovery_id", "context_id", "globally_validated"}
```

exatamente os quatro campos que o `ScoreTracker` projeta (módulo 06) e
os únicos que o coletor usa (`discovery_id`/`individual_id`). O conteúdo
completo permanece na memória individual (`record_knowledge`, com
`metadata` e evidência) e na memória coletiva (o classificador recebeu
`details` antes da emissão). O `EventBus` não foi tocado.

**Verificação empírica.** Reprodução antes do reparo (geração ao vivo
completa, 60 passos, 3 membros, seed 5, fase `reference-simple-route`):
só linhas `sistema`/`fim`, zero `descoberta`. Depois do reparo, um
espião com exatamente a autorização do coletor recebe 54–56 eventos de
descoberta por membro, todos sem `metadata`, e as recusas de conteúdo
para `discovery.*` caem a zero (restam só `collision.resolved`, limitação
já registrada no módulo 10). O teste A/B confirma: com o payload antigo
os dois testes do reparo falham; com o reparo, passam.

**Correção de diagnóstico — as linhas de "descoberta" NÃO voltaram, e o
motivo não é o bus.** Mesmo com a entrega restaurada, a geração ao vivo
continua sem linhas de `descoberta`. A causa é anterior ao módulo 10 e
independente dele: `_digest_events` (`service/live_run.py`) só digere
`discovery.new`, e com a validação de duas fontes ligada
(`coordinator.begin_generation` liga classificador **e** validador),
`report_discovery` nunca publica `discovery.new`:

- `is_new = classified_as_new and independently_validated`
  (`episode.py`, presente na base `004c4e9a`, inalterada pelos módulos);
- o primeiro observador registra o candidato (`classified_as_new=True`,
  ainda não validado) e recebe `discovery.known`;
- o segundo observador valida (`independently_validated=True`), mas aí
  `classified_as_new=False` — e recebe `discovery.known`;
- o +2 da primeira descoberta não vem pelo evento e sim por
  `pending_rewards()` no fim da geração (ver
  `test_late_independent_validation_resets_pressure_without_duplicate_bonus`,
  que afirma `discovery.new == 0` e `discovery.known == 1` para o validador).

Ou seja: o relatório do módulo 10 atribuiu ao bus um sintoma (zero
linhas) que já existia antes dele — a recusa era real, mas restaurar a
entrega não basta para restaurar linhas que nunca são publicadas como
`discovery.new`. O teste ao vivo deste módulo afirma, por isso, a entrega
restaurada sem vazamento, e não linhas. **Follow-up (decisão do usuário,
fora deste módulo):** contar no digest a primeira visão por membro
(`discovery.known` com `globally_validated=False`, com conjunto de
células já vistas por membro para não contar reentradas), ou rever a
semântica de `is_new` — mudar `is_new` pagaria +2 duas vezes (evento e
`pending_rewards()`), então não é a via. O semeamento e o score não foram
afetados pelo reparo: a geração completa e as recompensas pendentes
continuam fluindo.

**Consequência honesta no arquivo de episódio.** O `EpisodeRecorder`
assina o mesmo bus com todas as classes, então o evento de descoberta
gravado no arquivo de episódio agora carrega só identidade/validação —
o `metadata` completo deixa de constar na lista de eventos do registro
(é o preço de o bus não carregar mais o segredo). A evidência completa
continua consultável nos bancos de memória individual e coletiva, e o
`dashboard.discovery_origins[].occurrences[].metadata` passa a vir vazio
(antes trazia o `metadata` do evento gravado). Nenhum teste exige esse
campo.

## Arquivos alterados/criados

| Arquivo | Alteração |
|---|---|
| `src/neural_link_game/engine/episode.py` | `_extract_cell_coordinates()` + auxiliares (`_as_int`, `_parse_spatial_cell_key`, `_parse_colon_pair`, `_coordinate_dict_pair`, `_parse_spatial_value`); `_payload_cell_is_secret()` reescrita sobre a extração, com `knowledge_key` do registro; `spatial_map_knowledge` passa a chave; `_ensure_individual_map_seeded` semeia pela extração única; `report_discovery` publica evento projetado (identidade/validação) |
| `src/neural_link_game/memory/access_policy.py` | `_SPATIAL_ID_KEYS`, `_parse_colon_pair`, `_parse_spatial_cell_key`; regra 7 (valor "x:y" sob chave espacial) e regra 8 (`knowledge_key` com coordenadas) em `sanitize_for_agent()` e `classify_field()`; docstring atualizada (regras 7–8 e limite de texto livre) |
| `tests/test_musa_alternate_spatial_representations.py` | **criado** — 15 testes |
| `audit-notes/musa-comparative-findings-2026-12-08/module-11-alternate-spatial-representations.md` | **criado** — este documento |

Nenhum teste existente foi alterado. O `EventBus` não foi tocado.

## Testes novos

`tests/test_musa_alternate_spatial_representations.py` — 15 testes:

1. Extração: `cell` dicionário (base preservada), `block_id`/`cell_id`/
   `tile_id` `"300:2000"` secreto e `"100:2000"` legítimo.
2. Extração: `knowledge_key` completa, curta e não espacial.
3. Extração: `cell` como lista, tupla e string `"x:y"` (secretas e
   legítimas), e formas inválidas (`"abc"`, `[300]`, `[300,2000,1]`).
4. Extração: coordenada aninhada (`block_id` em subdicionário), payload
   que é a própria coordenada, e ordem `(lon, lat)`.
5. Extração: ignora origem (`previous_cell`/`last_entry_from` secretas
   com célula legítima), `(dx, dy)`, `entry_direction` e booleanos.
6. Herança: `block_id` secreto filtrado, `block_id` legítimo passa,
   registro sem coordenada no payload filtrado pela chave, e
   `knowledge_key` secreta dentro do payload filtrada.
7. Herança: `cell` como lista e string secretas filtradas; legítima passa.
8. Herança: registro com origem em B mas célula legítima é preservado.
9. Sanitizador: `block_id`/`cell_id`/`tile_id`/`block` `"7:200"` removidos
   (inclusive `"3:4"`, de célula pública — decisão documentada);
   `"abc"` e `123` sobrevivem; aninhado preserva o resto.
10. Sanitizador: `knowledge_key` espacial descartada; outras chaves de
    conhecimento sobrevivem; o resto do payload sobrevive.
11. Sanitizador: `"12:30"` em texto livre intacto (duas formas);
    `block_id` `"12:30"` removido (a chave decide); conhecimento público
    intacto.
12. Classificação: `block_id` `"7:200"` e `knowledge_key` espacial →
    `MISSION_SECRET`; `"abc"` e `knowledge_key` opaca → `PUBLIC`;
    `"12:30"` em texto livre → `PUBLIC`.
13. Produtor: `report_discovery` publica evento com exatamente os 4
    campos de contabilidade, sem `metadata`/`cell`; score +2; memória
    individual guarda o `metadata` completo; evento gravado sem `metadata`.
14. Ao vivo: geração completa (60 passos, 3 membros) entrega eventos de
    descoberta à visão do operador sem `metadata`/`cell` e sem nenhuma
    recusa de conteúdo para `discovery.*`.

(O item 1 acima cobre 2 funções — base dicionário e `block_id` — e os
demais itens correspondem a 1 função cada: 6 de extração, 3 de herança, 4
de sanitizador e 2 do reparo, totalizando 15.)

## Testes executados

Ambiente: venv `/home/hatch/workspace/nlg-musa-venv/bin/python`,
`PYTHONPATH=src`, na worktree.

```text
PYTHONPATH=src python -m pytest -q tests/test_musa_alternate_spatial_representations.py
# 15 passed

PYTHONPATH=src python -m pytest -q tests/
# 2450 passed, 33 subtests passed in 96.55s
```

Suíte completa verde: 2.450 passed (base do módulo 10: 2.435; +15 testes
novos deste módulo), 33 subtests passed, 0 falhas.

Também executados: `python -m compileall -q` nos arquivos tocados e
`git diff --check` — aprovados. Check A/B do reparo: com o payload antigo
(`metadata` no evento) os dois testes do reparo falham; com o reparo,
passam — o arquivo foi restaurado e conferido por diff após o check.

Durante o trabalho, os testes de herança primeiro falharam por dois
motivos, ambos de teste/código e não de regressão: (a) `spatial_map_knowledge`
inclui registros locais além dos herdados, então contagens exatas foram
trocadas por asserções sobre os registros injetados; (b) o semeamento do
mapa só entendia `cell` como dicionário — corrigido no código de produção
(ver §"Solução", item 1) em vez de afrouxar o teste. Também foi corrigida
uma colisão de `knowledge_key` no próprio teste (dois registros herdados
com a mesma chave são um só registro).

## Limitações restantes

1. **Linhas de "descoberta" ao vivo continuam ausentes** (ver §"Reparo",
   correção de diagnóstico): o digest só reage a `discovery.new`, que a
   validação de duas fontes nunca publica em gerações ao vivo. A entrega
   foi restaurada e o vazamento fechado; a linha depende de decisão sobre
   a semântica de primeira visão (follow-up).
2. **Texto livre com `"7:200"` não é redigido.** Em texto livre genérico
   não há como distinguir coordenada de horário; só a chave/estrutura que
   denota espaço dispara a regra. Mesma família de limite do módulo 01
   (`"vá para 3 4"`).
3. **`_offer_cell` não foi alterado.** A oferta de chat continua exigindo
   `area` como dicionário `{"x","y"}` (e levantando `ValueError` caso
   contrário); uma oferta importada com `area` como lista/string não é
   interpretada. É o mesmo padrão deste módulo, num caminho que já falha
   fechado — follow-up, se ofertas importadas existirem.
4. **Dois parsers de `"spatial-cell:..."`.** `episode.py` e
   `access_policy.py` têm parsers próprios com a mesma semântica
   documentada (o import seria circular). Se o formato evoluir, os dois
   precisam mudar juntos; os testes deste módulo cobrem os dois com os
   mesmos casos.
5. **`collision.resolved` continua recusado ao coletor** (vetor `"normal"`
   classificado como segredo — limitação já registrada no módulo 10);
   o coletor não digere colisões, então não há perda visível.
6. **O arquivo de episódio perde o `metadata` da descoberta** (ver
   §"Reparo", consequência honesta): o evento gravado é o projetado; a
   evidência completa está nas memórias individual e coletiva, não mais na
   lista de eventos do registro.
