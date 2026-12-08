# Auditoria comparativa — Frente 1: vazamento de B, sensores e sanitização

**Projeto:** NeuralLinkGame — https://github.com/Kyra2214/NeuralLinkGame
**Data:** 2026-12-08
**Natureza:** somente leitura. Nenhum arquivo do repositório foi alterado, nenhum commit, push, PR, merge ou banco de dados foi modificado. O clone em `~/workspace/nlg-audit-compare` permaneceu limpo (`git status` vazio ao fim do trabalho). Sondas e testes foram executados apenas em worktrees temporárias em `/tmp/nlg-main` e `/tmp/nlg-fix` e em bancos SQLite em diretórios temporários; nenhum experimento persistente foi tocado.

## Bases comparadas (SHAs exatos)

| Base | Branch | SHA |
|---|---|---|
| main (original) | `origin/main` | `962c421b2da03fb994c10b5ba52314ceb73327d3` |
| correção | `origin/fix/key-door-chat-stall-audit-2026-12-07` | `004c4e9ad8809b310c0f0f83f2809af37a9927cb` |
| auditoria anterior (só referência) | `origin/audit/independent-2026-12-08` | — (não é objeto desta frente) |

Diff main→correção: 133 arquivos, +11.354/−162 linhas, 80 commits. Arquivos relevantes a esta frente no diff: `domain/sensors.py`, `domain/individual_snapshot.py`, `domain/interface_contract.py` (novo), `engine/phase_loader.py`, `engine/events.py`, `engine/world.py`, `engine/objectives.py`, `engine/episode.py`, `memory/world_knowledge.py`, `memory/collective_memory.py`, `memory/experiment_namespace.py` (novo), `memory/population_memory.py`, `cooperation/codec.py`, `cooperation/team.py`. **Sem alteração** nesta frente: `domain/scoring.py`, `engine/individual_map.py`, `evolution/brain_upgrade.py`, `memory/decision.py`, `memory/semantic_knowledge.py` (diff vazio), `memory/semantic_memory.py`.

## Método e evidência executada (não apenas lida)

- Leitura integral do relatório da primeira auditoria (`RELATORIO-FINAL-AUDITORIA-INDEPENDENTE.md`, `01–05`) e do MASTER-PLAN na branch de correção, incluindo os módulos 00-01, 00-23, 00-24, 00-25, 00-26 e 00-30.
- `git diff`, `git show` por commit e `git grep` nas duas branches para cada achado, com arquivo+função+linha nos dois lados.
- Sonda própria executada nas duas versões (`/tmp/probe_b.py`, venv com pytest 9.2.0 em `/tmp/nlg-cmp-venv`, Python 3.12.3), em bancos temporários:
  - **P1** — publicar no chat `{"goal_distance": 5, "bearing": 1.2, "destination": {"x": 3, "y": 4}}` e ler de volta.
  - **P1b** — publicar apelidos novos fora de qualquer lista: `target_location`, `goal`, `hint: [3.0, 0.0]`, texto livre `"vá para (3,4)"`, `destino`, `objective`.
  - **P2** — `_agent_safe_payload` (sanitizador da `CollectiveMemory`) sobre payload com `goal_distance`/`bearing`/`destination`/`next_observation`.
  - **P2b** — duas fontes independentes registram `phase-solution` com `consequence` contendo `next_observation`, `goal_distance` e `cell`; depois `pending_rewards()` e `query_for_agent()`.
  - **P3/P4/P5** — `GoalVectorSensor.read()`/`nearest_target()` diretos, `build_sensors_from_config(allow_goal_guidance=True)`, `proximity(goal)`, `_sensor_from_dict({"type": "goal_vector"})`.
  - **P6** — existência de `ScoreTracker.apply_progress_feedback`.
- Testes focados executados por mim (não apenas alegados nos módulos):
  - Branch de correção, 7 arquivos: `test_phase1_goal_leakage_regressions.py`, `test_collective_memory_boundaries.py`, `test_domain_experience_scoring_movement.py`, `test_world_boundary_sensor.py`, `test_event_envelope.py`, `test_interface_contracts.py`, `test_snapshot_interface_contracts.py` → **112 passed** em 4,69 s.
  - Main, 4 arquivos comuns: **73 passed** em 2,19 s.
  - Arquivo a arquivo na branch: vazamento de fase 1 = 17 passed; fronteiras da memória coletiva = 20 passed.
- Distinção mantida em todo o relatório: **código alterado ≠ teste existente ≠ teste executado por mim ≠ comportamento comprovado**. Contagens de suíte completa alegadas nos módulos (2.307–2.342 passed) **não** foram revalidadas por mim; só as baterias focadas acima foram executadas.

## Resumo executivo

A correção **eliminou de verdade** a rota mais grave — o `GoalVectorSensor` autorizado — e não apenas a guardou: o sensor agora falha em todos os caminhos testados (configuração, snapshot, leitura direta). Isso é eliminação arquitetural, não camada de validação.

Todo o resto é camada: a sanitização continua sendo denylist por nomes (ampliada num dos dois sanitizadores, intocada no outro); a política positiva por classe de acesso existe como **rótulo** (`AccessClass`/`MISSION_SECRET`), mas **nenhum consumidor a aplica** — o `EventBus` entrega eventos `MISSION_SECRET` a todos os handlers sem filtrar, e o modo estrito só liga onde `experiment_id` é passado explicitamente, o que **não acontece no fluxo A→B** (`_make_life` não repassa `experiment_id` ao `EpisodeRunner`). E os três canais indiretos de B apontados na primeira auditoria — célula-objetivo herdada, `next_observation` da vitória e recompensa de vitória herdada — estão byte-idênticos nas duas branches.

