# 02 — Histórico e diff entre branches

**Auditoria:** NeuralLinkGame — fatia "Histórico e diff entre branches"
**Repositório:** https://github.com/Kyra2214/NeuralLinkGame
**Data da análise:** 2026-12-08
**Natureza:** somente leitura. Nenhum arquivo do repositório foi alterado; nenhum commit, push ou PR foi criado.

## 0. Método e comandos

Clone próprio somente-leitura (fetch atualizado em 2026-12-08):

```bash
git clone --quiet https://github.com/Kyra2214/NeuralLinkGame.git /tmp/nlg-diff
cd /tmp/nlg-diff && git fetch --quiet --all --prune
```

Comandos usados (todos somente leitura):

```bash
git branch -a
git log --oneline --graph --all            # 3.016 linhas, salvo em /tmp/nlg-analysis/log-graph-all.txt
git rev-list --all --count
git log origin/main --format='%ad' --date=short   # distribuição por data
git log origin/main --numstat --format='COMMIT %h %ad %s'  # tamanho de cada commit da main
git log origin/main..origin/<branch> --format='%h %ad %an %s' --date=short --reverse
git diff --stat/--shortstat/--numstat origin/main...origin/<branch>
git merge-base origin/main origin/<branch>
git merge-base --is-ancestor origin/<branch> origin/main
git diff <revA> <revB> --shortstat   # comparação de árvores (squash / replay)
git show --stat <sha>
```

**HEAD de referência (`origin/main`):** `962c421b2da03fb994c10b5ba52314ceb73327d3` —
2026-12-07 08:41:34 -0300, Alexandre <xandelsw@gmail.com> —
"Corrige nascimentos escalonados que nunca viravam membros ativos (#23)".
O HEAD local coincide com o HEAD informado na tarefa.

## 1. Branches existentes

29 referências remotas (`git branch -r | wc -l` = 29, incluindo `origin/HEAD`).
Relevantes para esta fatia:

| Branch | Tip (curto) | Data | Autor | Assunto do tip |
|---|---|---|---|---|
| `origin/main` | `962c421b` | 2026-12-07 | Alexandre | Corrige nascimentos escalonados que nunca viravam membros ativos (#23) |
| `origin/fix/key-door-chat-stall-audit-2026-12-07` | `004c4e9a` | 2026-12-08 11:54:56 +0000 | Kyra2214 | Restore complete audit master plan |
| `origin/fix/key-door-chat-stall-audit-2026-12-07-v2` | `57903402` | 2026-12-07 13:02:56 -0300 | Alexandre | test(android): cover key-door editor readiness |
| `origin/fix/audit-findings-2026-12-06` | `e920095b` | 2026-12-06 | Kyra2214 | fix: close phase 1 goal location leakage paths |
| `origin/fix/audit-independent-2026-12-06` | `8b27be2d` | 2026-12-06 | Kyra2214 | docs(audit): close independent audit corrections |
| `origin/fix/phase-2-exploration-penalties-2026-12-06` | `e434765e` | 2026-12-06 | Kyra2214 | docs: record phase 2 validation |
| `origin/fix/experiment-lifecycle-and-population-spawn-2026-12-07` | `11bb48f0` | 2026-12-07 | Alexandre | test(lifecycle): cover pending births at generation limit |

Outras branches remotas (não analisadas em detalhe): 16 branches `audit/*`
(`continuation-six-fronts`, `coverage-seven-2026-12-06`, `neural-link-game-6dca6f5`,
`orchestrator-transition-coverage-2026-12-06`, `penalty-domain-rule-2026-12-06`,
`phase-3` a `phase-13`, `second-independent-2026-12-06`), `docs/default-population-birth-rules-2026-12-07`,
`feat/universal-interaction-attempts-2026-12-07`, `fix/nascimentos-escalonados`,
`fix/ui-editor-layout-2026-12-06`.

## 2. Volume e forma do histórico

- **Commits totais (todas as refs):** 2.979 (`git rev-list --all --count`).
- **Commits em `origin/main`:** 2.737.
- **Autores na main:** Alexandre 2.661 commits; Kyra2214 76 commits.
- **Commits por data na main:**

| Data | Commits |
|---|---|
| 2026-11-28 | 1.126 |
| 2026-11-29 | 297 |
| 2026-11-30 | 15 |
| 2026-12-02 | 466 |
| 2026-12-03 | 234 |
| 2026-12-04 | 415 |
| 2026-12-05 | 40 |
| 2026-12-06 | 133 |
| 2026-12-07 | 11 |

- **Granularidade (main, 2.737 commits):** 2.508 commits tocam **1 único arquivo** (91,6%);
  52 commits tocam 0 arquivos (merges e commits vazios); apenas 13 tocam ≥ 10 arquivos;
  52 tocam ≥ 5 arquivos. O histórico é, na prática, um log de "um arquivo por commit".
- **Merge commits na main:** 12. PRs identificáveis nas mensagens da main:
  #5, #7, #8, #9, #13, #16, #17, #20, #21, #22, #23. Merges nominais:
  `e8d1341c` (PR #20), `dccc1ba6` (fix/ui-editor-layout), `d116b731` (fix/phase-2),
  `dc8a538e` (fix/audit-findings), `405a6568` (PR #17), `1ccaff24` (PR #16),
  `acc92c9c` (PR #13), `f9190d7d` (PR #5), além de `048d870e` ("merge: integrar CP046 na main").
- **Primeiro commit da main:** `8de1116f` 2026-11-28, Alexandre,
  "docs: establish NeuralLinkGame project foundation". Ou seja: 2.737 commits em 10 dias,
  com 1.126 só no primeiro dia — cadência incompatível com revisão humana commit a commit;
  o histórico tem cara de geração automatizada/assistida por agente, um arquivo por vez.

## 3. Branch `fix/key-door-chat-stall-audit-2026-12-07` (a branch do plano mestre)

### 3.1 Posição em relação à main

| Verificação | Resultado |
|---|---|
| Tip | `004c4e9ad8809b310c0f0f83f2809af37a9927cb` (2026-12-08 11:54:56 +0000, Kyra2214) |
| Merge-base com `origin/main` | `962c421b` — **o próprio tip da main** |
| Commits à frente da main (`main..branch`) | **80** |
| Commits atrás da main (`branch..main`) | **0** |
| `main` é ancestral da branch? | **Sim** |
| Branch é ancestral da main? | **Não** |
| Conteúdo incorporado à main | **Nenhum** (ver §6) |
| Referência a PR nas 80 mensagens | **Nenhuma** (`#N` não aparece) |

A branch é uma linha direta e limpa a partir do tip atual da main: nada dela está na main,
e a main não avançou desde que ela foi criada. Não há merge commit nem PR visível no clone
local — a existência de um PR aberto para ela **não pôde ser verificada por git** e precisa
de checagem no GitHub.

### 3.2 Composição dos 80 commits

- **47 commits de documentação** — todos de Alexandre, todos em 2026-12-07,
  `31b3d940` → `37bfa748`, cada um com 1 arquivo (`audit-notes/*.md`), 61–368 linhas
  adicionadas, 0 linhas de código, 0 testes.
- **33 commits de código/auditoria** — todos de Kyra2214, 2026-12-07 e 2026-12-08,
  `e2283cc7` → `004c4e9a`. Padrão quase invariável: 4 arquivos = 1 `src/` + 1 `tests/` +
  2 `audit-notes/` (a nota do módulo + reescrita do `MASTER-PLAN`).
- Distribuição por data dos 80: 53 em 2026-12-07; 27 em 2026-12-08.
- **Nenhum commit toca `android/` nem `docs/` nem arquivos da raiz.** Todo o diff está em
  `audit-notes/` + `src/` + `tests/`.

### 3.3 Diff contra a main (`git diff origin/main...origin/fix/key-door-chat-stall-audit-2026-12-07`)

**133 arquivos alterados, +11.354 / −162 linhas.**

| Prefixo | Arquivos | Inserções | Remoções |
|---|---|---|---|
| `audit-notes/` | 78 | 8.325 | 0 |
| `src/neural_link_game/` | 30 | 1.484 | 145 |
| `tests/` | 25 | 1.545 | 17 |
| `android/`, `docs/`, raiz | 0 | 0 | 0 |
| **Total** | **133** | **11.354** | **162** |

73,3% das inserções são documentação de auditoria. O `MASTER-PLAN` sozinho responde por
631 linhas adicionadas — e **não existe na main** (`git ls-tree origin/main` não o lista).

Maiores arquivos do diff (inserções/remoções):

| Arquivo | + / − |
|---|---|
| `audit-notes/MASTER-PLAN-consolidated-architecture-audit-2026-12-07.md` | 631 / 0 |
| `src/neural_link_game/memory/world_knowledge.py` | 300 / 22 |
| `audit-notes/audit-update-observability-individual-diagnostics-decision-trace-2026-12-07.md` | 254 / 0 |
| `tests/test_event_envelope.py` | 243 / 0 |
| `tests/test_world_knowledge_failure_recovery.py` | 236 / 0 |
| `audit-notes/audit-update-scientific-validity-learning-chance-memorization-transfer-2026-12-07.md` | 222 / 0 |
| `audit-notes/universal-learning-interaction-regression-contract-2026-12-07.md` | 217 / 0 |
| `audit-notes/audit-update-determinism-reproducibility-execution-equivalence-2026-12-07.md` | 214 / 0 |
| `audit-notes/audit-update-cognitive-data-integrity-authenticity-isolation-privacy-2026-12-07.md` | 210 / 0 |
| `audit-notes/audit-update-scalability-resource-limits-data-growth-2026-12-07.md` | 201 / 0 |
| `tests/test_episode_memory_repository.py` | 192 / 3 |
| `audit-notes/audit-update-social-cooperation-coordination-communication-2026-12-07.md` | 190 / 0 |
| `src/neural_link_game/engine/events.py` | 174 / 5 |

### 3.4 Arquivos de código alterados (30 em `src/`, 25 em `tests/`)

**`src/`** — `cooperation/codec.py`, `cooperation/team.py`, `curriculum/skills.py`,
`domain/body_profile.py`, `domain/individual.py`, `domain/individual_snapshot.py`,
`domain/interface_contract.py`, `domain/sensors.py`, `engine/carry.py`, `engine/episode.py`,
`engine/events.py`, `engine/objectives.py`, `engine/phase_loader.py`, `engine/physics.py`,
`engine/recording.py`, `engine/scenario.py`, `engine/world.py`, `evolution/breeding.py`,
`evolution/coordinator.py`, `evolution/population.py`, `examples/run_a_to_b_population.py`,
`memory/collective_memory.py`, `memory/experience_deposit.py`, `memory/experiment_namespace.py`,
`memory/population_memory.py`, `memory/world_knowledge.py`,
`persistence/experience_repository.py`, `persistence/generation_checkpoint_repository.py`,
`persistence/individual_repository.py`, `service/core_service.py`.

**`tests/`** — `test_collective_chat.py`, `test_collective_memory_boundaries.py`,
`test_collective_memory_import_validation.py`, `test_cooperative_payload_contract.py`,
`test_core_service.py`, `test_episode_collective_queries.py`, `test_episode_memory_repository.py`,
`test_event_dispatch_failures.py`, `test_event_envelope.py`, `test_event_failure_journal.py`,
`test_example_run_a_to_b_main_loop.py`, `test_example_run_a_to_b_main_setup.py`,
`test_example_run_reference_main.py`, `test_example_run_single_goal_main.py`,
`test_individual_map.py`, `test_interactions_scenario_sensors_physics.py`,
`test_interface_contracts.py`, `test_objective_conditions.py`, `test_persistence_evolution_gaps.py`,
`test_phase1_goal_leakage_regressions.py`, `test_population_memory_2_plus_x.py`,
`test_snapshot_interface_contracts.py`, `test_world_boundary_sensor.py`,
`test_world_knowledge_failure_recovery.py`, `test_world_knowledge_round.py`.

**`audit-notes/` (78 arquivos)** — 1 `MASTER-PLAN`, 1 contrato de regressão
(`universal-learning-interaction-regression-contract-2026-12-07.md`), 1 consolidação
(`audit-final-cross-document-contract-consistency-2026-12-07.md`), 44 arquivos
`audit-update-*-2026-12-07.md` e 31 arquivos `module-00-01` a `module-00-31`
(`module-00-01-secret-b.md` … `module-00-31-event-failure-journal.md`). Lista completa no
Apêndice A.

### 3.5 Os 33 commits de código (ordem cronológica)

Formato: `sha | arquivos | +/− | src | tests | assunto`.

| SHA | arq | +/− | src | test | Assunto |
|---|---|---|---|---|---|
| `e2283cc7` | 4 | 105/4 | 1 | 1 | fix(memory): harden collective goal secrecy aliases |
| `fe36589e` | 4 | 148/5 | 1 | 1 | feat(events): add universal classified event envelope |
| `3030aed3` | 5 | 68/4 | 2 | 1 | feat(events): propagate episode identity at runtime |
| `a9d83023` | 4 | 94/11 | 1 | 1 | Persist complete event envelope in episode records |
| `06f395f1` | 4 | 88/5 | 1 | 1 | Enforce experiment namespaces for population memory |
| `77ea06b5` | 5 | 162/13 | 2 | 1 | Enforce access classes at collective memory boundary |
| `2e9467c1` | 15 | 273/15 | 5 | 8 | Enforce namespaces for collective experiment memory |
| `52978511` | 10 | 339/16 | 3 | 5 | fix(events): propagate decision and action provenance |
| `732fd2ae` | 8 | 324/5 | 5 | 1 | feat(contracts): version sensor and action interfaces |
| `c7862b5d` | 4 | 142/2 | 1 | 1 | fix(events): make handler delivery recoverable |
| `ebe3b979` | 4 | 109/5 | 1 | 1 | fix: preserve world knowledge batches on close failure |
| `165ba7bf` | 4 | 26/5 | 1 | 1 | fix: retain chat batch when round flush fails |
| `2e7ceaf6` | 4 | 152/3 | 1 | 1 | fix: report partial multi-file commits |
| `5d0b0dc7` | 4 | 183/4 | 1 | 1 | feat: journal multi-file world knowledge operations |
| `29738497` | 4 | 108/3 | 1 | 1 | fix: recover separate experience deposit archiving |
| `fa01c9b6` | 6 | 143/4 | 3 | 1 | feat: correlate archive operations with deposit cursor |
| `42277dc6` | 4 | 111/1 | 1 | 1 | audit: preserve unknown collective message types |
| `056ffec3` | 2 | 59/0 | 0 | 0 | audit: keep phase zero gate open |
| `7b911f61` | 7 | 218/4 | 4 | 1 | audit: bind snapshot and checkpoint provenance |
| `83f61c32` | 4 | 108/2 | 1 | 1 | audit: require explicit event context in strict mode |
| `cd899c68` | 8 | 80/1 | 5 | 1 | audit: propagate experiment context to episodes |
| `5d404cad` | 4 | 127/12 | 1 | 1 | audit: bind episodic records to experiment identity |
| `03acdd63` | 6 | 185/11 | 2 | 2 | fix: connect managed episodic memory repository |
| `638c4236` | 2 | 42/0 | 0 | 0 | docs: keep phase 0 gate open after integrated audit |
| `0f26d943` | 7 | 104/57 | 3 | 2 | fix: enforce binding secret goal sensor policy |
| `852390fc` | 11 | 172/8 | 6 | 3 | Require explicit access classes for managed world events |
| `c85e087d` | 6 | 188/4 | 2 | 2 | Bind managed world knowledge to experiment namespace |
| `75854aec` | 4 | 85/0 | 1 | 1 | Validate experiment identity on episodic export |
| `4af25325` | 4 | 226/0 | 1 | 1 | Validate episodic record JSON envelopes |
| `4a556ea2` | 4 | 162/0 | 1 | 1 | Audit snapshot interface contract compatibility |
| `10c121dd` | 5 | 140/3 | 2 | 1 | Audit cooperative payload semantic contract |
| `74f9aeed` | 4 | 134/614 | 1 | 1 | Audit durable EventBus failure journal |
| `004c4e9a` | 1 | 620/0 | 0 | 0 | Restore complete audit master plan |

31 dos 33 commits de código acompanham ao menos 1 arquivo de teste. Exceções: `056ffec3`
e `638c4236` (só documentação — 2 arquivos cada, nota do módulo + `MASTER-PLAN`).

## 4. Branch `fix/key-door-chat-stall-audit-2026-12-07-v2`

### 4.1 Posição

| Verificação | Resultado |
|---|---|
| Tip | `57903402a0d42108edf6a9c14aba4b48ff56d260` (2026-12-07 13:02:56 -0300, Alexandre) |
| Merge-base com `origin/main` | `962c421b` — o próprio tip da main |
| Commits à frente da main | **5** (todos de Alexandre, todos em 2026-12-07) |
| Commits atrás da main | **0** |
| Branch é ancestral da main? | **Não** |
| Conteúdo incorporado à main | **Nenhum** |
| Referência a PR nas 5 mensagens | **Nenhuma** |

### 4.2 Diff contra a main — 5 arquivos, +144 / −47

| Arquivo | + / − |
|---|---|
| `android/app/src/main/kotlin/com/neurallinkgame/app/editor/EditorDraft.kt` | 16 / 0 |
| `android/app/src/test/kotlin/com/neurallinkgame/app/editor/EditorDraftEditingTest.kt` | 35 / 0 |
| `src/neural_link_game/domain/phase_validation.py` | 45 / 46 |
| `tests/test_grid_phase.py` | 27 / 0 |
| `tests/test_phase_validation_edges.py` | 21 / 1 |

### 4.3 Os 5 commits (ordem cronológica)

| SHA | arq | +/− | src | test | Assunto |
|---|---|---|---|---|---|
| `56fe602a` | 1 | 45/46 | 1 | 0 | fix(validation): require unique key-door pairs |
| `df12f6c0` | 1 | 21/1 | 0 | 1 | test(validation): cover orphaned and duplicate key-door pairs |
| `a5b51665` | 1 | 16/0 | 0 | 0 | fix(android): validate unique key-door pairs before save |
| `3958f658` | 1 | 27/0 | 0 | 1 | test(editor): reject orphaned and ambiguous key-door pairs |
| `57903402` | 1 | 35/0 | 0 | 0 | test(android): cover key-door editor readiness |

Conteúdo: validação de pares chave-porta únicos no editor (rejeitar pares órfãos,
duplicados e ambíguos), em Python (`phase_validation.py`, quase reescrito: 45 inserções /
46 remoções) e Kotlin (`EditorDraft.kt` + teste de editor). É o **único** trabalho
key-door de fato presente nas branches — e está fora da main e fora da branch sem `-v2`.

## 5. As duas branches de auditoria divergiram entre si

| Verificação | Resultado |
|---|---|
| Merge-base entre `key-door` e `key-door-v2` | `962c421b` (tip da main) |
| `git rev-list --count v2..key-door` | 80 |
| `git rev-list --count key-door..v2` | 5 |
| `git diff --shortstat v2...key-door` | 133 arquivos, +11.354 / −162 — **idêntico ao diff key-door vs main** |

As branches **não compartilham nenhum commit além da main**. Todo o trabalho da v2
(validação key-door) está ausente da branch sem `-v2`, e todo o trabalho da branch sem
`-v2` (plano mestre + 31 módulos da Fase 0) está ausente da v2. O `phase_validation.py`
da v2 não aparece em nenhum dos 133 arquivos do diff da branch principal (grep: 0).
Inversão de nomes: a branch chamada `key-door-chat-stall-audit` **não contém a correção
key-door**; a correção key-door está na `-v2`. Quem fundir só uma das duas perde a outra
metade — e nenhuma das duas está fundida.

## 6. A main incorporou parte dessas mudanças?

**Não — nada das branches `key-door` e `key-door-v2` está na main.**

- Merge-base das duas com a main é o próprio tip da main (`962c421b`); `main..branch`
  traz os 80 / 5 commits completos e `branch..main` é 0.
- O `MASTER-PLAN-consolidated-architecture-audit-2026-12-07.md` **não existe na main**.
- Nenhum dos 30 arquivos `src/` da branch tem, na main, as alterações do diff
  (o diff three-dot é a prova direta: são +1.484/−145 linhas pendentes).
- Nenhuma mensagem das 85 commits à frente menciona PR; não há merge commit.
- Ressalva: a existência de PRs abertos no GitHub não pode ser verificada pelo clone
  local — só por consulta à interface/API do GitHub.

## 7. As outras branches de correção: o que trouxeram para a main

### 7.1 `fix/audit-findings-2026-12-06` — totalmente incorporada

- Tip `e920095b` (2026-12-06, Kyra2214); merge-base com a main = o próprio tip
  (é ancestral da main); 0 à frente, 15 atrás.
- **Incorporada pelo merge `dc8a538e`** (2026-12-07, Kyra2214):
  "Merge remote-tracking branch 'origin/fix/audit-findings-2026-12-06'".
  Merge direto de branch remota, **sem PR**.
- Tip commit (`e920095b`, 5 arquivos, +226/−16): `fix: close phase 1 goal location
  leakage paths` — `CORRECOES_FASE_01_VAZAMENTO_B_2026-12-06.md` (+74),
  `src/neural_link_game/domain/individual_snapshot.py` (+27/−6), `domain/sensors.py` (+11/−8),
  `engine/phase_loader.py` (+11/−2) e `tests/test_phase1_goal_leakage_regressions.py` (+103).
- O histórico da branch carrega a série de correções da segunda auditoria independente,
  entre elas: `74a3168d` fix(sensors): prevent unauthorized goal leakage,
  `9f0defb5` fix(memory): enforce unique global discoveries,
  `b19efc36` fix(audit): reset exploration on late discovery validation,
  `8acf62fe` fix(audit): isolate population memory transactions,
  `7ba07c4e` fix(storage): preserve experiment manifest under concurrency,
  `4611b13d` fix(evolution): preserve descendant identity namespaces,
  `42c2d77d` fix(engine): preserve neural decision observation,
  `e1cdf008` fix(curriculum): mark missing generalization samples inconclusive,
  `a0e788f2` fix(cli): reject non-positive max steps cleanly.

### 7.2 `fix/audit-independent-2026-12-06` — totalmente incorporada

- Tip `8b27be2d` (2026-12-06, Kyra2214); ancestral da main; 0 à frente, 32 atrás.
- Tip commit é só documentação (2 arquivos, +15/−1): `CHANGELOG.md` +
  `CORRECOES_AUDITORIA_INDEPENDENTE_2026-12-06.md`.
- **Não há merge commit com o nome desta branch.** Ela chegou à main pela sequência de
  merges de dezembro/06–07: o caminho de ancestralidade `8b27be2d..origin/main` passa por
  `e434765e` (tip da phase-2) e pelos merges `dc8a538e` e `d116b731` — ou seja, seus
  commits foram carregados junto com as branches `audit-findings` / `phase-2`, que
  compartilham o mesmo histórico. A branch em si é redundante como referência.
- Conteúdo de código associado (mesma série da §7.1, mais):
  `9e88d9c4` fix(penalties): enforce official penalty contracts,
  `b82e99b2` fix: enforce exploration rules in runtime,
  `9a779115` fix(persistence): publish generation checkpoints without overwrite,
  `c4be87c9` fix(recovery): make generation records safely idempotent,
  `5e95fc8b` fix(population): lock experiment memory directories across processes,
  `308417bb` fix(population): validate experiment IDs before path construction,
  `1832fb3d`/`711485f4`/`22a64f3e` fix(memory): herança de evidências publicadas.

### 7.3 `fix/phase-2-exploration-penalties-2026-12-06` — totalmente incorporada

- Tip `e434765e` (2026-12-06, Kyra2214); ancestral da main; 0 à frente, 13 atrás.
- **Incorporada pelo merge `d116b731`** (2026-12-07, Kyra2214):
  "Merge remote-tracking branch 'origin/fix/phase-2-exploration-penalties-2026-12-06'".
  Merge direto, **sem PR**.
- O tip em si é uma alteração de 1 linha em documentação
  (`CORRECOES_FASE_02_EXPLORACAO_PENALIDADES_SEMANTICA_2026-12-06.md`, 1+/1−).
- O commit de código da branch é `b8936f1d` (11 arquivos, +245/−37):
  "fix: address phase 2 exploration and semantic findings" —
  `domain/scoring.py`, `engine/episode.py` (+72/−18), `evolution/exploration.py`,
  `examples/run_a_to_b_population.py`, 6 arquivos de teste alterados e o novo
  `tests/test_phase2_exploration_penalties_semantic.py` (+57). A branch também carrega
  `e920095b` (o fix de vazamento de B da §7.1) em seu histórico.

### 7.4 `fix/experiment-lifecycle-and-population-spawn-2026-12-07` — conteúdo incorporado, branch não fundida

- Tip `11bb48f0` (2026-12-07, Alexandre); merge-base com a main `96a641b3`;
  **5 à frente, 2 atrás** — divergiu da main e nunca foi fundida (não é ancestral).
- Os 5 commits à frente:

| SHA | Autor | Assunto |
|---|---|---|
| `6be5d8a1` | Kyra2214 | feat: implement temporal experiment lifecycle |
| `00585731` | Kyra2214 | fix: complete temporal experiment lifecycle audit |
| `d691cef8` | Kyra2214 | fix: preserve pending temporal cohort births |
| `d5d39969` | Alexandre | fix(lifecycle): drain pending births before generation finish |
| `11bb48f0` | Alexandre | test(lifecycle): cover pending births at generation limit |

- Diff three-dot contra a main: **14 arquivos, +1.160 / −18** (novo
  `evolution/experiment_lifecycle.py`, `persistence/lifecycle_state_repository.py`,
  `docs/EXPERIMENT_LIFECYCLE_ARCHITECTURE.md`, `tests/test_experiment_lifecycle.py`,
  mudanças em `breeding.py`, `population_runner.py`, `core_service.py`, `live_run.py`,
  `lab/repository.py` e 4 arquivos Kotlin/Android).
- **Mas o conteúdo está integralmente na main, via squash em PRs:**
  - `git diff 4b8c4296 11bb48f0 --shortstat` → **vazio (0 arquivos)**. O commit
    `4b8c4296` ("feat: implement temporal experiment lifecycle (#22)", 2026-12-07,
    Alexandre, 14 arquivos, +1.160/−18) tem **árvore idêntica** ao tip da branch:
    os 5 commits foram esmagados (squash) num único commit com a mesma estatística
    do diff total da branch.
  - `git diff 11bb48f0 962c421b --shortstat` → 2 arquivos, +39/−4
    (`evolution/experiment_lifecycle.py`, `tests/test_experiment_lifecycle.py`) —
    exatamente o conteúdo do commit `962c421b` ("(#23)", tip da main), que corresponde
    aos fixes de nascimentos pendentes (`d691cef8`/`d5d39969` + teste `11bb48f0`).
  - Ou seja: trabalho incorporado, mas **a branch em si ficou órfã** e a autoria dos
    3 commits de Kyra2214 foi absorvida num commit único assinado por Alexandre (#22).
    Quem olhar só `git log --merges` ou `branch --merged` concluirá, erroneamente,
    que a branch não foi incorporada.

### 7.5 Resumo das quatro branches

| Branch | Status | Como entrou na main |
|---|---|---|
| `fix/audit-findings-2026-12-06` | Ancestral da main | Merge direto `dc8a538e`, sem PR |
| `fix/audit-independent-2026-12-06` | Ancestral da main | Indireto, via merges `dc8a538e`/`d116b731` |
| `fix/phase-2-exploration-penalties-2026-12-06` | Ancestral da main | Merge direto `d116b731`, sem PR |
| `fix/experiment-lifecycle-and-population-spawn-2026-12-07` | **Não** ancestral | Conteúdo via squash PR #22 + PR #23; branch órfã |

Padrão: **nenhuma das branches de correção de dezembro/06 foi incorporada por PR com
revisão identificável** — foram merges diretos de branch remota ou squash sem menção
ao branch de origem. O mesmo padrão se repetiria com as branches de auditoria se forem
fundidas sem PR.

## 8. O incidente do `MASTER-PLAN` na branch key-door

O arquivo é reescrito por **34 dos 80 commits** da branch (cada commit de código anexa
sua seção e reescreve o arquivo inteiro). Evolução do tamanho em linhas:

| Revisão | Linhas | Evento |
|---|---|---|
| `37bfa748` (consolidação) | 368 | criação do plano |
| `e2283cc7` → `732fd2ae` | 374 → 400 | +6 a +12 linhas por commit de código |
| `c7862b5d` → `10c121dd` | 408 → 620 | crescimento constante, ~12 linhas/commit |
| `74f9aeed` ("Audit durable EventBus failure journal") | **11** | **truncamento: −614 linhas** |
| `004c4e9a` ("Restore complete audit master plan") | 631 | restauração |

Detalhes verificados:

- `git show 74f9aeed -- audit-notes/MASTER-PLAN-...md`: o diff substitui as 620 linhas
  do plano pela seção de 11 linhas do módulo 0.31 ("Implementação incremental — journal
  recuperável de falhas do EventBus"). O commit em si é válido em código
  (`engine/events.py` +46, `tests/test_event_failure_journal.py` +50, nota do módulo
  +33) — a destruição do plano é um efeito colateral do padrão "cada commit reescreve
  o MASTER-PLAN".
- `git diff 74f9aeed^ 004c4e9a -- <MASTER-PLAN>` = **+11 linhas apenas**: a restauração
  é o conteúdo pré-truncamento **mais** a seção do módulo 0.31. O conteúdo final está
  íntegro no tip — mas **qualquer checkout intermediário em `74f9aeed` perde o plano
  mestre**, e a mensagem "Restore complete audit master plan" evidencia que o autor
  percebeu a perda e a corrigiu no commit seguinte, sem explicar a causa no histórico.
- Risco: o mesmo padrão (reescrita integral do plano a cada commit) torna recorrente
  esse tipo de perda silenciosa; um truncamento não percebido seria fundido junto
  com o código.

## 9. Commits com mensagens vagas, sem teste associado ou com muitos arquivos

### 9.1 Bloco de documentação da branch key-door (47 commits)

Todos de Alexandre, 2026-12-07, 1 arquivo cada, 61–368 linhas, **0 testes e 0 código**
(esperado para docs, mas o volume é o problema de revisão: 47 arquivos novos num dia,
com assuntos formulaicos e quase indistinguíveis — "document/map/assess/inspect …
gaps"). Maior: `37bfa748` (+368, consolidação do plano). Menores: `fb7e1497` (+61),
`347ae8f4` (+95), `099a7be7` (+97). Lista completa no Apêndice B.

### 9.2 Commits de código sem arquivo de teste (branch key-door)

Apenas 2 dos 33: `056ffec3` ("audit: keep phase zero gate open", 2 arquivos, +59/0) e
`638c4236` ("docs: keep phase 0 gate open after integrated audit", 2 arquivos, +42/0).
Ambos são só documentação (nota do módulo + `MASTER-PLAN`) — a ausência de teste é
coerente, mas o prefixo `audit:` no primeiro sugere mudança de comportamento onde não há.

### 9.3 Prefixos enganosos / mensagens sem escopo (branch key-door, código)

- Prefixo `audit:` usado em commits que **alteram código e testes**:
  `42277dc6`, `7b911f61`, `83f61c32`, `cd899c68`, `5d404cad`, `4a556ea2`, `10c121dd`,
  `74f9aeed` (este último, ainda por cima, destrói o `MASTER-PLAN`).
- Sem prefixo de escopo (assunto genérico, impossível saber o subsistema sem abrir o diff):
  `a9d83023` "Persist complete event envelope in episode records",
  `06f395f1` "Enforce experiment namespaces for population memory",
  `2e9467c1` "Enforce namespaces for collective experiment memory",
  `852390fc` "Require explicit access classes for managed world events",
  `c85e087d` "Bind managed world knowledge to experiment namespace",
  `75854aec` "Validate experiment identity on episodic export",
  `4af25325` "Validate episodic record JSON envelopes".

### 9.4 Commits grandes de uma só vez

Na branch key-door: `2e9467c1` (15 arquivos, +273/−15, 5 `src/` + 8 `tests/`),
`852390fc` (11 arquivos, 6 `src/` + 3 `tests/`), `52978511` (10 arquivos, +339/−16),
`732fd2ae` (8 arquivos, 5 `src/` mas só 1 `tests/` — +324/−5).

Na main (por nº de arquivos, de `git log --numstat`):

| SHA | Data | Arquivos | + / − | Assunto |
|---|---|---|---|---|
| `2b6cfda8` | 2026-11-30 | 125 | 5.727 / 5.893 | feat: integrate CP035 validated snapshot |
| `3fe54c77` | 2026-12-05 | 113 | 9.469 / 9.001 | docs: consolidar documentação do projeto |
| `48051631` | 2026-12-06 | 98 | 20.188 / 96 | feat: update neural link checkpoint and CLI expected errors |
| `300f2c28` | 2026-11-29 | 81 | 3.965 / 413 | Integrate Android hybrid core and restore research integrity |
| `881a0b7b` | 2026-11-30 | 49 | 3.491 / 1.018 | feat: aplicar CP046 ciclo de vida das mensagens |
| `2a2e148b` | 2026-12-04 | 20 | 656 / 41 | fix: repair collective memory CI failures |
| `b82e99b2` | 2026-12-06 | 20 | 111 / 130 | fix: enforce exploration rules in runtime |
| `4b8c4296` | 2026-12-07 | 14 | 1.160 / 18 | feat: implement temporal experiment lifecycle (#22) |

`48051631` é o caso mais grave: **+20.188 linhas num único commit** com assunto vago
("update neural link checkpoint and CLI expected errors") — irrevísivel na prática.
`2b6cfda8` e `3fe54c77` reescrevem ~6 mil e ~9 mil linhas, respectivamente.

### 9.5 Correção e teste separados (v2)

- `56fe602a` (código, 45/46 em `phase_validation.py`) **sem teste no mesmo commit**;
  o teste vem no commit seguinte (`df12f6c0`). Idem `a5b51665` (fix Android, sem teste;
  testes em `3958f658`/`57903402`). O pareamento existe, mas o estado intermediário
  de cada commit isolado não é verificável sozinho.
- Na main, o mesmo padrão em escala: mensagens sem escopo e multi-mudança, ex.:
  `bb1c3522` "Hide goal sensors, mutate offspring, remove experiment maps" (três
  mudanças num commit), `6cc49cd3` "Integrate behavior archive and adaptive
  evolutionary pressure", `be588d24` "Prevent shared action replay and newborn alpha
  cascades". Amostragem de 2026-11-28 (1.126 commits num dia) mostra o mesmo padrão
  em massa.

## 10. Implicações para a auditoria

1. **Nada da auditoria de 2026-12-07 está na main.** O plano mestre, os 31 módulos da
   Fase 0 e as 31 notas `audit-update-*` existem só na branch `key-door`. Qualquer
   avaliação do "estado atual do projeto" precisa dizer explicitamente *de qual branch*
   está falando: a main (tip `962c421b`, 2026-12-07) **não contém** nenhuma das
   correções da Fase 0.
2. **A correção key-door também não está na main** — e nem na branch do plano mestre.
   São dois trabalhos paralelos e mutuamente invisíveis, com nomes que sugerem o
   contrário.
3. **O trabalho de `experiment-lifecycle` só é detectável por comparação de árvores.**
   Por branch/merge, ele parece não incorporado; por conteúdo, está 100% na main
   (squash #22 + #23). Auditoria baseada só em `git branch --merged` ou em merges
   erraria essa conclusão — e o mesmo pode valer para outros trabalhos.
4. **O `MASTER-PLAN` é frágil por construção.** Reescrito 34 vezes em 80 commits,
   já foi destruído uma vez (`74f9aeed`) e restaurado no commit seguinte sem
   diagnóstico da causa. O arquivo final está íntegro (631 linhas), mas o processo
   que o produz não é confiável.
5. **O histórico dificulta a revisão independente.** 91,6% de commits de 1 arquivo,
   1.126 commits num único dia, mensagens formulaicas ou sem escopo, merges diretos
   sem PR e squash sem referência à branch de origem: não há trilha de revisão
   verificável para as correções de dezembro/06 — só a confiança no autor.
6. **Divergência aberta:** as branches `key-door` (80 commits) e `key-door-v2`
   (5 commits) partem do mesmo tip da main e não se fundiram entre si nem com a main.
   Fundir uma sem a outra, ou fundir as duas sem resolver a precedência, são os
   cenários de conflito mais prováveis — e não há PR aberto verificável pelo clone
   para arbitrar a ordem.

## 11. Os 5 achados mais importantes

1. **Nada da auditoria 2026-12-07 está na main.** A branch `fix/key-door-chat-stall-audit-2026-12-07`
   tem 80 commits à frente da main (133 arquivos, +11.354/−162) e merge-base igual ao tip da
   main; o `MASTER-PLAN` sequer existe na main. A Fase 0 existe só na branch.
2. **As duas branches "key-door" não se conhecem.** `key-door` (plano + Fase 0) e
   `key-door-v2` (a correção key-door de fato, 5 arquivos, +144/−47) divergiram do mesmo
   tip da main sem compartilhar um único commit; fundir só uma perde a outra.
3. **O `MASTER-PLAN` foi destruído e restaurado dentro da própria branch.**
   `74f9aeed` truncou o plano de 620 para 11 linhas (−614); `004c4e9a` o restaurou para
   631 linhas. Causa: o padrão de reescrever o arquivo inteiro a cada commit (34 de 80).
4. **O trabalho de `experiment-lifecycle` está na main, mas invisível por branch.**
   A branch tem 5 commits à frente e nunca foi fundida — porém o PR #22 (`4b8c4296`)
   tem árvore **idêntica** ao tip da branch (squash), e o #23 completa o diff. Auditoria
   por merges erraria; só a comparação de árvores prova a incorporação.
5. **Histórico irrevisável na prática.** 2.737 commits na main em 10 dias (1.126 só em
   28/11), 91,6% de um único arquivo, mensagens vagas ou sem escopo, merges diretos sem
   PR, e commits gigantes irrevísiveis (`48051631`: +20.188 linhas; `2b6cfda8`: 125 arquivos).
   Não há trilha de revisão verificável para as correções já incorporadas.

---

## Apêndice A — Lista completa dos 78 arquivos `audit-notes/` no diff key-door vs main

```
audit-notes/MASTER-PLAN-consolidated-architecture-audit-2026-12-07.md
audit-notes/audit-final-cross-document-contract-consistency-2026-12-07.md
audit-notes/audit-update-action-observation-consequence-causal-attribution-2026-12-07.md
audit-notes/audit-update-attention-focus-memory-query-autonomous-decision-2026-12-07.md
audit-notes/audit-update-attention-working-memory-memory-retrieval-decision-2026-12-07.md
audit-notes/audit-update-autonomous-experimentation-curiosity-causal-cycle-2026-12-07.md
audit-notes/audit-update-autonomous-experimentation-hypotheses-curiosity-2026-12-07.md
audit-notes/audit-update-autonomous-intermediate-goals-agenda-2026-12-07.md
audit-notes/audit-update-body-sensory-motor-physical-causal-learning-2026-12-07.md
audit-notes/audit-update-cognitive-data-integrity-authenticity-isolation-privacy-2026-12-07.md
audit-notes/audit-update-collective-boundary-goal-secrecy-2026-12-07.md
audit-notes/audit-update-concurrency-synchronization-race-conditions-2026-12-07.md
audit-notes/audit-update-continuous-learning-memory-retention-revision-2026-12-07.md
audit-notes/audit-update-cross-subsystem-integration-atomicity-neural-contracts-2026-12-07.md
audit-notes/audit-update-determinism-reproducibility-execution-equivalence-2026-12-07.md
audit-notes/audit-update-effective-configuration-executor-contracts-2026-12-07.md
audit-notes/audit-update-event-chat-interaction-inventory-2026-12-07.md
audit-notes/audit-update-experimental-validity-metrics-causal-evidence-2026-12-07.md
audit-notes/audit-update-generalization-transfer-semantic-abstraction-2026-12-07.md
audit-notes/audit-update-inherited-semantic-neural-access-2026-12-07.md
audit-notes/audit-update-initialization-restoration-resume-contracts-2026-12-07.md
audit-notes/audit-update-interaction-goal-policy-2026-12-07.md
audit-notes/audit-update-knowledge-identity-provenance-chain-of-custody-2026-12-07.md
audit-notes/audit-update-language-communication-message-understanding-2026-12-07.md
audit-notes/audit-update-lifecycle-death-consolidation-experiment-termination-2026-12-07.md
audit-notes/audit-update-lifetime-learning-neural-plasticity-evolution-2026-12-07.md
audit-notes/audit-update-lineage-extensibility-experiment-isolation-2026-12-07.md
audit-notes/audit-update-long-horizon-planning-strategy-revision-2026-12-07.md
audit-notes/audit-update-migrations-version-compatibility-knowledge-preservation-2026-12-07.md
audit-notes/audit-update-object-properties-affordances-investigation-causality-2026-12-07.md
audit-notes/audit-update-objectives-motivation-reward-pressure-2026-12-07.md
audit-notes/audit-update-observability-individual-diagnostics-decision-trace-2026-12-07.md
audit-notes/audit-update-open-environment-adaptation-rule-changes-2026-12-07.md
audit-notes/audit-update-perception-contracts-sensor-extensibility-neural-evolution-2026-12-07.md
audit-notes/audit-update-persistence-recovery-confidence-2026-12-07.md
audit-notes/audit-update-private-collective-accepted-inherited-knowledge-boundaries-2026-12-07.md
audit-notes/audit-update-python-android-ui-state-reconciliation-2026-12-07.md
audit-notes/audit-update-recovery-checkpoints-lifecycle-consistency-2026-12-07.md
audit-notes/audit-update-scalability-resource-limits-data-growth-2026-12-07.md
audit-notes/audit-update-scientific-validity-learning-chance-memorization-transfer-2026-12-07.md
audit-notes/audit-update-semantic-abstraction-generalization-transfer-2026-12-07.md
audit-notes/audit-update-silent-failures-event-dispatch-persistence-integrity-2026-12-07.md
audit-notes/audit-update-silent-failures-exception-integrity-cross-subsystem-2026-12-07.md
audit-notes/audit-update-social-cooperation-coordination-communication-2026-12-07.md
audit-notes/audit-update-time-awareness-temporal-attention-waiting-2026-12-07.md
audit-notes/audit-update-universal-interaction-action-perception-2026-12-07.md
audit-notes/module-00-01-secret-b.md
audit-notes/module-00-02-universal-event-envelope.md
audit-notes/module-00-03-event-context-integration.md
audit-notes/module-00-04-episode-envelope-persistence.md
audit-notes/module-00-05-memory-experiment-isolation.md
audit-notes/module-00-06-memory-access-namespace.md
audit-notes/module-00-07-collective-experiment-namespace.md
audit-notes/module-00-08-source-event-identity.md
audit-notes/module-00-09-interface-semantic-versioning.md
audit-notes/module-00-10-event-dispatch-failure-recovery.md
audit-notes/module-00-11-world-knowledge-flush-close-recovery.md
audit-notes/module-00-12-multi-file-commit-observability.md
audit-notes/module-00-13-operation-journal-recovery-idempotency.md
audit-notes/module-00-14-separate-deposit-recovery.md
audit-notes/module-00-15-operation-cursor-correlation.md
audit-notes/module-00-16-unknown-message-observability.md
audit-notes/module-00-17-phase0-gate-review.md
audit-notes/module-00-18-snapshot-checkpoint-provenance.md
audit-notes/module-00-19-strict-event-context.md
audit-notes/module-00-20-experiment-context-propagation.md
audit-notes/module-00-21-episodic-record-provenance.md
audit-notes/module-00-22-managed-episodic-repository-integration.md
audit-notes/module-00-23-integrated-phase0-gate-review.md
audit-notes/module-00-24-binding-secret-b-sensor-barrier.md
audit-notes/module-00-25-explicit-world-event-access-classification.md
audit-notes/module-00-26-managed-world-knowledge-experiment-namespace.md
audit-notes/module-00-27-episode-export-identity-validation.md
audit-notes/module-00-28-episode-record-json-envelope-validation.md
audit-notes/module-00-29-snapshot-interface-contracts.md
audit-notes/module-00-30-cooperative-payload-contract.md
audit-notes/module-00-31-event-failure-journal.md
audit-notes/universal-learning-interaction-regression-contract-2026-12-07.md
```

## Apêndice B — Os 47 commits de documentação da branch key-door (ordem cronológica)

Todos de Alexandre, 2026-12-07, 1 arquivo cada (`audit-notes/*.md`), 0 testes, 0 código.
Formato: `sha | +linhas | assunto`.

```
31b3d940 | +217 | docs(audit): define universal learning and interaction regression contract
82baf4ec | +82  | docs(audit): reconcile goal protections and interaction gaps
e92909d6 | +120 | docs(audit): detail universal event and interaction gaps
7402ecfb | +115 | docs(audit): map memory recovery and confidence gaps
fb7e1497 | +61  | docs(audit): identify collective goal secrecy boundary gaps
6e778c53 | +105 | docs(audit): map inherited semantic access to neural inputs
c58f29bb | +125 | docs(audit): inspect lineage extensibility and experiment isolation
8315672b | +130 | docs(audit): map universal interaction and neural action gaps
ae7e6bf4 | +121 | docs(audit): map perception contracts and neural evolution gaps
79341a40 | +119 | docs(audit): document object properties and causal investigation gaps
15e8e225 | +145 | docs(audit): document causal attribution gaps in action experience
d00cf998 | +123 | docs(audit): document autonomous experimentation and hypothesis gaps
9deade97 | +153 | docs(audit): assess attention and working memory pathways
d9f850b7 | +146 | docs(audit): assess semantic generalization and skill transfer
5e2704d6 | +190 | docs(audit): assess social cooperation and coordination
b03bc66d | +154 | docs(audit): document continuous learning and memory retention gaps
11bf4236 | +190 | docs(audit): document experimental validity and causal evidence gaps
50a0e6fc | +151 | docs(audit): document recovery and lifecycle consistency gaps
fe126916 | +176 | docs(audit): document lifecycle and memory consolidation gaps
49cd83bf | +169 | docs(audit): document silent failure and event dispatch integrity gaps
099a7be7 | +97  | docs(audit): document silent failures and cross-store integrity
55e09808 | +109 | docs(audit): document Python Android UI reconciliation gaps
bbdd2287 | +165 | docs(audit): document concurrency and synchronization risks
4888bde7 | +214 | docs(audit): document determinism and reproducibility gaps
21849637 | +222 | docs(audit): assess scientific validity of learning claims
cb112664 | +201 | docs(audit): assess scalability and resource growth
c23cc925 | +254 | docs(audit): assess observability and decision diagnostics
1b26f80e | +210 | docs(audit): assess cognitive data integrity and isolation
060d2ca5 | +126 | docs(audit): document effective configuration contract drift
e941564e | +133 | docs(audit): document initialization and restoration contract gaps
2357708d | +107 | docs(audit): document migration and version compatibility gaps
7a4a743c | +118 | docs(audit): document knowledge provenance and chain of custody
2ceec48b | +107 | docs(audit): document private and collective knowledge boundaries
347ae8f4 | +95  | docs(audit): document attention and autonomous decision gaps
fac9c2dc | +127 | docs(audit): document objective and reward pressure contracts
899bd6d7 | +105 | docs(audit): distinguish lifetime learning from evolution
f0a61911 | +130 | docs(audit): inspect embodied sensing and physical learning
a5a8bca1 | +123 | docs(audit): inspect semantic generalization and transfer
ed4e9de4 | +119 | docs(audit): inspect temporal awareness and waiting
0f2b71cc | +112 | docs(audit): inspect long-horizon planning and strategy
3ecd0780 | +121 | docs(audit): inspect curiosity and causal experimentation
d3ed6dbe | +127 | docs(audit): inspect language and message understanding
b87bcb2f | +119 | docs(audit): inspect open-world adaptation and rule changes
cff2a14b | +115 | docs(audit): inspect autonomous objective selection
8d020d8d | +132 | docs(audit): inspect cross-subsystem integration contracts
30a5a9a9 | +140 | docs(audit): reconcile architecture and project contracts
37bfa748 | +368 | docs(audit): consolidate architecture findings and correction plan
```

## Apêndice C — Log completo `origin/main..origin/fix/key-door-chat-stall-audit-2026-12-07-v2`

```
56fe602a 2026-12-07 Alexandre fix(validation): require unique key-door pairs
df12f6c0 2026-12-07 Alexandre test(validation): cover orphaned and duplicate key-door pairs
a5b51665 2026-12-07 Alexandre fix(android): validate unique key-door pairs before save
3958f658 2026-12-07 Alexandre test(editor): reject orphaned and ambiguous key-door pairs
57903402 2026-12-07 Alexandre test(android): cover key-door editor readiness
```

## Apêndice D — Verificação de incorporação das branches de dezembro/06 (resumo numérico)

| Branch | Tip | Merge-base c/ main | À frente | Atrás | Ancestral da main? | Entrada na main |
|---|---|---|---|---|---|---|
| `fix/audit-findings-2026-12-06` | `e920095b` | `e920095b` (o tip) | 0 | 15 | Sim | Merge `dc8a538e`, sem PR |
| `fix/audit-independent-2026-12-06` | `8b27be2d` | `8b27be2d` (o tip) | 0 | 32 | Sim | Indireta, via `dc8a538e`/`d116b731` |
| `fix/phase-2-exploration-penalties-2026-12-06` | `e434765e` | `e434765e` (o tip) | 0 | 13 | Sim | Merge `d116b731`, sem PR |
| `fix/experiment-lifecycle-and-population-spawn-2026-12-07` | `11bb48f0` | `96a641b3` | 5 | 2 | Não | Squash PR #22 (`4b8c4296`, árvore idêntica ao tip) + PR #23 (`962c421b`) |
| `fix/key-door-chat-stall-audit-2026-12-07` | `004c4e9a` | `962c421b` (tip main) | 80 | 0 | Não | **Não incorporada** |
| `fix/key-door-chat-stall-audit-2026-12-07-v2` | `57903402` | `962c421b` (tip main) | 5 | 0 | Não | **Não incorporada** |
```
