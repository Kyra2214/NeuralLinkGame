# Módulo 21 — Classificação de conteúdo consistente entre envelope e payload

**Data:** 2026-12-08
**Branch:** `fix/musa-comparative-findings-2026-12-08`
**Commit:** ceaa3fd62279153d8faa86dc2c84a9c9516f1880 (verificado no GitHub)
**Problema original:** frente B da auditoria adversarial de consolidação (etapa 4) —
B1/B2d, B2, B3, B4, B5. A mesma string `"spatial-cell:map:1:137:211"` era
`MISSION_SECRET` no envelope (`classify_identifier`) mas `PUBLIC` como valor de
payload (`discovery_id`, `note`, `text`), sobrevivia à sanitização e era entregue
a handler PUBLIC. Escalares repartidos (`{"u": 137, "v": 211}`,
`{"avg_x": 137, "avg_y": 211}`) passavam como PUBLIC. Nomes de evento
(`"cell.137.211.entered"`) sobreviviam intactos na visão padrão e na entrega.
Provenance (`"maps/137/211"`, `"137 211"`, `"sector-137-211"`) em claro. Ticks
arbitrários preservados verbatim.

## Causa raiz

O classificador unificado do módulo 01 era inconsistente por contexto: a detecção
de coordenadas só existia sob algumas chaves (`knowledge_key`, chaves de identidade
espacial, identificadores de envelope) e em algumas formas de texto livre
(parênteses/colchetes/rótulos). Fora desses contextos, a mesma string era pública.
Três decisões documentadas dos módulos 01/11/19/20 se somavam: (a) o par
`"int:int"` em texto livre não era redigido para preservar horários (`"12:30"`);
(b) `discovery_id` estava deliberadamente fora das chaves de identidade (módulo 20,
"identidade pública espacial por desenho"); (c) o nome do evento, a sequência e o
tick eram PUBLIC por desenho sem validação de conteúdo.

## Reprodução (antes da correção)

Sonda `/tmp/m21_probe.py` (B = (137, 211)), executada contra a worktree antes de
qualquer alteração — todos os 16 checks `REPRODUZIDO`:

- `classify_payload({"discovery_id": "spatial-cell:map:1:137:211"})` → PUBLIC;
  `sanitize_for_agent` preservava intacto; handler PUBLIC o recebia via
  `dispatch_pending()`.
- `classify_payload({"note": "spatial-cell:..."})`, `{"text": "encontro em 137:211"}` → PUBLIC.
- `{"u": 137, "v": 211}` e `{"avg_x": 137.0, "avg_y": 211.0}` → PUBLIC.
- Evento `"cell.137.211.entered"` com payload PUBLIC: nome intacto na visão padrão,
  no retorno de `dispatch_pending()` e na entrega.
- `classify_identifier` de `"maps/137/211"`, `"137 211"`, `"sector-137-211"` → PUBLIC.
- `publish(tick=137)` e `publish(tick=211)` → ticks preservados verbatim na visão.

Após a correção, a mesma sonda marca todos os checks `FECHADO` (o check B3b/B5 foi
reescrito para a nova semântica: nome coordenado recusado em `publish`; tick
monótono — crescente passa, retrocesso é recusado).

## Solução

UMA classificação reutilizada (`memory/access_policy.py`); nenhuma segunda
classificação foi criada. Todas as mudanças de classificação passam por
`classify_payload` / `classify_field` / `classify_identifier` /
`sanitize_for_agent` / `_scrub_free_text`.

1. **Mesma string, mesma classe (B1/B2d).** `discovery_id` ENTROU em
   `_IDENTITY_KEYS`: seu valor é classificado por valor (`classify_identifier`),
   como os identificadores do envelope. `"spatial-cell:..."` → `MISSION_SECRET`;
   `"door-opened:porta-1"`, `"phase-solution:..."` → PUBLIC. Além disso,
   `_contains_coordinate_text` passa a cobrir tokens `spatial-cell:...` em qualquer
   texto livre (forma inconfundível com horário) e pares `"inteiro:inteiro"` que
   NÃO podem ser horários — a desambiguação é por faixa (hora 0–23, minuto 0–59):
   `"137:211"` e `"7:200"` são redigidos; `"12:30"` e `"14:00"` sobrevivem.
   `_scrub_free_text` aplica a mesma regra.