**Em uma frase:** a porta da frente foi murada; as janelas laterais continuam com a mesma fechadura de antes, e o sistema de alarme novo marca quem passa, mas não tranca ninguém.

## Tabela de classificações

| # | Achado da 1ª auditoria | Classificação | Resumo |
|---|---|---|---|
| F1 | `GoalVectorSensor` + `allow_goal_guidance` (rota autorizada) | **RESOLVIDO** | Proibido em configuração, snapshot e leitura direta; provado por sonda executada |
| F2 | `ProximitySensor` para `goal` | **RESOLVIDO** | Rejeitado em configuração e snapshot; provado por sonda executada |
| F3 | Raios/proximidade excluem entidades GOAL em runtime | **NÃO APLICÁVEL** | Já estava correto na main; branch preservou, sem alteração |
| F4 | Sanitização por nomes no chat (`WorldKnowledgeMemory`) | **PARCIAL** | Aliases da 1ª auditoria removidos (sonda P1); apelidos novos passam (sonda P1b) |
| F5 | Sanitização em `CollectiveMemory._agent_safe_payload` (`query_for_agent`) | **PENDENTE** | Denylist byte-idêntica; `goal_distance`/`bearing`/`destination` passam (sonda P2) |
| F6 | `pending_rewards()` devolve payload bruto | **PENDENTE** | Byte-idêntico; sonda P2b executada devolve `state`/`action`/`cell`/`goal_distance`/`next_observation` |
| F7 | `next_observation` da `phase-solution` sobrevive à sanitização | **PENDENTE** | `episode.py:821-828` inalterado; sonda P2b o entrega via `query_for_agent` |
| F8 | Célula-objetivo herdada no acervo espacial | **PENDENTE** | `_record_spatial_visit`, `spatial_map_knowledge`, `individual_map` inalterados |
| F9 | `apply_progress_feedback` (±1 por distância a B) | **PENDENTE** | `scoring.py` byte-idêntico; existe, sem chamadores em `src/`, testado como comportamento válido |
| F10 | `report_wrong_path` (−1 por "caminho errado") | **PENDENTE** | `episode.py:2281` inalterado; testes seguem exercendo-o como válido |
| F11 | Política positiva por classe de acesso (`AccessClass`) | **PARCIAL** | Envelope e rótulos existem; nenhum consumidor filtra; modo estrito é opt-in por `experiment_id` |
| F12 | Contratos semânticos de sensores/ações (`InterfaceContract`) | **PARCIAL** | Contrato existe e é validado na restauração de snapshot; `observe()` e `expand_brain` não o consultam |
| F13 | Payload cooperativo opaco (`tuple[float, ...]` pode codificar B) | **PENDENTE** | Módulo 00-30 só verifica versão/largura/texto livre; nada impede codificação em floats |
| F14 | `WorldBoundarySensor` entrega posição absoluta | **PENDENTE** | Inalterado; só testes o usam; risco, não defeito provado |
| F15 | `LearnedSkillSensor` injeta ação sugerida sem decisão de uso | **PENDENTE** | Inalterado; fora da Fase 0 |
| F16 | Canal de oferta espacial (vetor para célula, possivelmente B) | **PENDENTE** | Continua sem produtor (morto); nenhuma barreira foi adicionada para reativação |
| F17 | `ChatMemory` legado sem sanitização | **PENDENTE** | Inalterado; sem uso em `src/` (só testes) |
| F18 | Vitória vira `discovery.new` +2 gravado com reward e herdado | **PENDENTE** | Cadeia avaliador→memória→herança inalterada |
| F19 | `interpret()` dá confiança 1,0 a uma única mensagem | **PENDENTE** | `semantic_knowledge.py:180` inalterado (fora da Fase 0) |
| F20 | Publicação só-de-aliases agora levanta `ValueError` no passo | **NÃO COMPROVADO** | Aresta fail-closed nova em alcance; crash em fluxo real não demonstrado |

---

## F1 — `GoalVectorSensor` + `allow_goal_guidance`: RESOLVIDO

**Main — comportamento original.** `GoalVectorSensor.read()` devolvia `(dx, dy, distância)` normalizados de B (`domain/sensors.py:221-237`); `build_sensors_from_config()` o construía quando `allow_goal_guidance=true` (`domain/sensors.py:656-665`); `PhaseLoader._goal_guidance_authorization()` lia o booleano do metadata da fase (`engine/phase_loader.py:50-52,89`); snapshots o restauravam com autorização (`domain/individual_snapshot.py:145-146,184-186,261-267`).

**Branch — alteração.** Commit `0f26d943` ("fix: enforce binding secret goal sensor policy", módulo 00-24):
- `domain/sensors.py:233-240` — `nearest_target()` e `read()` agora levantam `ValueError("GoalVectorSensor é proibido…")` sempre; a classe continua importável/construível, mas não produz dados.
- `domain/sensors.py:607-613,665-666` — `build_sensors_from_config()` rejeita `allow_goal_guidance=true` (e não-booleano) e rejeita `goal_vector` incondicionalmente.
- `engine/phase_loader.py:49-55` — `_goal_guidance_authorization()` rejeita `true` e sempre retorna `False`.
- `domain/individual_snapshot.py:148-149,189-190,261-264,273-278` — `from_dict()`, `instantiate()` e `_sensor_from_dict()` rejeitam autorização `true` e o tipo `goal_vector`.

**Evidência executada (sonda P3/P4/P5, mesma sonda nas duas versões):**

