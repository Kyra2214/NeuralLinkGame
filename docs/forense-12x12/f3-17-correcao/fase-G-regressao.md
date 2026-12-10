# FASE G — Regressão dos módulos afetados + sincronização documental (correção definitiva da F3.17)

**Missão:** correção definitiva da F3.17 (bypass de adoção retroativa de namespace
no `CoreService`, `allow_legacy_namespace_adoption=True`).
**Fase:** G — verificar os itens de regressão 23–28 e sincronizar a documentação
(módulo 00-26, MASTER-PLAN, dossiê, contratos).
**Data:** 2026-12-09
**Repositório:** Kyra2214/NeuralLinkGame
**Branch de trabalho:** `fix/forense-12x12-implementacao-2026-12-09`
**Worktree:** `~/workspace/nlg-forense-fix`
**HEAD da branch antes desta fase:** `bd9872082f3b100afe89ebfa645fcb7d73223f65`
(commit da Fase F; base main `04fd932dcfd9976573c8bf5e314c8f8d6795e3bf`).
**Âmbito:** só verificação + documentação. **Nenhum código de produção foi
alterado nesta fase** — nenhum item de regressão revelou defeito real, por
isso não houve correção de produção a fazer (ver §7).

Leitura prévia: `fase-B-investigacao.md`, `fase-C-implementacao.md`,
`fase-D-testes-unitarios.md`, `fase-E-testes-integracao.md` e
`fase-F-migracao-contaminacao.md`.

## 1. Item 23 — o teste PINNED foi invertido/substituído por teste permanente

**Veredicto: confirmado.**

- Teste atual: `tests/test_fase_g_validacao_integrada.py:1062`,
  `test_f317_legacy_namespace_adoption_is_rejected` — substitui o PINNED
  `test_f317_legacy_namespace_adoption_bypass_still_open_PINNED` (Fase D §2.1).
  Afirma: abertura de legado com histórico e `experiment_id="exp-novo"` é
  recusada (`ValueError`, `match="retroativamente"`); a recusa não carimba o
  banco (repetir com o mesmo id — e com outro id — continua a falhar como
  legado, não como "outro experimento"); sem identidade, o histórico antigo
  continua legível; o limite mantém-se (banco já carimbado com outro
  experimento é recusado, `match="outro experimento"`).
- Evidência executada:

```
$ PYTHONPATH=src ~/workspace/nlg-musa-venv/bin/pytest tests/test_fase_g_validacao_integrada.py -q -k "f317"
1 passed, 21 deselected in 1.28s
```

- `grep -rn "PINNED" tests/ --include="*.py"` → só a docstring do novo
  teste (`test_fase_g_validacao_integrada.py:1063`), como registo histórico
  da substituição; **nenhum teste se chama PINNED**.

## 2. Item 24 — teste permanente do caminho `experiments.create`

**Veredicto: confirmado.**

- Testes: T4 invertido
  (`tests/test_core_service.py:215`,
  `test_managed_world_knowledge_refuses_legacy_history_and_does_not_adopt_it`)
  + B.8 (`test_f317_create_with_missing_database_creates_and_stamps_it`),
  B.9 (`test_f317_create_with_legacy_database_and_history_is_refused`),
  B.10 (`test_f317_create_with_other_experiment_database_is_refused`)
  (Fase E §2–§3). B.9 corresponde ao T6 (create pré-semeado, gesto da sonda B).
- Evidência executada (conjunto com o item 25, ver §3):

```
$ PYTHONPATH=src ~/workspace/nlg-musa-venv/bin/pytest tests/test_core_service.py -q -k "f317 or managed_world_knowledge" -v
9 passed, 20 deselected in 3.70s
```

Os 9 são T4 + B.8–B.15 (o `-k` seleciona os 9 testes `test_f317_*` e o T4
invertido, cujo nome contém `managed_world_knowledge`).

## 3. Item 25 — teste permanente do caminho `experiments.resume`

**Veredicto: confirmado.**

