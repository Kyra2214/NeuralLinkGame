# Relatório final — Onda 2 (final): diagnóstico Fase 3 + snapshot + suíte completa

**Data:** 2026-12-11 · **Branch:** `fix/chat-vivos-2026-12-10` · **Worktree:**
`~/workspace/nlg-chat-vivos-worktree` · **HEAD inicial da onda:** `410dc1a5` ·
**HEAD final da onda:** `39309a4a` (0416e964 + correção da regressão F317, ver §7/§12) · **Remote HEAD:** `8edf9f1b` (não tocado)

**Âmbito:** esta onda é a onda final do ciclo de correção: (1) diagnóstico
Fase 3 (H-G5/H-G6/H-G7, D4/D9/D10.1) — documento + testes de medição, sem
mudar comportamento; (2) snapshot do repositório por rodada + TMPDIR
documentado — script implementado e provado; (3) suíte completa no HEAD
final. **Nada de push, merge ou PR** — só commits locais, organizados.
O experimento parado (`~/workspace/experimento-12x12-fase2-2026-12-10/`)
foi **só lido, nunca tocado**.

**Documentos desta onda:**
`docs/experiments/chat-vivos-fase1/DIAGNOSTICO-FASE3-ONDA2-2026-12-11.md`
(diagnóstico completo com números, opções e decisões);
`tests/test_medicao_fase3_onda2.py` (10 testes de medição);
`scripts/snapshot_test_round.sh` + `tests/README.md` (snapshot + TMPDIR).

---

## 1. Estado inicial do repositório

- Branch `fix/chat-vivos-2026-12-10`, HEAD `410dc1a5` (todas as ondas de
  correção anteriores commitadas), árvore limpa exceto o doc de auditoria
  não commitado `docs/experiments/chat-vivos-fase1/AUDITORIA-COMPLETA-2026-12-11.md`
  — que **continua não commitado** no fim desta onda (será decidido depois;
  não faz parte desta entrega).
- Remote HEAD `8edf9f1b`, sem push nesta onda.
- O ficheiro `PLANO-CORRECOES.md` não existe neste worktree — vive no
  worktree do re-run (`~/workspace/experimento-12x12-flags-ligadas-2026-12-10/PLANO-CORRECOES.md`,
  Fase 3); foi lido de lá.

## 2. Lista completa de bugs identificados

Diagnóstico Fase 3 (todos já descritos na auditoria; aqui quantificados —
nenhum é novo, nenhum foi corrigido nesta onda por decisão de desenho):

| # | Gravidade (auditoria) | Bug |
|---|---|---|
| H-G5 | Moderado | Habilidade validada quase nunca se forma (identidade de contexto exata, 24 entradas arredondadas); herdada, invisível para a seleção |
| H-G6 | Moderado | Teleporte registado mas sem caminho até a decisão nem até a rota; 0 pontos; sem encadeamento |
| H-G7 | Moderado | Fitness premia re-caminhar território herdado (`discovery.known` conta como `new`) |
| D4 | Grave (integração) | Vida acaba antes da cadeia chave→porta→B (cadeia ótima 220 ticks; vida efetiva ~131–212) |
| D9 | Moderado | Pressão pune exploração legítima lenta (`valid_exploration = False` em células conhecidas; −10/limiar após tick 150; inatividade −50 ao empurrar porta fechada) |
| D10.1 | Leve | Recompensa de célula espacial +1, não +2 (tabela oficial vs. fallback legado) |

Achado lateral desta onda (não é Fase 3, registado para a próxima):
**coorte temporal que nunca avança com pop ≥ 2** (G3/G4) — ver §9.

## 3. Causa-raiz de cada problema