| Sonda | main | correção |
|---|---|---|
| `GoalVectorSensor().read(mundo com B em (3,0))` | `(0.375, 0.0, 0.375)` — direção e distância de B | `ValueError: GoalVectorSensor é proibido` |
| `nearest_target()` | devolve a entidade-objetivo `beacon` | `ValueError` |
| `build_sensors_from_config([goal_vector], allow_goal_guidance=True)` | constrói `GoalVectorSensor` | `ValueError: allow_goal_guidance=true é proibido` |
| `_sensor_from_dict({"type": "goal_vector"}, allow_goal_guidance=True)` | devolve `GoalVectorSensor(max_distance=8.0)` | `ValueError` |

**Testes que comprovam (executados por mim):** `tests/test_phase1_goal_leakage_regressions.py`, 17 passed na branch, incluindo `test_goal_vector_direct_read_and_target_query_are_fail_closed`, `test_phase_metadata_true_cannot_authorize_goal_guidance` e `test_goal_vector_cannot_be_restored_even_with_explicit_authorization`. A alegação do módulo 00-24 de "75 passed" na bateria focada e "2.307 passed" na suíte completa não foi revalidada por mim (só a bateria de 7 arquivos, 112 passed, acima).

**Limitações que continuam:**
- A classe permanece importável e construível (`GoalVectorSensor(max_distance=8.0)` não levanta no `__init__`); a barreira é comportamental, nos métodos. Nenhum construtor direto existe em `src/` na branch (`git grep "GoalVectorSensor(" -- src` retorna zero fora de testes), então hoje isso é inócuo — mas um `SensorSuite` montado manualmente com o sensor falharia só em `observe()`, no meio do episódio, e não na montagem.
- O `descriptor` do sensor continua `SensorDescriptor("goal_vector", 3, "Direção relativa da chegada…")` com `access_class` default `"public"` (`domain/sensors.py:228-232`): um sensor proibido é rotulado como público. Inconsistência cosmética, mas mostra que o rótulo de acesso não é derivado da proibição.
- Nenhuma fase do repositório habilitava a flag em nenhuma das branches (`git grep allow_goal_guidance=true` em `src/`/`examples/`/`tests/` não retorna uso real) — a correção fecha uma rota genérica, não um vazamento ativo em produção. Isso não diminui o feito: a rota era funcional e bastava um booleano.

## F2 — `ProximitySensor` para `goal`: RESOLVIDO

**Main:** `build_sensors_from_config()` só rejeitava `proximity(goal)` sem autorização (`domain/sensors.py:671-673` na main); com `allow_goal_guidance=true`, era permitido. `_sensor_from_dict()` restaurava `ProximitySensor` sem verificar `"goal"` em `target_types` (divergência entre os dois caminhos, apontada na 1ª auditoria).

**Branch:** commit `0f26d943`. `domain/sensors.py:673-674` rejeita `"goal" in target_types` incondicionalmente; `domain/individual_snapshot.py:276-278` faz o mesmo em `_sensor_from_dict()`, fechando a divergência entre os caminhos.

**Evidência executada:** sonda P4 — `build_sensors_from_config([{"type": "proximity", "target_types": ["goal"]}])` levanta `ValueError: proximity para goal é proibido` na branch (na main, levantava apenas por falta de autorização). Teste executado por mim: `test_goal_proximity_is_rejected_in_sensor_configuration_and_snapshot`, dentro dos 17 passed do arquivo.

## F3 — Raios e proximidade excluem GOAL em runtime: NÃO APLICÁVEL

Já estava correto na main (`RaySensor` ignora `"goal"` por padrão, `domain/sensors.py:323`; `_prepare_targets` exclui entidades com `CircularZone(ZoneKind.GOAL)` mesmo com outro `entity_type`, `:366-376`; `ProximitySensor` exclui por `_is_goal_entity`, `:251-270`). O diff não toca essas linhas. Teste executado por mim nas duas versões: `test_goal_zone_with_alternate_textual_entity_type_is_hidden_from_ray_and_proximity` passou em ambas.

Ressalva que continua: `_entity_category_code` ainda atribui o código 3 a `"goal"` (`domain/sensors.py:713`, inalterado). Inócuo na prática porque o alvo nunca é incluído — mas o vocabulário do sensor ainda nomeia B.

## F4 — Sanitização por nomes no chat coletivo: PARCIAL

**Main:** `_COLLECTIVE_PRIVATE_KEYS` (`memory/world_knowledge.py:37-42`) removia coordenadas/vetores/comandos por nome exato, mas não conhecia `goal_vector`, `goal_position`, `goal_direction`, `goal_distance`, `target_position`, `destination`, `waypoint`, `objective_location`, `distance_to_goal`, `bearing`. Sonda da 1ª auditoria, reproduzida por mim na main: publicar `{"goal_distance": 5, "bearing": 1.2, "destination": {"x": 3, "y": 4}}` devolvia `{'bearing': 1.2, 'destination': {}, 'goal_distance': 5}`.

**Branch:** commit `e2283cc7` (módulo 00-01) amplia a lista com exatamente esses aliases (`memory/world_knowledge.py:45-51`). A sanitização continua recursiva e por nome exato; o mecanismo não mudou.

**Evidência executada:**
- **P1 (aliases da 1ª auditoria), correção:** com um campo benigno junto (`result`/`lesson`, necessário porque o validador rejeita mensagem que fica vazia — ver F20), a leitura devolve só `{'lesson': 'door-opened', 'result': 'positive'}` — os três aliases foram removidos. Na main, os mesmos três passavam. **Melhoria real e comprovada.**
- **P1b (apelidos novos, fora de qualquer lista), correção:** publicar `target_location: {x:3,y:4}`, `goal: 5`, `hint: [3.0, 0.0]`, texto livre `"vá para (3,4)"`, `destino: {x:3,y:4}`, `objective: {x:3,y:4}` devolve `{'destino': {}, 'goal': 5, 'hint': [3.0, 0.0], 'lesson_text': 'vá para (3,4)', 'objective': {}, 'result': 'positive', 'target_location': {}}`. Ou seja: os dicts aninhados perdem `x`/`y`, mas **a chave nua `goal` com valor escalar passa; uma lista numérica sob `hint` passa intacta; texto livre com coordenadas passa intacto**. A chave `goal` não está em nenhuma das duas denylists (verificado por leitura direta das listas na branch).