- Testes: B.11
  (`test_f317_resume_with_legitimate_database_preserves_data` — retomada
  legítima sem perda de dados), B.12
  (`test_f317_resume_with_legacy_database_does_not_adopt_history` — resume
  directo sobre legado, correspondente ao T5) e B.13
  (`test_f317_resume_with_other_experiment_database_is_refused`)
  (Fase E §3). Nota herdada da Fase E §2.1: o resume no T4 invertido não
  chega à porta de namespace (falha antes, por falta de checkpoint); a
  porta é provada pelo B.12, cuja montagem garante um checkpoint íntegro.
- Evidência executada: mesma execução do §2 — **9 passed, 20 deselected
  em 3,70 s**, incluindo B.11, B.12 e B.13.

## 4. Item 26 — nenhum outro banco de memória ganhou exceção equivalente

**Veredicto: confirmado — nenhum banco tem válvula equivalente.**

Inspeção de **todos** os ficheiros de `src/neural_link_game/memory/`:

| Banco | Mecanismo de namespace | Válvula de adoção? |
|---|---|---|
| `WorldKnowledgeMemory` (`world_knowledge.py`) | Guarda própria, rejeição incondicional (`if has_history: raise ValueError(...)`, `:207`) após a Fase C | **Não** — parâmetro removido na Fase C |
| `CollectiveMemory` (`collective_memory.py:776`) | Helper partilhado `ensure_experiment_namespace` (sem parâmetro de exceção) | **Não** — o seu flag próprio `allow_unscoped` (`:155,189-202`) só permite abrir **sem** `experiment_id`; nunca carimba um banco legado com histórico. Com `experiment_id` e histórico, o helper rejeita incondicionalmente |
| `PopulationMemoryManager` (`population_memory.py:626,710-724`) | Guarda própria, rejeição incondicional com histórico em `knowledge_records`, `knowledge_evidence`, `consolidation_batches` ou arquivos `individual-*.sqlite3` | **Não** |
| `CollectiveExperienceDeposit` (`experience_deposit.py:71`) | Helper partilhado `ensure_experiment_namespace` | **Não** |
| `learning_memory`, `semantic_memory`, `semantic_knowledge`, `integrity`, `decision`, `access_policy` | Não tratam `experiment_id` (grep: 0 ocorrências fora de comentários/docstrings) | Não há onde esconder uma exceção |
| Helper partilhado (`experiment_namespace.py:27-64`) | `ensure_experiment_namespace(connection, experiment_id)` — sem parâmetro de exceção; com `experiment_id=None` não carimba nada; com histórico, rejeita | **Não** |

Outras verificações:

```
$ grep -rn "allow_" src/neural_link_game/memory/*.py | grep -v allow_nan
collective_memory.py:155,168,189,190,193,197,202   (só allow_unscoped — ver acima)
$ grep -rn "experiment_id" src/neural_link_game/memory/*.py | grep -i "insert\|update"
experiment_namespace.py:65   (INSERT canónico do helper, caso sem histórico)
population_memory.py:727     (INSERT canónico da herança, caso sem histórico)
world_knowledge.py:218       (INSERT canónico, caso sem histórico)
```

Só 3 pontos de escrita de `experiment_id` em todo `memory/`, todos
guardados pela rejeição prévia quando há histórico. A migração interna de
`collective_memory.py:623` (`content_migrated`, backfill de claims versão
1→2) é migração de esquema/conteúdo dentro do próprio banco coletivo — não
escreve `experiment_id`, não move registos entre experimentos (já verificado
na Fase F §2.1).

Testes de isolamento desses bancos: rodados no conjunto dos módulos
afetados (§8) — `test_collective_memory_boundaries.py`,
`test_collective_memory_integrity.py`,
`test_collective_memory_import_validation.py`, `test_collective_chat.py`,
`test_population_memory.py`, `test_population_memory_2_plus_x.py`,
`test_population_memory_orphans_and_merge.py`,
`test_experience_deposit.py`, `test_musa_cross_experiment_memory.py` —
todos verdes (ver §8).