2. **Pares repartidos (B2, regra 10).** `_split_coordinate_keys` detecta dois
   campos numéricos irmãos cujas chaves denotam, juntas, uma coordenada: mesmo
   prefixo de agregado/centro com sufixos `_x`/`_y` (`avg_`, `mean_`, `center_`,
   `centre_`, `centroid_`, `mid_`, `median_`) e os pares exatos (`u`,`v`),
   (`col`,`row`), (`column`,`row`). `classify_payload` devolve `MISSION_SECRET`
   e `sanitize_for_agent` remove as duas chaves juntas. A lista é deliberadamente
   estreita (ver Limitações).
3. **Nome do evento (B3).** `event_name_carries_coordinates()` (novo, em
   `access_policy.py`) detecta token `spatial-cell`, par `int:int`, par entre
   parênteses/colchetes, par rotulado e dois segmentos numéricos seguidos
   (`"cell.137.211.entered"`). `EventBus.publish` recusa o nome com `ValueError`.
   A validação vive SÓ na publicação — não em `WorldEvent.__post_init__`:
   journals e snapshots legados precisam continuar restauráveis (a restauração
   redige o que for secreto nas visões).
4. **Provenance/identificadores (B4).** `_parse_separated_pair` em
   `classify_identifier`: pares separados por `/` ou `-` (`"maps/137/211"`,
   `"sector-137-211"`) e pares nus (`"137 211"`), com guardas de cadeia que
   excluem datas (`"2026-12-08"`) e frações (`"1/2/3"`).
5. **Tick (B5).** `EventBus.publish` exige tick monótono não-decrescente por
   barramento (`_last_tick`): o caminho mediado (`World.emit_event`) já usa o
   tick do mundo, que só avança; um tick em retrocesso só existe por publicação
   direta no bus e é recusado com `ValueError`.
6. **Produtor validado adaptado (consequência de 1).** `report_discovery`
   (`engine/episode.py`) não emite mais a identidade espacial no bus: para
   descobertas `spatial-cell:...`, o bus carrega uma referência opaca estável
   (`"discovery-ref:<sha256(discovery_id)[:16]>"`) + o campo explícito
   `"discovery_kind"` (`"spatial-cell"`, `"door-opened"`, ...). A identidade
   espacial completa vive só nas memórias (individual/coletiva), onde já era
   classificada como segredo. O prefixo é neutro por desenho: `"cell-discovery"`
   denotaria segredo pelo token `"cell"` (módulo 08) e o evento inteiro seria
   recusado ao coletor do operador — detectado pelo teste ao vivo durante o
   desenvolvimento. `service/live_run.py` (`_digest_events`) lê o `discovery_kind`
   (com fallback ao particionamento do id, para eventos legados).
   `examples/run_a_to_b_population.py`: as células descobertas passam a ser lidas
   no mapa individual do episódio (`IndividualSpatialMap.visited_cell_set()`,
   novo — só células com origem OWN, entradas nesta vida), lado do
   operador/avaliador, em vez de extraídas do `discovery_id` do evento de score.
   `_cell_from_discovery_id` é mantido (importado por testes) para parsing de
   registros de memória, lado do operador.

## Arquivos alterados

| Arquivo | Mudança |
|---|---|
| `src/neural_link_game/memory/access_policy.py` | Regras 9–11; `discovery_id` em `_IDENTITY_KEYS`; `_contains_coordinate_text`/`_scrub_free_text` (spatial-cell + par não-horário); `_split_coordinate_keys`; `_parse_separated_pair` em `classify_identifier`; `event_name_carries_coordinates()` |
| `src/neural_link_game/engine/events.py` | `publish` recusa nome com coordenadas e tick em retrocesso (`_last_tick`); `_reset_tick_baseline` (só `World.restore` chama) |
| `src/neural_link_game/engine/world.py` | `restore` rebobina a linha de base do tick junto com o snapshot |
| `src/neural_link_game/engine/episode.py` | `report_discovery`: bus opaco (`discovery-ref:<digest>`) + `discovery_kind` |
| `src/neural_link_game/service/live_run.py` | `_digest_events` lê `discovery_kind` (fallback legado) |
| `src/neural_link_game/engine/individual_map.py` | `IndividualSpatialMap.visited_cell_set()` |
| `src/neural_link_game/examples/run_a_to_b_population.py` | Descobertas lidas no mapa individual; removido `event_cursors` |
| `tests/test_musa_content_classification_consistency.py` | **Novo — 21 testes** (B1, B2d, B2, B3, B4, B5, bus opaco, horários, restore) |
| `tests/test_musa_alternate_spatial_representations.py` | **Mudança intencional:** payload esperado do bus agora é a referência opaca + `discovery_kind` (import `hashlib`) |
| `tests/test_example_run_a_to_b_main_loop.py` | **Adaptação:** `FakeEpisode` expõe `individual_map` real e traduz eventos `discovery.new` do roteiro em visitas (espelho do episódio real) |
| `tests/test_musa_data_boundary_audit.py` | **Mudança intencional:** `discovery_id` espacial agora é `MISSION_SECRET` (regra 9 estendida); opaco continua PUBLIC |