**Testes:** `tests/test_collective_memory_boundaries.py`, 20 passed na branch (executados por mim), incluindo o parametrizado `test_collective_chat_strips_semantic_goal_aliases_recursively` (14 aliases). O teste prova os aliases listados — e só eles. O próprio módulo 00-01 admite: "ainda não demonstra uma política positiva baseada em classificação de acesso para campos desconhecidos; essa lacuna permanece pendente para o módulo 0.2". O MASTER-PLAN (§10) repete a ressalva. **A denylist ficou maior; a propriedade (default-permitir) não mudou.** Classificação PARCIAL, não RESOLVIDO.

## F5 — Sanitização em `CollectiveMemory` (`query_for_agent`): PENDENTE

**Main e branch são idênticas neste ponto.** `_AGENT_PRIVATE_KEYS` (`memory/collective_memory.py:92-99` na main, `:94-101` na branch) não recebeu nenhum dos aliases do módulo 00-01 — o diff de `collective_memory.py` tem só namespace (`experiment_id`, `import_json`) e nada de sanitização. A lista continua sem `goal`, `goal_vector`, `goal_position`, `goal_direction`, `goal_distance`, `target_position`, `destination`, `waypoint`, `objective_location`, `distance_to_goal`, `bearing` e `next_observation`.

**Evidência executada (sonda P2, saída idêntica nas duas versões):** `_agent_safe_payload({"goal_distance": 5, "bearing": 1.2, "destination": {"x": 3, "y": 4}, "next_observation": [0.1, 0.2], "state": {"x": 1}, "action": [0, 1]})` devolve `{'goal_distance': 5, 'bearing': 1.2, 'destination': {}, 'next_observation': [0.1, 0.2]}` — remove `state`/`action` (que estão na lista), preserva os três aliases de B e a observação. Os dois sanitizadores divergem: o do chat foi ampliado, o da memória coletiva não. Um produtor que escreva no acervo coletivo (`classify_and_record`) em vez do chat contorna a correção do módulo 00-01 por completo.

## F6 — `pending_rewards()` devolve payload bruto: PENDENTE

**Main e branch byte-idênticas** (`memory/collective_memory.py:710-727` na main, `:717-734` na branch): `reward["payload"] = json.loads(reward.pop("payload_json"))` sem aplicar `_agent_safe_payload`. O diff não toca a função.

**Evidência executada (sonda P2b, saída idêntica nas duas versões):** duas fontes independentes registram `phase-solution:ph:1` com `consequence` contendo `cell: {x:7, y:200}`, `goal_distance: 5` e `next_observation: [0.1, 0.2, 0.3]`. `pending_rewards()` devolve o payload completo — `state`, `action`, `cell` com coordenadas, `goal_distance`, `next_observation`, tudo sem sanitização. (O teste existente `tests/test_integration_consolidation.py:157` já afirma `payload["consequence"]["cell"] == {"x": 7, "y": 200}` — ou seja, a exposição de coordenadas por este caminho é comportamento **consagrado por teste**, não acidente.) É caminho de recompensa/pesquisa, não de entrega direta ao cérebro — mas é um caminho que expõe coordenadas sem passar por nenhum filtro, e nenhum módulo 00-x o tocou.

## F7 — `next_observation` da `phase-solution`: PENDENTE

**Inalterado.** `engine/episode.py:821-828` na branch (mesmas linhas na main): a descoberta de vitória guarda `consequence: {"phase_state": "won", "next_observation": [...]}` — a observação completa no instante da vitória. O diff de `episode.py` não toca esse trecho.

**Evidência executada (sonda P2b):** `query_for_agent()` — o caminho "seguro" — devolve `payload.consequence = {'goal_distance': 5, 'next_observation': [0.1, 0.2, 0.3], 'phase_state': 'won'}` (e o mesmo dentro de `metadata`, duplicado). A sanitização remove `state`/`action`, mas `consequence` não é chave privada e `next_observation`/`goal_distance` não estão na denylist: a impressão digital sensorial do momento de B chega ao agente por um caminho sanitizado. Nenhum módulo 00-x trata o caso; o MASTER-PLAN não o lista nominalmente como lacuna restante.

## F8 — Célula-objetivo herdada no acervo espacial: PENDENTE

**Inalterado.** O diff de `episode.py` não toca `_record_spatial_visit` (`:1412` na branch), `spatial_map_knowledge` (`:1381`) nem `engine/individual_map.py` (diff vazio). Ao vencer, o agente continua registrando a célula de B como visita espacial comum, sem exclusão e sem marca de proveniência de vitória; a herança continua semeando o mapa individual com ela (`_ensure_individual_map_seeded`); o cérebro continua recebendo extents/densidades direcionais (`individual_map.py:105-150`) que apontam para o território conhecido — que inclui B.