## 5. Item 27 — todos os chamadores de `WorldKnowledgeMemory`

**Veredicto: confirmado — os mesmos 3 de produção da Fase B; nenhum novo
chamador surgiu.**

Grep exaustivo (`grep -rn "WorldKnowledgeMemory(" --include="*.py" .` em
`src/`, `tests/`, `lab/`, `examples/`):

| # | Local | Opção de adoção | Notas |
|---|---|---|---|
| P1 | `src/neural_link_game/service/core_service.py:981` (`_new_session`) | **ausente** | `WorldKnowledgeMemory(run_root / "world-knowledge.sqlite3", experiment_id=experiment_id)` — o flag foi removido na Fase C |
| P2 | `src/neural_link_game/examples/run_a_to_b_population.py:589-593` | ausente (`False` por omissão — o parâmetro já não existe) | Usa `chat_database_path` distinto e recusa diretório com dados (`:577-580`) |
| P3 | `src/neural_link_game/lab/storage_benchmark.py:52` | ausente | `**options` com `MODES` só contendo `persistent_connection`/`synchronous` (`:40-43`); diretório temporário apagado no fim |

- Nenhuma outra construção em `src/` (verificado: `lab/replay.py`,
  `lab/repository.py`, `lab/observation.py`, `lab/benchmarks.py`,
  `lab/dashboard.py`, `service/live_run.py` — só recebe a memória por
  parâmetro — `engine/population_runner.py`, `engine/episode.py` e
  `persistence/` não constroem). Não há imports com alias.
- Construções em `tests/`: ~90, todas sobre `tmp_path`, nenhuma com o
  kwarg removido. As únicas ocorrências de
  `allow_legacy_namespace_adoption` em `tests/*.py` são docstrings, o
  teste de `TypeError` do T3 (`test_world_knowledge_round.py:371-375`,
  que passa o kwarg precisamente para provar que já não é aceite) e as
  asserções de ausência do B.15 e do C-neg-1. O helper
  `tests/test_chat_round_cache.py:10` (`_memory(tmp_path, **extra)`) não
  recebe o kwarg em nenhum chamador.

## 6. Item 28 — a API não oferece opção oculta para reativar o bypass

**Veredicto: confirmado.**

Assinaturas públicas inspeccionadas:

- `CoreService.handle(method, params)` (`:173`) e `handle_json` (`:186`):
  recebem `params: dict[str, Any]`; `_experiments_create` (`:585`) e
  `_experiments_resume` (`:850`) lêem apenas chaves nomeadas
  (`experiment_id`, `phase_id`, `name`, `notes`, `population_size`,
  `seed`, `max_steps_per_episode`, `duration`, `budget`,
  `memory_retention_policy`, `life_policy`, …). **Parâmetros desconhecidos
  de nível superior são silenciosamente ignorados** — não rejeitados, mas
  também não honrados (ver B.15, abaixo).
- `CoreService._new_session(experiment_id, phase_id, seed, population,
  coordinator, *, duration=None, temporal=False)` (`:974-984`): nenhum
  parâmetro de adoção; constrói o `WorldKnowledgeMemory` só com
  `experiment_id`.
- `WorldKnowledgeMemory.__init__(database_path, *, chat_database_path=None,
  persistent_connection=True, synchronous=None, experiment_id=None)`
  (`world_knowledge.py:124-130`): nenhum parâmetro de adoção/migração/
  legado.
- Fábricas/helpers de abertura de banco: `_new_session` é o único ponto de
  abertura gerenciada; não há outra fábrica que construa
  `WorldKnowledgeMemory` em `src/` (ver §5).
- `grep -rn "\*\*kwargs|\*\*params|\*\*options" src/neural_link_game/service/
  src/neural_link_game/memory/` → **0 ocorrências**.
- `grep -rn "getenv|environ" src/neural_link_game/service/
  src/neural_link_game/memory/` → **0 ocorrências**. Nenhuma variável de
  ambiente é lida nestes módulos.