- **H-G5:** `record_outcome` (`memory/learning_memory.py:235+`) exige 3
  sucessos do mesmo `(context_hash, ação)`; `_signature` arredonda 24
  entradas contínuas a 1 casa e exige igualdade exata do vetor inteiro —
  em mundo aberto o contexto arredondado quase nunca se repete 3×.
  `validated_skill_count` (`evolution/evaluation.py:78-94`) conta só
  contribuidores do banco; herdadas vivem em `_inherited_skills`, fora do
  banco. O sensor (`LearnedSkillSensor`, 3 entradas) é só sugestão.
- **H-G6:** `ROUTE_TARGET_PRIORITY = (GOAL, DOOR, KEY)` — TELEPORT fora;
  `find_route`/`plan_route` sem parâmetro de teleporte (BFS só com
  paredes); teleporte sem valor na tabela oficial; após o salto o contexto
  muda e a identidade H-G5 quebra.
- **H-G7:** `individual_discovery_count` conta `discovery.new` **e**
  `discovery.known`; `report_discovery` dispara a cada entrada numa célula
  nova para o passo, mesmo que conhecida — sem checagem de `knows()`.
- **D4:** velocidade 1 minicélula/tick + cadeia mínima de 22 células =
  220 ticks; piso de score −30 mata em média aos 157 ticks; receita de
  +1/célula nova esgota-se com o mapa coberto (133/144); custos −50
  (inatividade) e −10/limiar (pressão) acumulam.
- **D9:** `valid_exploration = individual_cell_was_unknown or
  produced_information(...)` — só 3 nomes contam como informação
  produzida; atravessar conhecido dá `False`; o relógio só zera com
  `record_green` (descoberta global nova); exploração válida apenas adia
  a cobrança, não a perdoa. Inatividade mede progresso líquido (0,3/10
  passos) — empurrar porta fechada é ~0.
- **D10.1:** `domain/scoring_table.py:64` (`"spatial-cell": 1`) é a tabela
  oficial; `domain/scoring.py:55` (`ScorePolicy.new_discovery = 2`) é o
  fallback legado para eventos sem tipo reconhecível.

## 4. Correções realizadas

**Nenhuma correção de comportamento nesta onda — por desenho.** A Fase 3
é diagnóstico + proposta; valores de pontos/pressão, identidade de
habilidade validada, `valid_exploration` e `spatial-cell` +1 vs +2 só
mudam com escolha de Alexandre (decisões 6 e 7). O que foi **feito**:

1. **Diagnóstico Fase 3 documentado** (ver §2/§3 e o documento dedicado),
   com nexo causal, números medidos, opções com prós/contras e o que cada
   decisão destravaria.
2. **10 testes de medição** (`tests/test_medicao_fase3_onda2.py`) que
   quantificam cada problema sem o corrigir.
3. **Snapshot por rodada implementado e provado**
   (`scripts/snapshot_test_round.sh` + `tests/README.md`): fonte de
   verdade = commit git; consultas remotas 0/0; manifesto por rodada.
4. **TMPDIR=~/tmp-nlg documentado como padrão** (o gargalo real é ~2,5 GB
   de SQLite local por suíte num `/tmp` tmpfs de 512 MB).

## 5. Arquivos alterados

| Ficheiro | Mudança |
|---|---|
| `docs/experiments/chat-vivos-fase1/DIAGNOSTICO-FASE3-ONDA2-2026-12-11.md` | Novo (diagnóstico Fase 3 + Parte 2 snapshot) |
| `tests/test_medicao_fase3_onda2.py` | Novo (10 testes de medição) |
| `scripts/snapshot_test_round.sh` | Novo (snapshot por rodada) |
| `tests/README.md` | Novo (TMPDIR + snapshot + falhas pré-existentes) |
| `tests/test_f317_migration_contamination.py` | Guarda F317: isenção nominal e justificada do roteiro de medição do chat (ver §7, grupo D) |
| `docs/experiments/chat-vivos-fase1/RELATORIO-ONDA2-FINAL-2026-12-11.md` | Novo (este relatório) |

**Não alterados:** nenhum ficheiro de `src/`; nenhum valor, limiar ou
tabela; o experimento parado; o doc de auditoria não commitado.