**Evidência por teste existente (não executado por mim neste arquivo, mas lido):** `tests/test_integration_consolidation.py:167-184` (`test_child_knows_cells_of_the_whole_lineage`) continua afirmando que o neto conhece as células dos ancestrais. Nenhum teste novo delimita o quanto o mapa herdado pode orientar, e nenhum módulo 00-x (00-01 a 00-31) menciona a célula-objetivo. A distinção "mapa herdado legítimo" vs. "proxy de B" continua inexistente no código. É, como na 1ª auditoria, o ponto cego central desta frente — agora com o agravante de que a correção dos sensores torna este o canal indireto mais forte que resta.

## F9 — `apply_progress_feedback` (±1 por distância a B): PENDENTE

**Inalterado.** `domain/scoring.py` tem diff vazio. `ScoreTracker.apply_progress_feedback(delta ∈ {-1,+1}, distance_before, distance_after)` continua existindo (`domain/scoring.py:151-180`), `progress_feedback_target` continua sempre `None` (`engine/episode.py:209`, copiado no respawn `:2377,2445`), e **não há nenhum chamador em `src/`** — só o teste `tests/test_domain_experience_scoring_movement.py:211-227`, que eu executei (passou, dentro dos 112). Ou seja: o método continua sendo testado como comportamento **válido**, não como código proibido. Uma única chamada futura reativa a recompensa por proximidade que o plano mestre §2.2 proíbe. Nenhum módulo 00-x o removeu ou marcou como proibido, e não existe teste de ausência de chamadores.

## F10 — `report_wrong_path` (−1 por "caminho errado"): PENDENTE

**Inalterado.** `engine/episode.py:2281` (`report_wrong_path(reason)`, emite `path.wrong` com qualquer string, sem validação contextual) e `ScorePolicy.wrong_path = -1` (`domain/scoring.py:38,90-92`) são idênticos nas duas branches. Testes seguem exercendo-o como válido (`tests/test_episode_collective_queries.py:123-146`, lidos, não executados por mim). Se um controlador externo o chamar, viola `REGRAS_DO_PROJETO.md` §2.5 — e `wrong_paths` continua pesando no ranking (`evolution/evaluation.py:77,231`, inalterado). Nenhum módulo 00-x o tocou.

## F11 — Política positiva por classe de acesso: PARCIAL

**O que a branch construiu (real):**
- `engine/events.py:9-15` — enum `AccessClass` (`PUBLIC`, `INDIVIDUAL`, `RESTRICTED`, `MISSION_SECRET`, `DEBUG`); `WorldEvent` carrega `experiment_id`, `episode_id`, `actor_id`, `target_id`, `decision_id`, `action_id`, `consequence`, `access_class`, `schema_version`, `provenance` (módulo 00-02, commit `fe36589e`).
- `engine/events.py:118-165` — `EventBus(require_context=True)` exige `experiment_id`, `episode_id` e `access_class` explícita em publicação normativa (módulo 00-19, commit `83f61c32`).
- `engine/world.py` — `World.emit_event()` aceita `access_class=None` como ausência explícita e rejeita a omissão quando `require_context=True`; fora do modo normativo, `None` volta a mapear para `PUBLIC` (módulo 00-25, commit `852390fc`). As 36 chamadas internas passam classe explícita; eventos de objetivo/fase e `zone.enter` em zona GOAL são `MISSION_SECRET` (`engine/objectives.py:117-190,437`, `engine/physics.py:575`).
- `memory/world_knowledge.py:1080-1090,1106-1140` — `publish_message()`/`queue_message()` exigem `AccessClass` explícita e **rejeitam** `RESTRICTED`/`MISSION_SECRET`/`DEBUG` no canal coletivo (só `PUBLIC` e `INDIVIDUAL` com `recipient_id` passam). Isso é barreira real no canal chat.
- `memory/experiment_namespace.py` (novo) + `ensure_experiment_namespace` em `CollectiveMemory`, `WorldKnowledgeMemory`, `PopulationMemoryManager` e repositórios: banco de outro experimento é rejeitado; importação com `experiment_id` divergente é rejeitada (`collective_memory.py:866-869`). `CoreService._new_session()` passa `experiment_id` ao `WorldKnowledgeMemory` (módulo 00-26).

**Por que é só PARCIAL — três falhas de fechamento, todas verificadas:**
1. **Nenhum consumidor filtra por classe.** `EventBus._deliver()` entrega todo evento a todos os handlers sem olhar `access_class`; `grep access_class` em `domain/scoring.py`, `persistence/`, `service/`, `memory/decision.py`, `memory/semantic_knowledge.py`, `memory/population_memory.py` retorna zero. `ScoreTracker.consume()` continua lendo `world.recent_events` (incluindo eventos `MISSION_SECRET` de objetivo — uso legítimo do avaliador, mas sem barreira: nada impediria um consumidor novo de ler `objective.completed`/`phase.won` e realimentá-lo). A classificação é metadado, não controle de acesso. O próprio módulo 00-25 admite: "não afirma que todos os consumidores downstream já a aplicam uniformemente".
2. **O modo estrito é opt-in por construção, não propriedade do sistema.** `EpisodeRunner` só faz `self.world.events.require_context = True` quando recebe `experiment_id` (`engine/episode.py:149-156`). O fluxo A→B — o executor de referência — **não passa**: `_make_life()` recebe `experiment_id` como parâmetro e não o repassa ao `EpisodeRunner` (`examples/run_a_to_b_population.py:234,263`, byte-idêntico nas duas branches). Também não passam: `examples/run_reference.py:44`, `examples/run_single_goal.py:46`, `lab/replay.py:79`, `lab/episode_benchmarks.py:156`, `curriculum/orchestrator.py:95`. Só o fluxo gerenciado via `Population` (`evolution/population.py:216-221`, que repassa `experiment_id`) e o `CoreService` operam em modo estrito. Qualquer novo `EpisodeRunner(...)` sem o argumento volta silenciosamente ao modo permissivo com default `PUBLIC`. O MASTER-PLAN registra isso (módulo 00-19: "o modo estrito ainda não foi ativado globalmente: o fluxo real de `EpisodeRunner` não recebe uniformemente o `experiment_id`").
3. **Eventos de bootstrap não são reescritos.** Eventos gerados antes de `configure_event_context()` continuam sem `experiment_id`/`episode_id` (admitido no módulo 00-25). E `WorldEvent.from_dict()` assume `PUBLIC` quando a classe está ausente (`engine/events.py:72`) — envelopes importados sem classificação entram como públicos por default.
4. **Escape hatch no namespace gerenciado.** `_new_session()` usa `allow_legacy_namespace_adoption=True` (`service/core_service.py:968-972`): um banco legado com histórico pode ser carimbado retroativamente com o `experiment_id` da sessão. O risco prático é baixo (o diretório é `runs/<experiment_id>/`), mas a garantia "banco de outro experimento é rejeitado" tem uma exceção explícita no caminho gerenciado.