- `grep -rn "allow_legacy_namespace_adoption" src/ --include="*.py"` →
  **0 ocorrências** (re-executado nesta fase).

Teste B.15 executado (incluído no conjunto do §2 — **passed**):
`test_f317_managed_flow_offers_no_legacy_adoption_option`
(`tests/test_core_service.py:652`): (1) o nome não aparece no código de
`core_service` nem de `world_knowledge`, e nenhuma variável de ambiente é
lida nesses módulos; (2) o construtor já não aceita o kwarg e
`_new_session` não o menciona; (3) comportamento — passar
`"allow_legacy_namespace_adoption": True` ao create sobre um banco legado
continua a recusar (`ValueError`, `"retroativamente"`, sem carimbo): a
opção é ignorada, não honrada. Nota honesta herdada da Fase E: com banco
novo a opção é igualmente ignorada e o create devolve `ok True` — por isso
o teste não afirma rejeição do parâmetro em si, e sim a ausência da opção
no código e a sua ineficácia sobre o banco legado.

## 7. Defeitos revelados pela regressão

**Nenhum.** Nenhum item de regressão revelou comportamento de produção
incorrecto: o PINNED foi substituído, os caminhos create/resume recusam
legado com histórico e preservam a retomada legítima, nenhum outro banco
tem válvula, nenhum novo chamador surgiu, nenhuma opção oculta existe.
Por isso **nenhum ficheiro de produção foi alterado nesta fase**.

## 8. Total dos testes dos módulos afetados

Ambiente: `~/workspace/nlg-musa-venv/bin/pytest` (pytest 9.2.0, Python
3.12.3), `PYTHONPATH=src`, neste worktree, HEAD `bd987208`.

```
$ pytest tests/test_world_knowledge_round.py tests/test_world_knowledge_memory.py \
         tests/test_world_knowledge_failure_recovery.py tests/test_core_service.py \
         tests/test_musa_cross_experiment_memory.py tests/test_fase_g_validacao_integrada.py \
         tests/test_f317_migration_contamination.py tests/test_collective_memory_boundaries.py \
         tests/test_collective_memory_integrity.py tests/test_collective_memory_import_validation.py \
         tests/test_collective_chat.py tests/test_collective_discovery_two_source_validation.py \
         tests/test_collective_flags.py tests/test_collective_overlay.py \
         tests/test_musa_collective_sanitization.py tests/test_musa_collective_search_export.py \
         tests/test_episode_collective_queries.py tests/test_musa_snapshot_memory_boundary.py \
         tests/test_population_memory.py tests/test_population_memory_2_plus_x.py \
         tests/test_population_memory_orphans_and_merge.py tests/test_experience_deposit.py \
         tests/test_persistence_evolution_gaps.py -q
316 passed, 1 skipped in 18.25s
```

23 ficheiros: namespace, world_knowledge, core_service, collective memory,
cross-experiment memory, fase G, migração/contaminação, population memory,
experience deposit e evolução de persistência. **316 passed, 1 skipped
(D-5, por definição — ver §9), 0 failed.**

Verificação de sanidade da duração: o subconjunto dos 5 ficheiros das
fases D/E/F foi re-rodado isoladamente e deu **89 passed, 1 skipped em
15,72 s** (53 da Fase D + 29 da Fase E + 8 itens da Fase F, dos quais 7
passed + 1 skipped) — consistente com os totais registados nas fases
anteriores; a duração total menor que a das fases D/E reflete apenas
variação de carga da máquina, não omissão de testes (a contagem de
coletados confere: 29 testes em `test_core_service.py`).

A suíte completa é a Fase H — **não** rodada aqui.

## 9. Sincronização documental

Princípio aplicado em todas as alterações: **correção/adendo explícito e
datado, sem reescrever o histórico documental** — o texto original é
preservado e a correção é acrescentada.

### 9.1 Módulo 00-26 — anotado