## 6. Quantidade de testes executados

Suíte completa no HEAD `0416e964`, sem interrupção (PID 5690 correu do
início ao fim; nenhuma morte por VM, nenhum relançamento necessário):

- **Comando:** `/home/hatch/workspace/nlg-musa-venv/bin/python -m pytest -q -p no:cacheprovider`
  (cwd no worktree, `TMPDIR=/home/hatch/tmp-nlg`, `PYTHONPATH=src`).
- **Log:** `~/workspace/suite-onda2-final-2026-12-11.log`.
- **Duração:** 3.554,17 s (0:59:14).
- **Total executado: 3.147 testes** — 3.122 passed, 21 failed, 3 errors,
  1 skipped — **+ 68 subtests passed**.
- **Total executado (efetivo, após a correção do §7): 3.147 testes** —
  3.123 passed, 20 failed, 3 errors, 1 skipped, 68 subtests passed (a
  correção F317 é só de teste; a suíte completa não foi rodada de novo
  após ela — ver §7).

## 7. Aprovados e reprovados

**A suíte NÃO está verde: 21 failed + 3 errors no HEAD `0416e964`.**
Nenhuma das falhas é da Fase 3 (diagnóstico apenas) nem das correções
C-B3/C-B5/C-B4 e C-B6–C-B10 desta onda — os testes dessas ondas passam.
Distribuição (nomes completos no log, linhas 1321–1344):

| Grupo | Quantidade | Falhas |
|---|---|---|
| **A. Cérebro 32 vs 44 entradas** (`ValueError: Cérebro espera 32 entradas, mas o contrato fornece 44`, `domain/individual.py:151`) | 15 failed + 3 errors | `test_episode_benchmark.py` (4: `test_cli_writes_json_report`, `test_instrumentation_is_restored`, `test_report_has_workload_result_and_stage_breakdown`, `test_restarts_finished_episodes_to_reach_requested_steps`); `test_episode_benchmark_report_and_cli.py` (1 failed: `test_main_prints_report_and_path` + 3 errors em setup: `test_report_workload_and_environment`, `test_breakdown_stage_rows_sorted_with_remainder_last`, `test_format_report_contains_expected_sections`); `test_example_run_single_goal_main.py` (10: `test_report_layout_and_fixed_text`, `test_positions_and_remaining_distance_are_consistent`, `test_score_line_matches_record`, `test_record_metadata_reflects_arguments`, `test_network_topology_is_two_hidden_layers_16_and_12`, `test_printed_score_is_the_episode_score`, `test_same_seed_reproducible_except_episode_id`, `test_defaults_seed_7_and_artifacts_output`, `test_default_max_steps_is_10000`, `test_module_entry_point_subprocess`) |
| **B1. Dimensão (mediado)** (`ValueError: Cérebro espera 25 entradas, mas o contrato fornece 45`, `domain/individual.py:151`) | 2 failed | `test_musa_mediated_temporal_channel.py` (`test_honest_mediated_producer_pattern_is_identical_across_goals`, `test_temporal_channel_capacity_with_injected_goal`) |
| **B2. Codec cooperativo** (`ValueError: Rede neural não foi configurada para input_size cooperativo`, `engine/population_runner.py:44`) | 2 failed | `test_musa_cooperative_semantic_secrecy.py` (`test_correlation_gate_passes_for_honest_brains`, `test_correlation_gate_detects_adversarial_brain`) |
| **C. Expansão de cérebro herdado** (`AssertionError`, `evolution/brain_upgrade.py:181`) | 1 failed | `test_example_run_a_to_b_make_life.py::test_small_inherited_brain_is_expanded_to_the_current_sizes` |
| **D. F317 — regressão da Onda 2 (CORRIGIDA)** | 1 failed | `test_f317_migration_contamination.py::MigrationContaminationTests::test_f317_no_migration_mechanism_exists` |