**Testes executados por mim:** `tests/test_event_envelope.py` passou dentro dos 112. Os 88 passed alegados pelo módulo 00-25 não foram reexecutados por mim como bateria isolada.

## F12 — Contratos semânticos de sensores/ações: PARCIAL

**O que existe (real):** `domain/interface_contract.py` (novo, commit `732fd2ae`, módulo 00-09) — `InterfaceContract` com `kind`, `contract_id`, `version`, `width`, `semantics`, `unit`, `normalization`, `parameters`, `access_class`, assinatura canônica SHA-256. `SensorDescriptor` ganhou `semantic_version`/`unit`/`normalization`/`parameters`/`access_class` e a propriedade `.contract` (`domain/sensors.py:23-48`). Na restauração de snapshot, `_parse_interface_contracts()`/`_validate_interface_contracts()` comparam assinaturas canônicas e rejeitam mudança de significado com mesma dimensão (módulo 00-29, commit `4a556ea2`).

**Limites:**
- **Nenhum consumidor de `.contracts` existe no caminho de observação.** `git grep "\.contracts"` em `src/` na branch só retorna a definição e o uso em snapshot; `SensorSuite.observe()` (`domain/sensors.py:78-90`) continua verificando só tamanho e finitude. Um sensor com semântica trocada mas mesma dimensão passa em `observe()` sem que ninguém consulte o contrato.
- `expand_brain()` (`evolution/brain_upgrade.py`) tem diff vazio: continua puramente dimensional.
- `SensorDescriptor.access_class` default é `"public"` para **todos** os sensores — inclusive o `GoalVectorSensor` proibido (F1). O rótulo não é derivado de nenhuma análise; é um campo com default permissivo, igual ao default `PUBLIC` que o módulo 00-25 removeu do `World`.

**Testes executados por mim:** `tests/test_interface_contracts.py` e `tests/test_snapshot_interface_contracts.py` passaram dentro dos 112. A validação em snapshot é comprovada; a aplicação em runtime não existe.

## F13 — Payload cooperativo opaco: PENDENTE

Módulo 00-30 (commit `10c121dd`): `TeamMessage.payload_contract` (`cooperation/team.py:18,26-34`) e `CooperativeDecisionCodec.payload_contract` (`cooperation/codec.py:76-85`) verificam `version == 1`, `width == len(payload)` e `semantics` ser string não vazia. A semântica é texto livre — o valor canônico é `"saída cooperativa numérica ordenada por dimensão"`. Nada no contrato diz **o que** cada float significa, e nada impede a rede de codificar direção/coordenada nos floats. O `decode` continua rejeitando só por versão/largura divergente. Codificação de B por este canal nunca foi demonstrada (por isso não é "defeito comprovado"), mas o controle que a fecharia não existe: o canal continua opaco, agora com um carimbo de versão.

## F14 — `WorldBoundarySensor`: PENDENTE

Inalterado (`domain/sensors.py:522-565` na main, mesmas linhas na branch; diff vazio no trecho). Quatro distâncias às bordas em eixos globais — não carrega B, mas entrega posição absoluta; com fase fixa, permite memorizar onde B fica. Não está nos sensores default e nenhum código em `src/` o usa (só `tests/test_world_boundary_sensor.py`, executado por mim dentro dos 112, passou nas duas versões). Risco, não defeito provado — e nenhum módulo 00-x o avaliou.

## F15 — `LearnedSkillSensor`: PENDENTE

Inalterado (`domain/sensors.py:92-121`). Continua consultando a habilidade validada mais forte e injetando `(confiança, ação[0], ação[1])` em toda observação, sem decisão neural de consultar ou não. Fora do escopo da Fase 0; nenhum módulo 00-x o tocou.

## F16 — Canal de oferta espacial: PENDENTE

Inalterado e continua sem produtor: `_pending_collective_map_messages` só é lido e deletado (`engine/episode.py:1561,1609` na branch); nenhuma atribuição além da inicialização existe em `src/`. O vetor `(1.0, dx, dy)` para a célula ofertada (`_spatial_chat_decision_features`, `episode.py:1378-1400` na main) continua sendo código-morto — e continua sem nenhum filtro de célula-objetivo para o dia em que for reativado. A branch adicionou observabilidade para tipos desconhecidos (`_unhandled_collective_messages`, módulo 00-16), mas nada sobre ofertas espaciais.

## F17 — `ChatMemory` legado: PENDENTE

Inalterado (`memory/population_memory.py:509-627`; o diff do arquivo é só namespace do `PopulationMemoryManager`). Aceita payload arbitrário sem sanitização; sem uso em `src/` (só testes). Superfície morta, não vazamento ativo — e sem barreira caso seja reutilizado.