`audit-notes/module-00-26-managed-world-knowledge-experiment-namespace.md`:
adicionada secção "Adendo — correção definitiva da F3.17 (2026-12-09,
Fase G)" no fim do ficheiro. Conteúdo: a alegação de "migração confiável
e restrita" foi rejeitada pela Fase B (a restrição não é verificada pelo
código — §6.2 da Fase B); o bypass foi removido na Fase C (commit
`3e32b162`); prevalece a regra sem exceção; o teste de regressão do
módulo foi invertido na Fase E; D5/D-1 resolvidas pelo fecho; a regra
oficial vive em `REGRAS_DO_PROJETO.md` §7.

### 9.2 MASTER-PLAN §568 — anotado

`audit-notes/MASTER-PLAN-consolidated-architecture-audit-2026-12-07.md`:
adicionado adendo datado logo após a "Etapa concluída" do módulo 0.26
(§568, o parágrafo do "opt-in restrito de adoção do legado"). Conteúdo:
o opt-in foi rejeitado e removido (Fase B §6.2; Fase C, commit
`3e32b162`); prevalece a regra sem exceção, registada em
`REGRAS_DO_PROJETO.md` §7; D5/D-1 resolvidas; teste de regressão
invertido na Fase E. O texto original do parágrafo é preservado.

### 9.3 Dossiê F3.17 — atualizado com o estado pós-correção

`docs/forense-12x12/f3-17-dossie/F3-17-DOSSIE.md`: adicionada secção
**§10 "Estado pós-correção — Fases C–G (2026-12-09)"** no fim do ficheiro
(após a §9 da Fase B). Conteúdo: correção aplicada (tabela C–F com
commits), provas de ausência de bypass re-executadas na Fase G, o que a
Fase G re-verificou (itens 23–28), o que foi delimitado (D-5 não testável;
contaminação comportamental delimitada a 1 geração curta num só regime;
contaminação histórica não provada; F2-13 continua PARCIAL; "Invariante 3"
sem definição; D5/D-1 resolvidas) e o total dos testes dos módulos
afetados (§10.4). As secções §1–§9 descrevem o estado anterior à correção
e são preservadas como registo histórico; a §10 é o estado actual.

### 9.4 Contratos de isolamento entre experimentos

Não existe documento dedicado de contrato de isolamento além do dossiê
(§1, contrato) e da regra oficial. O contrato vive agora em:

- **`REGRAS_DO_PROJETO.md` §7** ("Isolamento entre experimentos
  (namespace)", registado na Fase C) — verificado nesta fase contra o
  código: cada afirmação confere (regra sem exceção; banco carimbado só
  abre com o mesmo `experiment_id`; legado sem histórico pode ser
  carimbado; nenhuma exceção automática; a rejeição não destrói dados).
  **Nenhuma alteração necessária.**
- **Relatório da Fase B** (`fase-B-investigacao.md` §6.2, §8) — desenho
  da correção e matriz de comportamento; **sem alteração** (o desenho foi
  seguido exactamente).
- **`docs/forense-12x12/fase-G-validacao-integrada.md` §5**: o relatório
  histórico da validação integrada dizia "F3.17 — regressão aberta" e
  "F3.17 continua aberta" — verdadeiro na data daquela fase, falso agora.
  Adicionado adendo datado no início da §5 a esclarecer que esse era o
  estado pré-correção e que o bypass foi removido na Fase C; o texto
  original é preservado.

### 9.5 Verificação de contradições documentação ↔ código

Verificado que a documentação tocada nesta fase não contradiz o código:

- `REGRAS_DO_PROJETO.md` §7 ↔ `world_knowledge.py:207-218`,
  `core_service.py:981-984` — conforme (§9.4).
- Módulo 00-26 (com adendo) e MASTER-PLAN §568 (com adendo) ↔ código
  pós-Fase C — conforme; o texto original pré-correção fica explicitamente
  marcado como histórico pelo adendo.
- Dossiê §10 ↔ código e testes executados nesta fase — conforme.
- Módulos 00-05, 00-06 e 36 (regra sem exceção) ↔ código — conforme;
  nenhuma alteração necessária.

**Contradição restante registada como limitação:** as secções §1–§9 do
dossiê e os relatórios de consolidação de 2026-12-08
(`audit-notes/consolidation-2026-12-08/`) descrevem a F3.17 como regressão
aberta — são registos históricos datados do estado pré-correção e **não
foram reescritos** por decisão deliberada (preservar o histórico
documental); o estado actual é dado pelo adendo do §10 do dossiê e por
este relatório. Quem ler só as secções antigas sem o §10 pode concluir
erradamente que o bypass continua aberto.

## 10. Limitações restantes

1. **D-5 não testável** (herdado da Fase F): não existe migração explícita;
   o teste fica como `skipped` para que a lacuna apareça em cada execução
   da suíte.
2. **Contaminação comportamental delimitada** (herdado da Fase F): D-4
   compara 1 geração curta num só mapa e regime; gerações longas, outros
   mapas/fases, populações maiores, execuções ao vivo e decisão por chat
   não foram comparados contra controle.
3. **Contaminação histórica não provada** (herdado da Fase B): o fecho
   impede adoções futuras; não desfaz nem prova a ausência de adoções em
   runs anteriores — não há log do caminho.
4. **F2-13 continua PARCIAL** e **"Invariante 3" sem definição localizada**
   — o fecho da F3.17 não os fecha.
5. **Leitura sem identidade preservada** (política aditiva do módulo
   00-05): um operador com acesso ao arquivo pode ler o banco legado por
   SQLite; provado é que nenhum experimento novo o recebe como seu.
6. **Suíte completa não rodada** (Fase H): os resultados do §8 cobrem os
   23 ficheiros dos módulos afetados. É possível que outros ficheiros de
   teste dependam indirectamente do comportamento antigo — a Fase H dirá.
7. **Documentos históricos pré-correção** (§9.5): dossiê §1–§9 e relatórios
   de consolidação de 2026-12-08 descrevem a F3.17 como aberta; o estado
   actual está no §10 do dossiê e neste relatório.

## 11. Âmbito respeitado

- **Nenhum ficheiro de produção alterado.** `git diff --stat` desta fase:
  5 ficheiros — `audit-notes/module-00-26-managed-world-knowledge-experiment-namespace.md`,
  `audit-notes/MASTER-PLAN-consolidated-architecture-audit-2026-12-07.md`,
  `docs/forense-12x12/f3-17-dossie/F3-17-DOSSIE.md`,
  `docs/forense-12x12/fase-G-validacao-integrada.md` e este relatório
  (`docs/forense-12x12/f3-17-correcao/fase-G-regressao.md`).
- **Sem merge, sem alteração da main, sem reescrita de histórico.**
- Commit + push pelo procedimento de snapshot (ver Fase A §8); cartão de
  aprovação por push.

## 12. Conclusão

**A Fase G está implementada.** Itens 23–28 todos verificados com
evidência executada: PINNED substituído por teste permanente (1 passed);
create coberto por T4 + B.8–B.10 e resume por B.11–B.13 (9 passed no
conjunto); nenhum outro banco de memória tem exceção equivalente
(`allow_unscoped` não carimba legado com histórico); os 3 chamadores de
produção de `WorldKnowledgeMemory` continuam os mesmos, sem opção de
adoção; nenhuma assinatura pública, `**kwargs` ou variável de ambiente
oferece reativação oculta (B.15 passed). **316 passed, 1 skipped (D-5),
0 failed em 18,25 s** nos 23 ficheiros dos módulos afetados. A
documentação foi sincronizada por adendos datados sem reescrever o
histórico (módulo 00-26, MASTER-PLAN §568, dossiê §10, validação
integrada §5); o contrato de isolamento vive em `REGRAS_DO_PROJETO.md`
§7, verificado conforme o código. **A Fase H pode começar** (suíte
completa).