**Causa-raiz do grupo A (pré-existente):** `run_single_goal.py:60`
e os benchmarks dimensionam o cérebro com
`input_size = SensorSuite.input_size` (32 após a D5.4), mas o
`attach_brain` soma sempre o bloco de rota (+12, `extra_inputs =
{'route_planning', 12}`) porque o `route_planning` é sempre ligado
desde `31a5e21e` — e `run_single_goal.py` é idêntico no `a9cd7cc3`
(onde `route_planning_enabled` nem existia em `episode.py`, logo o
bloco não era somado). O grupo B2 é o mesmo padrão no lado cooperativo
(o cérebro não foi configurado para o `input_size` cooperativo). O
grupo C é o `brain_upgrade` já registado como pré-existente.

**Prova de pré-existência (grupos A+B1+B2+C):** os mesmos 6 ficheiros
foram rodados num worktree separado no base `2b02e205` (HEAD da
auditoria, anterior à Onda 2), com o mesmo comando e ambiente
(`TMPDIR=~/tmp-nlg`, `PYTHONPATH=<worktree>/src`): **a lista de
20 failed + 3 errors é a mesma do HEAD `0416e964`** — a única
diferença é o grupo D. **Correção (Etapa 2 — B1, 2026-12-11):** a
alegação original de "byte-idêntica" valia para a lista de testes, não
para o texto do erro — em B1 os valores do erro diferem (37 no base →
45 no HEAD, por D5.4, sensores 24→32). O grupo B foi dividido em B1
(dimensão, `individual.py:151`) e B2 (codec cooperativo,
`population_runner.py:44`), que são sítios de falha distintos. O worktree de verificação
(`~/workspace/nlg-bisect-base`) foi removido após a comparação.

**Grupo D — única regressão da Onda 2, corrigida:** a guarda F317
varre todos os `scripts/*.py` e reprova qualquer menção a
`world_knowledge`; o roteiro de medição
`scripts/bench_chat_ingest_2dbx.py` (adicionado na Onda 2, commit
`f2ebe262`) usa legitimamente `WorldKnowledgeMemory` num diretório
temporário — é medição, não migração. **Correção (commit `39309a4a`,
só de teste):** isenção nominal e justificada desse roteiro na guarda;
qualquer outro script que toque em conhecimento do mundo continua a
reprovar. **Confirmação:** `test_f317_migration_contamination.py`
isolado — 7 passed, 1 skipped; subconjunto afetado re-rodado no HEAD
final — 20 failed + 3 errors, idêntico ao base `2b02e205`.

**Discrepância a esclarecer (não resolvida nesta onda):** a auditoria
regista uma suíte completa com 0 falhas, mas a reprodução no próprio
HEAD da auditoria (`2b02e205`) devolve as mesmas 20 falhas + 3 erros
dos grupos A+B1+B2+C — a corrida da auditoria deve ter sido noutro
HEAD/configuração. Os 20+3 são reais no `2b02e205` e no `0416e964` e
ficam como pré-existentes documentados, não como regressão da Onda 2.

## 8. Resultados das simulações completas

- **Experimento 12×12 parado (só lido):** 17 gerações × 30 indivíduos =
  510 indivíduos; chaves 9, portas 3, chegadas em B 2; cobertura acumulada
  133/144; usos de teleporte 182 (151 indivíduos); `discoveries_new` 42 vs
  `discoveries_known` 67.248; `mean_final_tick` por geração 66,9 → 211,8;
  fim por piso 505, por falha 3, por vitória 2. Detalhe por indivíduo e
  por geração no documento de diagnóstico (§D4).
- **Simulação do `BirthScheduler`** (seed 7, vida U(100,200) ticks,
  3.000 ticks): pop = 1 → 21 gerações completas; pop = 2, 5, 30 →
  `temporal_generation` fica em 0 e `completed_generations` vazio (ver §9).
- **Sondas de medição** (testes): H-G5 0 validadas em 300 contextos com
  jitter (σ = 0,05 e 0,15); H-G7 contagem 6 com 1 new + 5 known; D9 −90
  em 550 ticks sem exploração válida e −40 em 140 ticks de rota conhecida.