## F18 — Vitória vira recompensa herdada: PENDENTE

Inalterado. Ao vencer, `report_discovery("phase-solution:…")` emite `discovery.new`, pago com +2 (`domain/scoring.py:82-100`, diff vazio); `reward = score − previous_score` inclui esse +2 (`engine/episode.py:838`); `learning_memory.record_outcome(observation, action, reward)` (`engine/episode.py:845-860`) grava o contexto vencedor com esse reward; os descendentes herdam a memória. Não é coordenada de B — é **informação de sucesso de B saindo do avaliador via memória/herança**, um dos mecanismos que o objetivo fundamental lista. Nenhum módulo 00-x alterou a cadeia; o ranking `score` (completed só como desempate) também continua o default (`evolution/evaluation.py:189-196`, inalterado).

## F19 — `interpret()` com confiança 1,0: PENDENTE

Inalterado (`memory/semantic_knowledge.py:180`, diff vazio no arquivo): `confidence = 0.5 if outcome in {"partial","unknown","uncertain"} else 1.0`. Uma única mensagem vira "fato" com confiança máxima no nível semântico. Fora da Fase 0; nenhum módulo 00-x o tocou. (Pertence mais à Frente 2/3 do que a vazamento de B, mas registro aqui porque uma mensagem com conteúdo de B herdaria confiança máxima pelo mesmo caminho.)

## F20 — Publicação só-de-aliases agora levanta `ValueError`: NÃO COMPROVADO

A rejeição de mensagem vazia após sanitização já existia na main (`memory/world_knowledge.py:808`); a correção do módulo 00-01 **ampliou o conjunto de payloads que a atingem**: um payload composto só de aliases de B agora levanta `ValueError("A mensagem ficou vazia…")` em vez de ser entregue com o alias intacto (observado na sonda P1: sem campo benigno junto, a publicação falha). Os chamadores não capturam: `EpisodeRunner.publish_collective_message()` (`engine/episode.py:1896-1924`) e `_dispatch_collective_publication()` (`:1998-2009`) repassam a exceção; a publicação é disparada a partir de decisão neural durante o passo. Em tese, um cérebro que aprove uma publicação cujo payload é só espacial aborta o passo com exceção em vez de ter a mensagem descartada. **Não demonstrei o crash em fluxo real** — as publicações reais são agregados de evidência com campos não-espaciais — por isso NÃO COMPROVADO, e não REGRESSÃO. Mas é uma aresta fail-closed que merece um teste de regressão (publicar alias-only via `EpisodeRunner` e observar descarte gracioso em vez de exceção) antes de ser considerada fechada.

## Novos riscos introduzidos pela correção

1. **`EventBus` engole exceções de handlers (mudança de semântica de falha).** Na main, `dispatch_pending()` chamava `handler(event)` sem `try` — a exceção propagava e abortava o despacho. Na branch, `_deliver()` (`engine/events.py:173-183`) captura toda `Exception`, registra `DispatchFailure` em memória e **continua despachando**. O journal é volátil até exportação manual (`failures_snapshot()`/`restore_failures_snapshot()`, módulo 00-31) e o retry é manual (`retry_failed()`). Efeito prático para esta frente: se um handler que deveria aplicar uma barreira falhar, a falha não aborta mais nada — fica registrada num journal que ninguém é obrigado a ler. É desenho deliberado (módulo 00-10), não bug; mas inverte o default de falha de "ruidoso" para "silencioso com registro", exatamente no subsistema que agora carrega a classificação de acesso. Nenhum teste prova que uma falha de handler relevante a B seria notada.
2. **Strict mode fragmentado (F11, item 2).** A correção cria dois regimes — gerenciado estrito e standalone permissivo — decididos por argumento de construtor em cada call-site. Cada novo fluxo que esquecer `experiment_id` nasce permissivo sem nenhum aviso. Isso não é regressão em relação à main (que era permissiva em tudo), mas é uma **nova forma de divergência silenciosa**: o mesmo código roda com garantias diferentes conforme quem o construiu, e nada no runtime denuncia o regime.
3. **`allow_legacy_namespace_adoption=True` no fluxo gerenciado (F11, item 4).** Escape hatch explícito na garantia de namespace, no caminho que deveria ser o mais rigoroso.
4. **Aresta fail-closed da publicação (F20).** Ver acima.
5. **Nenhuma regressão funcional encontrada.** Os 112 testes focados passaram na branch; nenhum comportamento anteriormente correto que eu tenha testado deixou de funcionar. Em particular, o fluxo A→B continua removendo defensivamente o `GoalVectorSensor` (`examples/run_a_to_b_population.py:276-295`, byte-idêntico) — defesa em profundidade preservada, agora redundante com a proibição.

## Avaliação da qualidade dos testes (nesta frente)