## Testes

- Novos: `tests/test_musa_content_classification_consistency.py` — 21 testes.
- Subset direcionado (11 arquivos, incl. sanitização, envelope, journal, retry,
  goal-cell, access-class): **196 passed, 33 subtests passed**.
- Suíte completa: **2.640 passed, 66 subtests passed, 0 falhas** (base 2.619 + 21
  testes novos do módulo). A primeira execução completa falhou em 55 testes do
  exemplo `run_a_to_b` e do playtest manual: o exemplo lia as células do
  `discovery_id` do evento de score (fake sem `individual_map`) e o restart do
  playtest rebobinava o tick sem rebobinar a linha de base do bus. Corrigido sem
  afrouxar as regras: o fake espelha o episódio real (visitas no mapa, traduzidas
  dos eventos `discovery.new` do roteiro) e `World.restore` rebobina a linha de
  base do tick junto com o snapshot (`EventBus._reset_tick_baseline`, só
  chamado por `restore`).

## Mudanças intencionais em testes existentes

1. `test_report_discovery_publishes_identity_only_on_the_bus`: o payload do bus
   não carrega mais `"spatial-cell:7:200"` — carrega a referência opaca +
   `discovery_kind`. A asserção de projeção (sem `metadata`/`cell`, score +2,
   conteúdo completo na memória individual) está intacta.
2. `test_scope_and_definition_ids_are_not_identity_keys`: a asserção antiga
   ("discovery_id espacial é público por desenho") era exatamente a inconsistência
   da frente B1; agora o espacial é `MISSION_SECRET` e o opaco é PUBLIC.
3. Nenhum outro teste precisou mudar: o teste ao vivo
   (`test_live_generation_delivers_discovery_events_without_leak`) passou sem
   alteração após a correção do prefixo opaco.

## Limitações restantes

- **Chaves arbitrárias repartidas:** `{"a": 137, "b": 211}` continua PUBLIC —
  sem declaração semântica dos campos não há como saber que `a`/`b` são
  coordenadas. É o residual da frente B2 ("nenhuma regra por campo fecha isto");
  o fechamento completo exigiria contratos semânticos por payload (como o
  cooperativo, módulo 08) ou correlação ao longo do episódio (B-NV1, não verificado).
- **Escalar isolado:** `{"reading": 307}` continua PUBLIC — sozinho, não identifica B
  (limitação documentada do módulo 01, inalterada).
- **Coordenadas por extenso / sem delimitadores** (`"três, quatro"`, `"vá para 3 4"`)
  continuam fora do escopo da redação de texto.
- **Nome legado:** um evento já publicado com nome coordenado continua visível
  pelo nome nas visões (o nome é PUBLIC por desenho); só a publicação de nomes
  novos é recusada. A restauração de journals legados foi preservada de propósito.
- **Tick:** a visão redigida continua mostrando o tick absoluto (ordinal de
  correlação); o que foi fechado é o tick arbitrário fora de ordem na publicação.
  Um produtor mediado que codifique B na *escolha de quando* publicar
  (presença/ausência por tick) é o item B-NV2, não verificado.
- **Horário ambíguo:** `"24:00"` e `"12:60"` são tratados como coordenada
  (fora da faixa de horário); `"03:04"` como horário (ambíguo por forma).