- **Nenhum experimento novo** foi rodado nesta onda (nenhum re-run sem ok
  de Alexandre).

## 9. Comportamento da população e das gerações

- No experimento parado: a população aprende por herança (30/30 nascem
  sabendo a chave nas gerações 11–16 e 30/30 sabendo B nas 13–16), mas a
  vida curta + pressão impedem a cadeia: gerações 13–16 coletam 0, 0, 0, 1
  chaves apesar de nascerem sabendo a chave. A Regra nº 1 não se verifica
  por falta de vida, não por falta de conhecimento.
- **Coorte que nunca avança com pop ≥ 2 (achado da onda G4, confirmado
  aqui por simulação):** no modo temporal, cada morte — enquanto houver um
  vivo da geração ou um substituto pendente da mesma geração (o atraso de
  5 ticks faz o pendente sobrepor-se à morte) — agenda a reposição **na
  mesma geração** (`experiment_lifecycle.py:240-258`). A coorte só completa
  com `live == 0` **e** nenhum pendente da mesma geração — condição que
  com pop ≥ 2 quase nunca ocorre. Simulação: pop 1 → 21 gerações em 3.000
  ticks; pop 2/5/30 → 0 gerações. Consequência: o modo temporal por
  gerações (modo b) não avança e o genoma vencedor nunca é pai (G3).
  Depende das decisões 1 e 2 de Alexandre.

## 10. Validação da comunicação entre agentes

- Nada de comunicação foi alterado nesta onda; as correções C-B3/C-B5/C-B4
  e C-B6–C-B10 das ondas anteriores não regrediram — os testes dessas
  ondas passam na suíte completa (§7: as 20 falhas + 3 erros restantes
  são pré-existentes dos grupos A+B+C, nenhuma delas em ficheiros de
  chat/comunicação).
- Medições desta onda com implicação para a comunicação:
  - H-G5: habilidades validadas (o conteúdo que viajaria por herança/chat
    como estratégia) quase não existem: 15 em 15.339 linhas no experimento.
  - H-G6: o teleporte é partilhado como ligação validada (`spatial_link`),
    mas sem aresta de rota nem encadeamento — a informação existe, o uso
    não.
  - H-G7/D9: o mesmo re-caminhar conta para o fitness e é punido pela
    pressão — inconsistência entre os dois relógios, registada no
    diagnóstico.

## 11. Métricas do snapshot e desempenho

Rodada de prova `onda2-prova` (commit `35e0c1ae`):

| Métrica | Valor |
|---|---|
| Snapshot (tamanho / ficheiros) | 8.983.678 bytes (~9 MB) / 667 ficheiros |
| Criação do snapshot | 4,5 s |
| Testes no snapshot (10 testes de medição) | 10 passed em 135,29 s (rodada total 138,39 s) |
| Mesmos testes sem snapshot | 10 passed em 107,06 s |
| Overhead do snapshot | ~28 s (+26%) + 4,5 s de criação (recompilação sem `__pycache__`, pois o `git archive` não inclui ficheiros ignorados e a rodada usa `PYTHONDONTWRITEBYTECODE=1`) |
| Integridade (SHA-256 re-verificado) | OK (`10bf6a5d…`) |
| Consultas remotas | **0 antes, 0 depois** |
| Manifesto | `~/workspace/nlg-test-snapshots/onda2-prova-35e0c1ae.MANIFESTO-RODADA.json` |

- TMPDIR: `~/tmp-nlg` (btrfs, 114 GB livres no início da onda); `/tmp`
  é tmpfs de 512 MB e não pode ser usado pelos testes de SQLite.
- Suíte completa: ver §6/§7 (em curso).

## 12. Commits realizados

