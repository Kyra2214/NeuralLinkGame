# Auditoria independente — 04. Testes, validação e critérios de conclusão

**Repositório:** `Kyra2214/NeuralLinkGame` — https://github.com/Kyra2214/NeuralLinkGame
**Ref auditado (main):** `962c421b2da03fb994c10b5ba52314ceb73327d3` — "Corrige nascimentos escalonados que nunca viravam membros ativos (#23)"
**Branch de auditoria comparada:** `origin/fix/key-door-chat-stall-audit-2026-12-07`, HEAD `004c4e9ad8809b310c0f0f83f2809af37a9927cb`
**Data da auditoria:** 2026-12-08
**Fatia:** testes, validação e critérios de conclusão (somente leitura)

## 0. Método e limites — ler antes de usar os números

- Clone próprio somente-leitura em `/tmp/nlg-tests` (main) e worktrees em `/tmp/nlg-audit2` (branch de auditoria) e `/tmp/nlg-ad11534` (commit de referência do README). Nenhum arquivo do repositório foi alterado; `git status` limpo ao final.
- Contagens foram obtidas com `pytest --collect-only` num venv em `/tmp` (Python 3.12.3, pytest 9.2.0, `PYTHONPATH=src`). **A suíte completa NÃO foi executada** — a tarefa desta fatia autoriza `collect-only` e leitura de testes, não execução. Portanto:
  - "Coletado" ≠ "passou". Classificações abaixo baseiam-se na **leitura do código do teste** (o que ele realmente afirma) e nos registros de execução citados nos próprios `audit-notes/module-*.md` e em `docs/OPERATIONS.md`, não numa execução minha.
  - Quando um módulo cita "N passed", informo a fonte e o escopo da bateria (quase sempre focalizada, com sobreposição entre baterias — os números não somam).
- O plano mestre citado é `audit-notes/MASTER-PLAN-consolidated-architecture-audit-2026-12-07.md`, que **não existe na main** — foi lido via `git show origin/fix/key-door-chat-stall-audit-2026-12-07:...` (631 linhas). Os módulos 01–12 existem na main (`audit-notes/module-01.md` … `module-12.md`).
- Classificações usadas: **Confirmado** / **Parcial** / **Sem validação suficiente** / **Não implementado** / **Não foi possível verificar**. "Parcial" aqui significa: há teste que prova parte da alegação, mas a alegação completa (ou o defeito reproduzido pelo módulo) não está coberta.

## 1. Mapa da suíte na main (962c421b)

| Medida | Valor | Como obtido |
|---|---|---|
| Arquivos de teste Python | 168 (+ 2 fixtures em `tests/fixtures/parity/`) | `find tests -name '*.py'` |
| Testes coletados | **2.247** | `pytest tests --collect-only -q` — 10,99 s, 0 erros de coleta |
| Casos parametrizados (`[...]`) | 607 dos 2.247 | contagem nas linhas coletadas |
| Arquivos de teste Kotlin (JUnit) | 20 | `find android -path '*src/test*' -name '*.kt'` |
| `conftest.py` | **nenhum** (nem em `tests/`, nem na raiz) | `find . -name conftest.py` |
| Configuração pytest (`pytest.ini`, `setup.cfg`, `[tool.pytest]` no `pyproject.toml`) | **nenhuma** | busca em `pyproject.toml` e arquivos de config |
| Marcadores pytest | só `parametrize` (116 ocorrências) e 1 `filterwarnings` | grep em `tests/*.py` |
| Arquivos que usam `tmp_path` | 70 de 168 | grep |
| Arquivos que tocam SQLite | 37 de 168 | grep `sqlite` / `.sqlite3` |
| `time.sleep` em testes | 0 ocorrências | grep |
| `random.random` / `randint` / `np.random` sem seed em testes | 0 ocorrências | grep |

### 1.1 Cobertura por área (classificação por nome de arquivo; áreas se sobrepõem)

| Área | Testes coletados (aprox.) | Principais arquivos |
|---|---|---|
| Ambiente de treino / executor A→B / episódios / exemplos | ~552 | `test_example_run_a_to_b_main_loop.py` (47), `test_episode_replay.py` (43), `test_episode_memory_repository.py` (50), `test_grid_phase.py` (93) |
| Memória (individual, coletiva, semântica, episódica, chat) | ~487 | `test_population_memory_orphans_and_merge.py` (42), `test_collective_memory_integrity.py`, `test_semantic_knowledge.py` (10) |
| CLI / serviço / laboratório | ~280 | `test_cli_main.py` (67), `test_cli_expected_errors.py` (64), `test_core_service.py` |
| Objetivos / eventos / elementos / cenário | ~213 | `test_domain_objectives_elements.py`, `test_objective_conditions.py`, `test_scenario_advanced_behaviors.py` |
| Física / movimento / grade | ~206 | `test_interactions_scenario_sensors_physics.py` (43), `test_tick_movement.py`, `test_physics_collision_geometry.py` (**1**), `test_physics_broadphase.py` (**1**), `test_physics_world_bounds.py` (2) |
| Persistência / atomicidade / recovery | ~203 | `test_persistence_evolution_gaps.py` (23), `test_atomic_publish.py` (3), `test_run_recovery.py` (4) |
| População / evolução / ranking / seleção | ~178 | `test_evolution_benchmark_validation_and_cli.py` (33), `test_stable_ranking.py`, `test_multi_generation_progression.py` (3) |
| Aprendizagem individual / planejamento / curiosidade | ~145 | `test_learning_analysis_edges.py` (62), `test_individual_planning.py` (13), `test_contextual_planning.py` (10) |
| Editor / Android (contratos Python) | ~98 | `test_android_ui_contract.py` (34), `test_phase_gallery.py`, `test_prefab_repository.py` |
| Cooperação / comunicação / time | ~87 | `test_cooperative_codec_edges.py` (23), `test_team_bus_and_board.py` (11), `test_team_cooperation.py` (5) |
| Sensores / observação | ~71 | `test_ray_sensor_geometry.py` (11), `test_observation_mask.py` (3), `test_sensor_layout.py` (1), `test_world_boundary_sensor.py` (6) |
| Cérebro neural / topologia | ~37 | `test_neural_reference_calculations.py` (9), `test_neural_network_lifecycle.py` (4), `test_evolvable_topology.py` |