- **Forte onde a correção é real:** os testes de vazamento de fase 1 (17, executados) cobrem configuração, snapshot, leitura direta, proximidade e zona GOAL com tipo alternativo; os de fronteiras coletivas (20, executados) parametrizam os 14 aliases do módulo 00-01. São testes de comportamento (publicar→ler, construir→falhar), não de existência de código.
- **Fraca onde a correção é só rótulo:** não existe teste que prove que um evento `MISSION_SECRET` **não chega** a um consumidor que não deveria lê-lo — porque nenhum consumidor filtra. Não existe teste que prove que um `EpisodeRunner` sem `experiment_id` opera em modo permissivo **e que isso é detectado** — o modo permissivo é silencioso por desenho. Não existe teste de ausência de chamadores de `apply_progress_feedback`/`report_wrong_path`.
- **Ausências que os próprios módulos admitem:** o módulo 00-01 admite a falta de política positiva; o 00-25 admite a falta de filtragem downstream; o 00-23 (revalidação do portão) lista as cinco lacunas bloqueadoras — e o MASTER-PLAN mantém a **Fase 0 aberta** após o módulo 00-31, sem nova revalidação de portão registrada depois do 00-23. Ou seja: 8 módulos foram implementados após a última revalidação integrada sem que o portão fosse reavaliado. A contagem de suíte alegada (2.307–2.342) cresce monotonicamente, mas mede volume, não fechamento.
- **O que eu executei vs. o que só li:** executei 112 testes focados na branch e 73 na main, mais as sondas P1/P1b/P2/P2b/P3/P4/P5/P6. Não executei a suíte completa em nenhuma das branches; não executei `test_integration_consolidation.py` (apenas li o teste da célula herdada e o da recompensa bruta). As alegações de suíte completa dos módulos são relatos deles, não minhas.

## O que a correção não é (resposta à pergunta central, nesta frente)

A correção **eliminou** a limitação arquitetural central desta frente — o segredo de B deixou de ser uma convenção de configuração no caminho dos sensores e passou a ser uma proibição executável em configuração, snapshot e leitura direta. Isso é mudança estrutural, não camada.

Mas a correção **não eliminou** o padrão que produziu o problema: a barreira continua vivendo em listas e rótulos espalhados, não num único mecanismo verificável. Provas:
- Dois sanitizadores com listas diferentes (F4 vs. F5) — um foi ampliado, o outro nem tocado.
- Uma classe de acesso que ninguém aplica (F11).
- Um modo estrito que depende de cada call-site lembrar de passar `experiment_id` (F11).
- Três canais indiretos de B intocados (F6/F7/F8) e dois métodos latentes que revelam B por recompensa intocados (F9/F10).

Enquanto a política for "cada produtor se classifica, cada consumidor confia, cada sanitizador tem sua lista", cada novo alias, cada novo produtor e cada novo call-site reabre a mesma classe de defeito — e a próxima auditoria encontrará a mesma lista, só que maior. O passo que falta não é mais uma denylist: é **um único ponto de decisão** — todo dado derivado de B carimbado na origem como `MISSION_SECRET`, com entrega bloqueada por default em qualquer consumidor que não seja o avaliador, e com o modo permissivo exigindo opt-in explícito e audível em vez de ser o silêncio do default.

## Recomendações objetivas (ordem de prioridade, só desta frente)

1. **Unificar os sanitizadores (P0):** `_agent_safe_payload` deve compartilhar a mesma lista (ou, preferencialmente, a mesma política por classe) de `_sanitize_collective_payload`; hoje corrigir um não corrige o outro. Teste de regressão: a sonda P2 deve devolver payload sem aliases nas duas branches.
2. **Sanitizar `pending_rewards()` e `next_observation` (P0):** aplicar `_agent_safe_payload` (unificado) em `pending_rewards()` e remover `next_observation` do payload coletivo da `phase-solution` (ou, no mínimo, da chave `consequence` entregue ao agente). Teste: a sonda P2b deve devolver payload sem `cell`/`goal_distance`/`next_observation` em ambos os caminhos.
3. **Excluir/marcar a célula-objetivo no acervo herdado (P0):** não semear o mapa individual com a célula de B, ou marcá-la com proveniência de vitória e excluí-la das features; teste que meça o ganho de um cérebro com mapa herdado vs. sem ele num mapa novo.
4. **Fazer `AccessClass` valer (P0):** um consumidor que recebe `MISSION_SECRET` sem ser o avaliador deve falhar; o `EventBus` deve filtrar por classe ou os consumidores devem declarar as classes que aceitam, com teste que prove a não-entrega. Enquanto isso não existir, não chamar a classificação de "política".
5. **Tornar o modo estrito o default (P1):** `EpisodeRunner` sem `experiment_id` deve falhar ou registrar explicitamente o modo permissivo; `_make_life` deve repassar o `experiment_id` que já recebe. Hoje o executor de referência roda permissivo sem avisar.
6. **Remover ou trancar os métodos latentes (P1):** deletar `apply_progress_feedback` e `report_wrong_path`, ou marcá-los como proibidos com teste de ausência de chamadores. Manter código testado como válido que o plano proíbe é manter o atalho à distância de uma chamada.
7. **Tratar a aresta fail-closed (P2):** publicação cujo payload sanitiza para vazio deve ser descartada com registro, não levantar exceção no meio do passo (F20); teste de regressão via `EpisodeRunner`.
8. **Revalidar o portão da Fase 0 (P1):** 8 módulos após a última revalidação (00-23); o portão continua aberto no MASTER-PLAN. Revalidar antes de qualquer novo módulo 00-x.

## Veredicto final (Frente 1)

**Evolução real, incompleta e honesta nos seus próprios documentos.** O achado mais grave da primeira auditoria — B entregue ao cérebro por rota autorizada — está **resolvido de forma comprovada por execução**, não por alegação. A sanitização do chat melhorou de forma comprovada para os aliases conhecidos. Todo o resto desta frente está **parcial ou pendente**, e os documentos da própria correção dizem isso: Fase 0 aberta, política positiva pendente, filtragem downstream pendente, modo estrito não global. A arquitetura está evoluindo na direção pretendida no ponto em que a correção removeu um mecanismo; nos demais pontos, ela adicionou rótulos e listas sobre a mesma estrutura — e a estrutura continua permitindo que informação de B (célula, observação de vitória, sinal de vitória, recompensa por proximidade latente) alcance os descendentes por caminhos que nenhum teste atual vigia.