| Commit | Descrição |
|---|---|
| `35e0c1ae` | `docs(onda2)`: diagnóstico Fase 3 H-G5/H-G6/H-G7/D4/D9/D10.1 com medição + 10 testes de medição |
| `0416e964` | `feat(onda2)`: snapshot do repositório por rodada + TMPDIR documentado (script + README + secção Parte 2 no diagnóstico) |

| `39309a4a` | `test(onda2)`: isentar roteiro de medição do chat na guarda F317 de migração (correção da única regressão da onda — ver §7 grupo D) |

Branch `fix/chat-vivos-2026-12-10`, HEAD final `39309a4a`. Nada
enviado ao git (sem push/merge/PR, conforme a missão).

## 13. Estado da branch

- HEAD local `39309a4a` (0416e964 + correção F317 `39309a4a`); remote HEAD `8edf9f1b` (não tocado).
- Árvore limpa exceto `docs/experiments/chat-vivos-fase1/AUDITORIA-COMPLETA-2026-12-11.md`
  (não commitado, por decisão posterior — não faz parte desta entrega).
- `route_planning` sempre ligado; seed 7 fixa no runner; nenhuma
  regressão das ondas anteriores — a única regressão introduzida nesta
  onda (F317, grupo D do §7) foi corrigida no commit `39309a4a`.
- Suíte completa no HEAD `0416e964`: 3.122 passed, 21 failed, 3 errors,
  1 skipped, 68 subtests passed, 3.554,17 s; após a correção F317 o
  estado efetivo é 3.123 passed, 20 failed, 3 errors (pré-existentes,
  provados idênticos no base `2b02e205` — ver §7). **A suíte não está
  verde.**
- Nenhum ficheiro de `src/` mudou nesta onda; a única mudança de código
  é a correção de teste F317 (`tests/`).

## 14. Pendências e limitações

- **Decisões de Alexandre 1–8 (auditoria §7)** — 1: sucesso no temporal;
  2: dreno final; 3: herança de linhagem (chat/paredes/marcos); 4: rota do
  portador da chave até à porta; 5: projetor genérico de desfechos; **6:
  habilidade validada (H-G5/H-G6/H-G7)**; **7: valores de pontos/pressão
  (D4/D9/D10.1)**; 8: semântica de recém-nascido. **9: respondida** —
  fonte de verdade do snapshot = commit git (ratificação pendente apenas
  como confirmação).
- **Falhas pré-existentes (não corrigidas nesta onda, só registadas e
  provadas — ver §7):** 20 failed + 3 errors, idênticos no base
  `2b02e205`: 15 failed + 3 errors de cérebro 32 vs 44 (exemplos e
  benchmarks dimensionam o cérebro sem o bloco de rota +12, sempre
  ligado desde `31a5e21e`); 4 cooperativos com `ValueError`
  (`input_size`); `test_small_inherited_brain_is_expanded_to_the_current_sizes`
  (`tests/test_example_run_a_to_b_make_life.py:244`,
  `brain_upgrade.py:181`). A correção é dimensionar os cérebros dos
  exemplos/benchmarks (ou o `attach_brain`) para o contrato com rota —
  fora do âmbito desta onda.
- **Suíte completa:** corrida até ao fim no HEAD `0416e964` sem
  interrupção (PID 5690, 0:59:14, log
  `~/workspace/suite-onda2-final-2026-12-11.log`); após a correção
  F317 a suíte completa **não** foi rodada de novo (correção só de
  teste, um âmbito de asserção; subconjunto afetado re-rodado e
  confirmado — ver §7).
- **Limitações das medições:** o experimento parado tem só 17/35 gerações
  (nunca completado); as sondas unitárias usam jitter gaussiano como
  aproximação do sensor real; o ótimo de 220 ticks é BFS sem exploração,
  colisões ou hesitação — o ótimo real com comportamento é maior.
- **Não feito nesta onda (fora do âmbito):** nenhuma implementação da
  Fase 3; nenhum re-run do experimento; nenhuma decisão tomada por
  Alexandre; nenhum push/merge/PR.