Leitura: a suíte é **grande e fortemente concentrada em contratos, CLI, persistência e executor A→B**. As áreas que o plano mestre considera o núcleo científico — cérebro neural (37 testes), sensores (71, dos quais `test_sensor_layout.py` tem 1), generalização/transferência (ver §7) — são as mais finas. O nome do arquivo engana em dois casos: a geometria de colisão "real" vive em `test_interactions_scenario_sensors_physics.py` (43), não em `test_physics_collision_geometry.py` (1 teste coletado).

## 2. As contagens alegadas estão desatualizadas — e isso é verificável

| Fonte | Alegação | Verificação nesta auditoria |
|---|---|---|
| `README.md:37` | "CI aprovou **662 testes Python e 14 subtests**, compilou o APK debug" — referência `main` no commit `ad11534` (2026-12-05) | **Correto para `ad11534`, errado como fotografia da main atual.** Collect-only em worktree de `ad11534`: **663 coletados** (diferença de 1 teste, irrelevante). Na main `962c421b`: **2.247 coletados**. |
| `docs/STATUS.md:8` | "Suíte Python: 662 testes e 14 subtests aprovados em 17,18 s" | A própria `STATUS.md:5` admite que a evidência CI pertence a `ad11534` e "permanece histórica". O número é citado como se fosse o estado atual, mas está 3 dias e **+1.584 testes** defasado. |
| `CHANGELOG.md:24` | "Validação final: **2212 testes e 33 subtests aprovados**" | Compatível com a coleta atual (2.247): a suíte cresceu ~35 testes desde esse registro. É o número mais próximo da realidade — mas não há registro de execução correspondente à main `962c421b` em nenhum documento. |
| `docs/OPERATIONS.md` (CI #596–#608) | #596: 639 aprovados + 8 falhas; #597: 645 + 2 falhas; #598: 646 + 1 falha; #600: 647 aprovados, APK publicado; #606: 648 Python OK, APK falhou; #607: falhou por falta de `android/gradlew`; #608: 648 aprovados, APK publicado | Série coerente entre si (647–648 testes em 2026-12-04), mas **incompatível com 2.212/2.247** — são contagens de outro ponto da história (antes da expansão de testes da auditoria). O commit da CI #608 (`7962ff5f…`) **não foi encontrado neste clone** (`git cat-file` falha), portanto não pude conferir se ele é ancestral da main atual. |
| Crescimento `ad11534` → main | — | **147 commits, 79 arquivos novos de teste, 40 arquivos novos em `src/`** (`git diff --name-only ad11534..main`). A expansão é real e vem dos merges das branches de auditoria/fases 11–13 e das correções fase 1/2. |

Consequências:

1. **Não existe, no repositório, evidência de uma execução completa verde sobre a main `962c421b`.** O último verde documentado com APK é a CI #608 (648 testes, commit não localizável neste clone); depois dela vieram os merges #20–#23. O README apresenta um número de 2026-12-05 como estado atual.
2. **"14 subtests" não é verificável por coleta.** Só 4 arquivos usam `subTest` (`test_chat_and_inherited_memory.py`, `test_episode_time_limit.py`, `test_execution_budget.py`, `test_ray_sensor_geometry.py` — 5 ocorrências no total). "14 subtests aprovados" é uma contagem de execução (runtime), não de coleta; nenhum documento explica como é contada, e ela permaneceu congelada em 14 enquanto a suíte triplicou — improvável que ainda seja exata.
3. Os números "N passed" nos módulos 01–12 são **baterias focalizadas executadas nos ambientes daqueles auditores** (vários relatam que o pytest nem estava instalado no ambiente deles — ver §7, Módulo 1). Não devem ser lidos como "a suíte passou".

## 3. A CI realmente roda o que o README alega? — Não, não mais

Workflow `.github/workflows/android-apk.yml` (main):

- **Python:** `setup-python 3.13` → `pip install pytest coverage` → `PYTHONPATH=src python -m coverage run --branch -m pytest -q -rs` → `coverage report -m --include=` **apenas 7 arquivos** (`curriculum/orchestrator.py`, `curriculum/dataset.py`, `evolution/topology.py`, `persistence/atomic_publish.py`, `domain/phase_validation.py`, `persistence/json_document.py`, `cooperation/codec.py`). **Não há `--fail-under`, nem limite de cobertura, nem relatório de cobertura global.** A cobertura existe como informação, não como portão.
- **Android:** Gradle 8.14.8, `:app:assembleDebug`, depois `:app:testDebugUnitTest`, publicação do APK como artefato (14 dias) e dos relatórios JUnit (7 dias).
- **Gatilhos:** push em `main` só quando mudam `android/**`, `src/**`, `pyproject.toml`, `tests/**` ou o próprio workflow; PR com os mesmos filtros de caminho. Ou seja, **mudança só em `docs/` ou `audit-notes/` não dispara CI** — e foi exatamente esse tipo de commit que dominou o período 2026-12-06–08.
- **Contradição documental sobre JUnit/Kotlin (achado):** o commit `7f7570bf` ("ci(android): make Kotlin unit tests blocking") tornou o JUnit bloqueante, e o workflow atual **não tem `continue-on-error`** (grep confirma). Mas `docs/STATUS.md:13` e `docs/OPERATIONS.md:10` afirmam que o workflow executa `:app:testDebugUnitTest` "em modo informativo (`continue-on-error: true`)" e que "falhas JUnit/Kotlin não bloqueiam o job". **A documentação descreve o comportamento antigo; o workflow atual é o oposto.** (O próprio `STATUS.md` também diz, em outra linha, que JUnit é "informativo" — contradição interna.)
- **Histórico recente de CI (em `docs/OPERATIONS.md`):** após o verde #600, a #606 passou em Python (648) mas **falhou ao compilar o APK** (não resolveu `org.jetbrains.kotlin.android:2.0.21`) e a #607 **falhou por ausência de `android/gradlew`**. A #608 voltou a publicar APK. Ou seja, "compilou o APK debug" é verdadeiro para alguns commits e falso para outros — não é propriedade estável da main.
- **Benchmark de aprendizagem** (`.github/workflows/learning-benchmark.yml`): é `workflow_dispatch` **manual** (seeds padrão `11,23,37`, 6 gerações, pop 8, 160 passos), não roda em push/PR. Não há evidência no repositório de que tenha rodado sobre a main atual. O critério 18 do plano mestre (multi-seed com controles) **não tem execução automática**.

## 4. Regressão para vazamentos de B — o ponto mais forte da suíte, com um limite estrutural

Arquivo central na main: `tests/test_phase1_goal_leakage_regressions.py` — **14 testes coletados** (8 funções, 1 parametrizada com 7 valores):

| Teste | O que prova |
|---|---|
| `test_goal_vector_requires_explicit_context_and_snapshot_is_fail_closed` | `_sensor_from_dict({"type": "goal_vector"})` e `IndividualSnapshot.from_dict(...)` sem autorização levantam `ValueError` ("autorização") |
| `test_goal_vector_can_only_be_restored_with_explicit_boolean_authorization` | Com `allow_goal_guidance=True` (duas vezes: `from_dict` e `instantiate`) o sensor é restaurado — **o caminho autorizado existe e funciona** |
| `test_phase_metadata_authorization_must_be_real_boolean` (7 valores: `"false"`, `"true"`, `0`, `1`, `None`, `[]`, `{}`) | Metadata textual/não-booleana é rejeitada — **é o teste que fecha o achado A35 do Módulo 12** |
| `test_phase_metadata_false_boolean_and_missing_authorization_are_safe` | `False`/ausente não cria `GoalVectorSensor` |
| `test_legacy_sensor_snapshot_configuration_remains_supported_without_privilege` | `{"type": "rays"}` continua funcionando; `RaySensor.ignored_entity_types == ("goal",)` |
| `test_goal_zone_with_alternate_textual_entity_type_is_hidden_from_ray_and_proximity` | Zona GOAL com `entity_type="beacon"` é invisível a raio e proximidade (`(1.0, 0.0)`, `nearest_target is None`) |
| `test_non_goal_zone_remains_a_valid_ray_target` | Zona SAFE continua sendo alvo válido (controle positivo — o filtro não cega tudo) |
| `test_normal_a_to_b_path_has_no_goal_vector_sensor_or_goal_direction` | No caminho normal A→B não há `GoalVectorSensor` e a observação tem `len == input_size`, só floats |

Verificação no código (main): `src/neural_link_game/engine/phase_loader.py:50-52` rejeita `allow_goal_guidance` não-booleano; `src/neural_link_game/domain/individual_snapshot.py:137-138,173-174,248-249` faz o mesmo nas três portas; `src/neural_link_game/domain/sensors.py:657,672` bloqueia `goal_vector`/`proximity(goal)` sem autorização. O fix `e920095b` ("fix: close phase 1 goal location leakage paths", 2026-12-06) **está na main**.

**O limite:** na main, `allow_goal_guidance=True` **ainda é um caminho legítimo** que entrega o vetor até B ao cérebro. Isso é coerente com o teste (`test_goal_vector_can_only_be_restored_with_explicit_boolean_authorization`), mas **tensiona o invariante 1/2 do plano mestre** ("B permanece exclusivamente no avaliador; nenhuma API fornece B ou proxy"). Na branch de auditoria esse caminho foi fechado: o teste acima foi **removido** e substituído por `test_goal_vector_cannot_be_restored_even_with_explicit_authorization`, `test_phase_metadata_true_cannot_authorize_goal_guidance`, `test_goal_vector_direct_read_and_target_query_are_fail_closed` e `test_goal_proximity_is_rejected_in_sensor_configuration_and_snapshot` (diff main→audit: +98 testes, −3 removidos; os 3 removidos são exatamente as permissões de orientação a B). **Classificação na main: Parcial** — a regressão prova "sem autorização, sem vazamento", mas não prova "não existe autorização que entregue B".

Outros arquivos que tocam o tema: `tests/test_world_boundary_sensor.py` (6), `test_skill_transfer_matrix.py` e `test_retention_consolidation_and_serialization.py` (mencionam `goal_leak`/orientação em asserts de herança), `test_lab_observability.py`. Nenhum deles testa vazamento via **memória coletiva, chat ou herança semântica** com a mesma força do arquivo de fase 1 — ver §7, Módulo 5 (A18).

## 5. Integração percepção → decisão → ação → memória

Não há um arquivo chamado "integração ponta a ponta"; a integração é provada por três arquivos, com escopos diferentes:

- `tests/test_integration_consolidation.py` — **13 testes** (o mais próximo de um teste de integração do ciclo 2+X). Cobre: publicação de evidência e recebimento por round (`test_life_in_2plusx_publishes_evidence_and_receives_each_round`), recém-nascido sem pai vendo experiência de vida morta, ofertas espaciais que não entram no depósito nem no mapa do recém-nascido, validação tardia sem bônus duplicado, linhagem avô→pai→filho, aceite vs. ignorar no mapa, **entradas do cérebro seguem o mapa individual e não o global** (`test_brain_inputs_and_output_follow_the_individual_map_not_the_global_one`), **posição oculta de B nunca chega às entradas neurais** (`test_hidden_goal_position_never_reaches_the_neural_inputs`), recompensa de descoberta diferida até confirmação independente, planos declarados a cada 10 passos, penalidade contextual só após 10 repetições. É a melhor evidência de integração da suíte — mas é **um único arquivo, 13 testes, todos em `tmp_path`**, e não exercita o executor A→B completo.
- `tests/test_memory_sensor_integration.py` — **6 testes**. Cobre: memória semântica e de habilidade validada chegando à observação neural, **contexto de memória não usado como ação prescrita** (`test_memory_context_is_not_used_as_a_prescribed_action`), conhecimento do pai herdado/recuperado por contexto e chegando ao cérebro do filho, episódio real gravando memória semântica e de ação, expansão de cérebro legado para as dimensões A→B. Prova a costura memória→sensor→cérebro; não prova decisão→ação→consequência percebida em loop fechado.
- `tests/test_example_run_a_to_b_main_loop.py` — **47 coletados**. Cobre o executor real (ordem `observe → decide → step`, vitória por transição física, criação de vida, CLI). É teste do executor, não do ciclo cognitivo completo: o cérebro é, nos testes, em grande parte roteado/scriptado (`_ScriptedBrain` em `test_integration_consolidation.py:267`).
- `tests/test_episode_memory_repository.py` (50) e `test_episode_replay.py` (43) provam persistência/replay de episódios, não aprendizagem.

**Lacuna:** não há teste que execute **percepção → decisão neural real → ação → consequência observada → memória → nova decisão influenciada pela memória** em loop fechado com um cérebro não-scriptado. O `test_integration_consolidation.py:349` (`test_runner_smoke_with_three_individuals_and_hundred_rounds`) é um smoke de 100 rounds, não uma prova de que a memória altera a decisão seguinte. Os testes de "decisão" usam cérebros scriptados ou verificam estruturas, não comportamento emergente.

## 6. Determinismo, reprodutibilidade e fragilidade

**Pontos fortes (verificados por leitura):**

- **Seeds explícitas:** 65 arquivos de teste mencionam `seed`. O padrão é passar seed como argumento, não depender de estado global: `tests/test_example_run_single_goal_main.py:102-115` (`test_same_seed_reproducible_except_episode_id`) roda seeds 4, 4 e 5 e afirma `docs[0] == docs[1]` e `trajectory` diferente para seed 5; `tests/test_episode_collective_queries.py:170` (`test_run_brain_is_deterministic_for_same_seed`); `tests/test_domain_experience_scoring_movement.py:312` (máscara determinística por tick/membro/seed); `tests/test_core_config_logging_random_memory.py:161-176` (stream aleatório derivado de Blake2 de seed+nome).
- **Sem dependência de relógio real, salvo 2 casos benignos:** `time.time()` só aparece em `tests/test_chat_and_inherited_memory.py:84-88` (janela `before <= created_at <= after` para um `created_at`) e `tests/test_collective_memory_boundaries.py:173` (timestamp de mensagem). Nenhum teste usa `sleep`, `datetime.now()` ou `monotonic`.
- **Isolamento de filesystem:** 70 arquivos usam `tmp_path`; o executor A→B recusa diretório de memória não vazio e trava o diretório (`run_a_to_b_population.py:487-500`); testes de CLI usam `monkeypatch.chdir(tmp_path)`.
- **Sem rede/subprocess nos testes de lógica:** `subprocess` só aparece nos testes de CLI/exemplos (invocação de `main()` via `capsys`/`monkeypatch`, não rede).

**Fragilidades encontradas:**

1. **Sem `conftest.py` e sem configuração pytest:** não há fixtures compartilhadas, nem `filterwarnings`, nem marcadores (`slow`, `integration`), nem `addopts`. Cada arquivo reinventa setup (ex.: `_goal_zone_world()` em fase 1, `_Env` em integração). Isso não é defeito de um teste, mas é **dívida de validação**: não existe um modo canônico de rodar "só regressões de B", "só integração" ou "só testes rápidos" — a ordem recomendada pelo plano mestre (§8) não é executável como seleção.
2. **Ordem de execução não é testada:** nenhum teste verifica independência de ordem (não há `-p no:randomly`, nem plugin de ordem); a suíte passa (segundo os registros) na ordem padrão de coleta. Não encontrei estado global mutável óbvio entre arquivos, mas também não há prova — e `test_stable_ranking.py:65-78` manipula "memória global" dentro do teste, o que mostra que estado global existe no código de produção.
3. **Benchmarks de escala mínima:** o benchmark multi-seed (`tests/test_evolution_benchmark.py`, 3 testes) usa `seeds=(3, 7)`, 3 gerações; `test_evolution_benchmark_validation_and_cli.py` (33) usa populações de tamanho 2 e `max_steps=1`. São testes de **forma do relatório** (chaves, agregados, rejeição de seeds inválidas/duplicadas), não de aprendizagem. O workflow de benchmark real é manual e nunca rodou na CI automática (§3).
4. **`test_example_run_single_goal_main.py:118`** afirma o caminho relativo `artifacts/single-goal-a-to-b.json` no stdout, mas o teste usa `monkeypatch.chdir(tmp_path)` — correto, porém frágil a quem rodar sem o isolamento (o teste depende do `chdir`, não do código).

## 7. Módulos 01–12: o que cada alegação realmente prova

Tabela-resumo (detalhes abaixo). "Bateria citada" = número de testes que o próprio relatório do módulo diz ter executado, no ambiente daquele auditor.

| Módulo | Status declarado no relatório | Classificação desta fatia | Bateria citada no módulo |
|---|---|---|---|
| 01 — documentação e contratos | Parcialmente conforme | **Parcial / Sem validação suficiente** | nenhuma contagem de execução; pytest ausente no ambiente |
| 02 — mundo, terreno e movimentação | Parcialmente conforme | **Parcial** | sem contagem consolidada |
| 03 — sensores, observação e planejamento | Parcialmente conforme | **Parcial** | sondas + testes focados; A02 reproduzido |
| 04 — exploração, pressão e penalidades | Parcialmente conforme | **Parcial** | 65 passed (bateria focada) |
| 05 — descoberta global, memória e conhecimento | Parcialmente conforme | **Parcial** | 240 passed + 19 subtests (consolidada); 31/30/81/224 em frentes |
| 06 — pontuação, ranking e seleção | Parcialmente conforme | **Parcial** | 104 / 41 / 128 passed |
| 07 — população/evolução | Parcialmente conforme (concluído documentalmente) | **Parcial** | 146 passed; bateria específica do módulo: **4 passed, 44 deselected** |
| 08 — persistência | Parcialmente conforme (concluído documentalmente) | **Parcial** | 184 / 77 / 16 passed (com sobreposição) |
| 09 — executor A→B | Parcialmente conforme | **Parcial** | 152 passed |
| 10 — ranking e seleção | Parcialmente conforme | **Parcial** | 46 / 77 passed (com sobreposição) |
| 11 — `max-steps` nos CLIs | **Conforme, sem achado novo** | **Confirmado** | 89 passed |
| 12 — configurações, CLI e exemplos | Parcialmente conforme (A35–A39) | **Parcial** | 549 passed, 9 subtests |

### 7.1 Módulo 01 — documentação e contratos — Parcial / Sem validação suficiente

O relatório declara "PARCIALMENTE CONFORME — sem violação nova de produção reproduzida, mas com contradições documentais e rastreabilidade de versão que impedem declarar a documentação plenamente coerente". Existem testes de contrato (`tests/test_code_docs_separation.py`, `test_json_document_contract.py`, `test_core_boundaries.py`), mas o próprio módulo registra que várias correções históricas foram classificadas como "integralmente corrigido **conforme registro de correção**" **sem reexecução por falta de pytest** no ambiente (ex.: OBS-01, MOV-01, MEM-01/MEM-02, EXP-02). Ou seja: parte da base de "corrigido" do Módulo 1 é **declaração + inspeção estática**, não execução. Nesta fatia, não executo a suíte completa (restrição da tarefa), então também não posso promover essas classificações — ficam como **não foi possível verificar por execução independente**.

### 7.2 Módulo 02 — mundo, terreno e movimentação — Parcial

Testes relevantes existem e são numerosos (`test_tick_movement.py`, `test_mini_grid.py`, `test_grid_phase.py` com 93 coletados, `test_interactions_scenario_sensors_physics.py` com 43). O módulo, porém, não apresenta uma bateria consolidada com contagem, e seu status é parcial por definição. Não há, nesta fatia, um teste que prove **todas** as combinações de corpo/sensor/componente — o próprio `docs/STATUS.md` (fase 3) admite que "nem todas as combinações […] estão certificadas".

### 7.3 Módulo 03 — sensores, observação e planejamento — Parcial

O achado central (A02) foi **reproduzido pelo módulo**: `_sensor_from_dict` reconstituía `GoalVectorSensor` a partir de snapshot sem autorização. Na main atual, o caminho de snapshot está coberto pelos testes de fase 1 (§4), e o fix `e920095b` está presente. Classificação **Parcial** (e não Confirmado) por dois motivos: (a) o caminho autorizado a B continua existindo na main (§4); (b) a coincidência observação persistida = entrada do trace = entrada da experiência = vetor da decisão, afirmada no relatório, depende de **sondas do auditor**, não de um teste permanente nomeado que a garanta em regressão — o arquivo mais próximo, `test_observation_mask.py` (3 testes) + `test_observation_mask_protocol.py` (1), é fino para o peso da alegação.

### 7.4 Módulo 04 — exploração, pressão e penalidades — Parcial

O módulo reproduziu três defeitos e **nenhum deles tem um teste de regressão dedicado com o nome do defeito** na main:

- pressão punindo exploração individual válida perto da origem;
- sobreposição D9/−50;
- limiar anti-inatividade permitindo microdeslocamento em caminho customizado.

O arquivo de regressão da fase 2 (`tests/test_phase2_exploration_penalties_semantic.py`) tem **apenas 4 testes**: `test_pressure_near_origin_has_a_temporal_floor`, `test_valid_individual_exploration_defers_global_pressure_penalty`, `test_minus_thirty_is_rejected_independently_of_penalty_label`, `test_semantic_chat_requires_receiver_acceptance`. Os dois primeiros tocam o tema, mas não reproduzem os cenários exatos do módulo (origem, sobreposição D9/−50, microdeslocamento). A regra dos 10 passos é bem testada em `test_contextual_planning.py` (10) e `test_individual_planning.py` (13) — ex.: `test_exploring_unknown_cells_is_never_penalized`, `test_penalty_minus_one_only_after_ten_proven_repetitions`, `test_known_path_revisit_with_evidence_is_not_a_loop` — mas esses testes provam a **regra implementada**, não que a regra esteja certa (o Módulo 4 questiona a própria política). **Sem validação suficiente para declarar os defeitos reproduzidos como resolvidos.**

### 7.5 Módulo 05 — descoberta global, memória e conhecimento — Parcial

É o módulo com a maior bateria citada (240 passed + 19 subtests; frentes de 31/30/81/224). A integração de linhagem/herança está coberta por `test_integration_consolidation.py` (13). Mas o achado **A18 continua presente no código da main**: `SemanticMemory.signature()` arredonda cada valor para 1 casa decimal (`src/neural_link_game/memory/semantic_memory.py:88-93`) e `query()` recupera o agregado só pelo hash, sem escopo de fase/revisão/experimento (`:112-146`); `record_outcome()` (`:188-222`) grava contexto sem identificador de fase/experimento. A sonda do módulo (reward +4 para `(0.11, 0.21, 0.31)` recuperado por `(0.14, 0.24, 0.34)`) não tem um teste de regressão permanente equivalente — `tests/test_semantic_knowledge.py` (10 testes) cobre interpretação de mensagens e hipóteses ferramenta/material, não o escopo do agregado semântico. Os outros dois riscos do módulo (mensagem recebida sem validação/aceite; releitura de mensagens antigas com cursor zero sem TTL) têm cobertura parcial: 1 teste de aceite em fase 2 + `test_collective_flags.py` / `test_chat_round_cache.py` (14). **Parcial.**

### 7.6 Módulo 06 — pontuação, ranking e seleção — Parcial

Baterias citadas: 104 / 41 / 128 passed. Os testes provam coincidência numérica `EpisodeRunner` vs `ScoreTracker` e seleção genérica com scores negativos/iguais. Os achados A21–A27 **não têm testes de regressão que os fechem** na main: A21 (penalidades no tracker não aparecem em `EpisodeResult.events`), A22 (`apply_progress_feedback` aceita deltas incompatíveis com a direção observada), A23 (proteção contra −30 depende da etiqueta exata), A24–A25 (empates dependem da ordem de entrada), A26 (A→B não usa `PopulationEvaluator`, tem chave própria score-first), A27 (recompensa tardia antes da avaliação muda o ranking). O `test_stable_ranking.py` prova que o modo `stable` existe e é opt-in — o que **confirma** o achado, não o resolve: o default continua `score`. **Parcial.**

### 7.7 Módulo 07 — população/evolução — Parcial

O relatório do módulo é explícito sobre a estreiteza da evidência: a bateria específica do módulo foi "**4 passed, 44 deselected em 0,54 s**" e "os testes não selecionados […] não foram usados como evidência". Há uma bateria maior citada (146 passed), mas a conclusão do módulo — "integração técnica da reprodução, mutação, genealogia e expansão de cérebros foi exercitada, mas foram reproduzidas falhas de validação de contrato e integridade na desserialização" — é **parcial por declaração própria**. Na main, a cobertura de população é desigual: `test_population_memory_orphans_and_merge.py` (42) e `test_cooperative_population_factory_interface.py` (19) são densos; `test_multi_generation_progression.py` tem **3 testes** e `test_cooperative_population_runner.py` tem **1** — pouco para "progressão multi-geração" como alegação. **Parcial.**

### 7.8 Módulo 08 — persistência — Parcial

Baterias citadas: 184 / 77 / 16 passed (com sobreposição declarada). A suíte de persistência é grande, mas **desbalanceada nos pontos que o módulo aponta como falhos**: `test_atomic_publish.py` tem 3 testes coletados, `test_run_recovery.py` 4, `test_persistence_evolution_gaps.py` 23. O módulo reproduziu "lacunas de validação e de seleção de checkpoints estruturalmente inválidos" — não há um teste permanente nomeado para "checkpoint estruturalmente inválido é rejeitado na seleção" na main; na branch de auditoria surgem `tests/test_snapshot_interface_contracts.py` (+4 testes) e `test_persistence_evolution_gaps.py` (+2), o que sugere que a cobertura desse ponto **só existe na branch, não na main**. **Parcial.**

### 7.9 Módulo 09 — executor A→B — Parcial

Bateria citada: 152 passed. Verificado por leitura: `test_example_run_a_to_b_main_loop.py` (47) cobre a ordem `observe → decide → step` e a vitória por transição física (`status == "success"`), não por distância. **Parcial** porque os achados herdados A26/A27 (seleção própria score-first; recompensa tardia aplicada depois da seleção de Alfa) são **reafirmados, não resolvidos**, pelo próprio relatório — e não há teste que prove que a recompensa tardia não afeta a geração corrente no executor real.

### 7.10 Módulo 10 — ranking e seleção — Parcial

Baterias citadas: 46 / 77 passed (com sobreposição). `test_stable_ranking.py` e `test_evaluation_ranking.py` provam os dois modos e a validação de população/geração/unicidade/cobertura. **Parcial** porque o ponto central é uma **decisão de política**, não um defeito testável: `ranking_mode="score"` continua o padrão histórico e o modo `stable` continua opt-in; empates completos preservam a ordem de entrada. Nenhum teste pode "resolver" isso — falta uma decisão explícita registrada, não um teste.

### 7.11 Módulo 11 — `max-steps` nos CLIs — Confirmado

**Único módulo com status "conforme, sem achado novo".** Bateria citada: 89 passed. Verificado por leitura: os dois entry points (`run_reference.py`, `run_single_goal.py`) convertem `--max-steps` por `_positive_max_steps`, rejeitam não-positivo no próprio `argparse` com `SystemExit(2)`, sem traceback e sem criar artefato. A cobertura de CLI é a mais densa da suíte (`test_cli_main.py` 67 + `test_cli_expected_errors.py` 64). **Confirmado.**

### 7.12 Módulo 12 — configurações, CLI e exemplos — Parcial

Bateria citada: 549 passed, 9 subtests (a maior bateria consolidada dos módulos). Cinco achados reproduzidos (A35–A39); situação na main `962c421b`, verificada nesta fatia:

| Achado | Situação na main |
|---|---|
| A35 (alta) — metadata textual `"false"` habilita orientação a B | **Corrigido e testado.** `phase_loader.py:50-52` exige booleano explícito; teste parametrizado em fase 1 cobre `"false"`/`"true"`/`0`/`1`/`None`/`[]`/`{}`. Fix `e920095b` presente na main. |
| A36 (média) — `ranking_mode=stable` perdido ao salvar a próxima geração | **Implementado no código, sem validação suficiente.** `coordinator.py:319` persiste `ranking_mode` nos settings e `:636-637` o restaura. Mas **nenhum teste** em `tests/` verifica a persistência de `ranking_mode` através de checkpoint/resume — só testes do avaliador (`test_stable_ranking.py`). |
| A37 (média) — colisão de `--output` sobrescreve banco/log | **Corrigido e testado.** `run_a_to_b_population.py:487-496` recusa com `parser.error` se resultado, log ou diretório de memória já existem; testes em `test_example_run_a_to_b_main_setup.py:140,152` afirmam as mensagens. |
| A38 (baixa/média) — booleano aceito como intervalo temporal | **Não foi possível verificar individualmente.** `run_storage_benchmark` (`lab/storage_benchmark.py:107-110`) rejeita booleanos em `individuals/rounds/repeat/observe_every/message_every`; não confirmei se o parâmetro temporal específico do A38 é o mesmo. |
| A39 (baixa) — erro de faixa em `storage_benchmark` termina com traceback | **Não foi possível verificar individualmente.** `tests/test_lab_storage_benchmark.py` cobre validação/relatório/limpeza com cargas mínimas; não confirmei se o caso exato do A39 tem regressão. |

## 8. Critérios globais de aceite do plano mestre (§7) — o que NÃO tem teste correspondente

O plano mestre lista 20 critérios globais. Mapeamento contra a suíte da main (honesto: "tem teste" significa teste que prova o critério, não teste que menciona o tema):

| # | Critério (resumido) | Situação na main |
|---|---|---|
| 1 | Nenhuma rota fornece B ou proxy | **Parcial** — §4: caminho autorizado existe na main; fechado só na branch de auditoria |
| 2 | Toda experiência tem identidade rastreável até percepção/memória/classificação | **Parcial** — `test_event_envelope.py` (14 testes) **só existe na branch de auditoria**; na main, a rastreabilidade é parcial (`test_episode_trajectory_recording.py`, `test_episode_replay.py`) |
| 3 | Tipos/campos desconhecidos não descartados silenciosamente | **Sem validação na main** — o teste de observabilidade de tipo desconhecido (`test_collective_chat.py::test_unknown_received_message_type_is_observable_without_auto_acceptance`) é novo na branch; o Módulo 0.16 documenta o descarte silencioso em `_ingest_collective_messages()` |
| 4 | Política uniforme privado/coletivo/restrito | **Parcial** — `test_collective_memory_boundaries.py` existe; a classificação explícita de acesso (`access_class`) foi ampliada na branch (+14 testes) |
| 5 | Recebimento/exame/aceitação/rejeição/adiamento/incorporação/recuperação/uso distinguíveis | **Sem validação suficiente** — 1 teste de aceite (`test_phase2_…::test_semantic_chat_requires_receiver_acceptance`); não há teste do ciclo completo com estados duráveis |
| 6 | Conhecimento herdado recuperável por conteúdo, múltiplas origens, transformações preservadas | **Parcial** — linhagem coberta (`test_integration_consolidation.py`); agregado semântico sem escopo (A18, §7.5) |
| 7 | Sensores e ações com semântica versionada e compatibilidade comprovada | **Parcial na main** — `test_interface_contracts.py` (4 testes: contrato versionado de sensor/ação, rejeição de prefixo igual com semântica diferente) **só existe na branch**; na main há `test_sensor_layout.py` (1) e `test_observation_mask_protocol.py` (1) |
| 8 | Indivíduo percebe/decide/executa interações gerais; regras automáticas identificadas | **Parcial** — `test_interactions_scenario_sensors_physics.py` (43); "interações universais" vivem em branch separada (`feat/universal-interaction-attempts-2026-12-07`), não na main |
| 9 | Espera e investigação não confundidas com inatividade improdutiva | **Parcial** — regra dos 10 passos testada (§7.4); os defeitos reproduzidos pelo Módulo 4 não têm regressão |
| 10 | Hipóteses testáveis, restringíveis e refutáveis sem apagar evidências | **Sem validação comportamental** — `test_semantic_knowledge.py` (10) cobre `hypothesize_tool_material()` como **consulta** (ex.: chave/madeira → `supported is False`), não o ciclo de vida de uma hipótese (formular → testar → refutar → preservar evidência contrária) |
| 11 | Generalização e transferência avaliadas em contextos realmente novos | **Sem validação suficiente** — `test_generalization_evaluation.py` tem **3 testes** (agregação por fase, sem membros, rejeição sem identidade de fase); `test_skill_transfer_matrix.py` tem **1 teste** (matriz registra compatibilidade positiva/negativa); `test_curriculum_generalization_detector.py` tem **4 testes** (detector de overfitting por gap). Todos são **estruturais** (agregadores/detectores), nenhum executa um agente treinado num contexto e avaliado num contexto novo |
| 12 | Objetivos intermediários escolhidos pelo indivíduo sem revelar B | **Parcial** — `test_individual_planning.py` (13) e `test_contextual_planning.py` (10) cobrem planos declarados; não provam escolha autônoma de objetivo intermediário |
| 13 | Tick/memória/comunicação/persistência recuperam-se de falhas parciais sem divergência silenciosa | **Parcial na main** — `test_run_recovery.py` (4), `test_world_knowledge_round.py` (rollback/commit); `test_event_failure_journal.py` (2) e `test_world_knowledge_failure_recovery.py` (7) **só existem na branch**; o journal de falhas na branch ainda é descrito como "em memória" no módulo 0.31 |
| 14 | Snapshots e migrações preservam significado, versão, configuração e identidade | **Parcial** — `test_snapshot_interface_contracts.py` (4 testes) **só existe na branch**; na main, `test_persistence_migrations_main.py` e `test_document_migrations.py` cobrem migração de documentos, não o contrato semântico de snapshot |
| 15 | Observabilidade explica a decisão final e a consequência percebida | **Parcial** — `test_lab_observability.py`, `test_individual_diagnostics.py` existem; não há teste ponta a ponta "dada esta decisão, o trace explica por quê" |
| 16 | UI só confirma operações concluídas pelo serviço | **Sem validação em aparelho** — `test_android_ui_contract.py` (34, em Python) testa contratos da fachada; Kotlin tem 20 arquivos de teste unitário; **0 testes instrumentados**; JUnit é bloqueante no workflow atual, mas a documentação diz o contrário (§3) |
| 17 | Métricas separam desempenho, retenção, generalização, transferência, causalidade, plasticidade e evolução | **Parcial** — `test_learning_analysis.py` / `test_learning_analysis_edges.py` (62) e `test_evolution_benchmark_validation_and_cli.py` (33) testam agregados e formato, não a separação causal das métricas |
| 18 | Resultados reproduzíveis, multi-seed, com controles e incerteza | **Sem validação suficiente** — benchmark multi-seed em escala mínima (§6.3); workflow de benchmark é manual e nunca rodou automaticamente; nenhum teste afirma intervalo de incerteza ou controle estatístico |
| 19 | Escala e expiração preservam integralmente dados e evidências | **Parcial** — `test_hard_memory_limit.py`, `test_lab_storage_benchmark.py` (cargas mínimas); nenhum teste de escala real ou expiração com preservação de evidência |
| 20 | Validação real em ARM64/Android confirma os contratos relevantes | **Não implementado** — 0 testes instrumentados, 0 evidências de aparelho; o próprio `docs/STATUS.md` e `docs/OPERATIONS.md` admitem a pendência |

Resumo: **0 dos 20 critérios está "Confirmado" por teste na main; 11 estão Parciais, 6 Sem validação (suficiente), 1 Não implementado, 2 dependem de testes que só existem na branch de auditoria.** A branch de auditoria (`004c4e9a`, 2.342 coletados, +98/−3 vs main) fecha parte dos critérios 1, 2, 3, 4, 7, 13 e 14 — e **não está mergeada na main**.

## 9. Lacunas de cobertura evidentes (além das já listadas)

1. **Fase 0 do plano mestre permanece aberta — e os testes confirmam por que.** O próprio plano (seção 10) registra, após o módulo 0.23, que "ainda não basta para afirmar que snapshots preservam namespace/proveniência vinculantes, que todos os produtores genéricos exigem contexto universal, que a autorização de orientação de B é vinculante, ou que registros heterogêneos compartilham identidade". Os módulos 0.24–0.31 avançaram, mas cada um termina com "A Fase 0 permanece aberta". Não há um teste de **portão integrado da Fase 0** na main — o portão é revalidado por relatório, não por suíte.
2. **Aprendizagem como fenômeno não é testada.** A suíte prova estruturas (cérebro calcula, memória persiste, ranking ordena), não que um agente **aprende** (melhora sustentada vs. controle aleatório, retenção, transferência). O `docs/STATUS.md:13` admite: "testes unitários não comprovam aprendizagem, generalização, transferência, especialização ou cooperação". O único teste que compara evolução vs. controle aleatório (`test_evolution_benchmark.py::test_multi_seed_benchmark_compares_evolution_with_random_control`) usa 2 seeds, 3 gerações — escala de smoke.
3. **Concorrência e falha parcial:** `test_world_knowledge_round.py` cobre threads escrevendo durante um round e rollback — bom. Mas não há testes de estresse/injeção de falha (o plano mestre §9 admite que "algumas hipóteses de perda em carga, concorrência ou falha dependem de testes de estresse e injeção de falhas").
4. **Android:** 20 arquivos Kotlin de teste unitário vs. 0 instrumentados; a fachada `CoreService` é testada em Python (`test_core_service.py`), não no runtime Chaquopy real.
5. **Cobertura medida só em 7 arquivos e sem portão** (§3): 161 arquivos de `src/` nunca entram no relatório de cobertura da CI. Não é possível afirmar "cobertura de X%" — e ninguém afirma; o problema é que também não é possível detectar regressão de cobertura.
6. **Testes que provam a regra, não a correção da regra:** o padrão mais repetido nesta auditoria. Ex.: os 23 testes de planejamento provam que a penalidade de 10 repetições funciona como implementada; o Módulo 4 mostra que a política em si pune exploração válida. Um teste que passa não distingue "regra correta" de "regra implementada conforme especificado errado".

## 10. Recomendações de prioridade (ordem proposta)

1. **Congelar a contagem e o portão:** atualizar `README.md`/`docs/STATUS.md` para 2.247 coletados na main `962c421b`, corrigir a descrição do JUnit (bloqueante desde `7f7570bf`), e registrar que não há execução verde completa sobre o HEAD atual. Sem isso, qualquer "N passed" futuro continuará incomparável.
2. **Mergear ou rejeitar explicitamente a branch de auditoria:** 98 testes novos (envelope de evento, contratos de interface/snapshot, journal de falhas, fechamento total de B) fecham 7 dos 20 critérios — ou entram na main, ou a main continua afirmando como resolvido o que só está provado fora dela. O fechamento total de B (remoção do caminho autorizado) é decisão de produto e precisa ser tomada antes do merge, não durante.
3. **Criar o teste de portão da Fase 0** (um arquivo, poucos testes, cada um nomeando um contrato fundamental): snapshot preserva namespace/proveniência; produtor genérico sem contexto é recusado; B não é entregável por nenhuma API; registro heterogêneo tem identidade. Hoje o portão é um relatório.
4. **Escrever as regressões que faltam para os defeitos já reproduzidos:** D9/−50, microdeslocamento anti-inatividade, pressão sobre exploração válida (Módulo 4); A18 (agregado semântico sem escopo); A21–A23 (penalidades fora dos eventos, deltas incompatíveis, −30 por etiqueta); A36 (round-trip de `ranking_mode` por checkpoint). São ~10 testes, todos pequenos, e são exatamente os casos em que "o módulo reproduziu, mas a suíte não trava".
5. **Um teste de transferência comportamental mínimo** (critério 11): treinar/avaliar o mesmo indivíduo em duas fases distintas e afirmar diferença de desempenho vs. controle — mesmo em escala mínima, ele transformaria "generalização" de agregado em comportamento observado. Hoje são 8 testes estruturais (3+1+4) e 0 comportamentais.
6. **Dar à CI um portão de cobertura e uma seleção por área:** `conftest.py` + marcadores (`regressao_b`, `integracao`, `lento`) + `fail-under` num conjunto definido de arquivos — sem isso, a ordem de testes do plano mestre (§8) não é executável e a suíte de 2.247 testes não tem subconjunto rápido confiável.
7. **Rodar o benchmark multi-seed automaticamente** (nem que seja em escala reduzida, numa schedule semanal): hoje ele é manual, e o critério 18 depende de uma execução que ninguém é obrigado a fazer.

## Apêndice — comandos executados (somente leitura / collect-only)

```bash
git clone --quiet https://github.com/Kyra2214/NeuralLinkGame.git /tmp/nlg-tests
git worktree add --quiet /tmp/nlg-audit2 origin/fix/key-door-chat-stall-audit-2026-12-07
git worktree add --quiet --detach /tmp/nlg-ad11534 ad11534d883245fc02cfbc304526091faccbb3a3
python3 -m venv /tmp/nlg-venv && /tmp/nlg-venv/bin/pip install -q pytest coverage
# main 962c421b:  PYTHONPATH=src /tmp/nlg-venv/bin/python -m pytest tests --collect-only -q  -> 2247 tests collected
# audit 004c4e9a: idem -> 2342 tests collected (+98 / -3 vs main)
# ad11534:      idem -> 663 tests collected
git show origin/fix/key-door-chat-stall-audit-2026-12-07:audit-notes/MASTER-PLAN-consolidated-architecture-audit-2026-12-07.md > /tmp/master-plan.md
```

**Arquivos de evidência:** listas de coleta em `/tmp/collect-main.txt`, `/tmp/collect-audit2.txt`, `/tmp/collect-ad11534.txt` (venv e clones em `/tmp`, efêmeros).

**O que NÃO foi feito:** a suíte completa não foi executada (restrição desta fatia: só `collect-only` + leitura); nenhum experimento foi rodado; nenhum banco de experimento foi tocado; nenhum arquivo do repositório foi modificado (`git status` limpo ao final; apenas `__pycache__` gerado pela coleta no clone foi removido).
