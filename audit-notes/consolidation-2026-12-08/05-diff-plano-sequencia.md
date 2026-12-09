# Auditoria comparativa — Frente 5: inventário do diff, plano mestre e sequência de implementação

**Projeto:** NeuralLinkGame — https://github.com/Kyra2214/NeuralLinkGame
**Data:** 2026-12-08
**Frente:** 5 de 5 (inventário do diff main→correção, plano mestre, sequência)
**Natureza:** somente leitura. Nenhum arquivo do repositório foi alterado, nenhum commit, push, PR, merge ou banco de dados foi modificado. O clone `~/workspace/nlg-audit-compare` não teve a working tree alterada (permanece em `main`); todas as leituras da branch de correção foram feitas com `git show`, `git diff`, `git grep` e `git log` sobre refs remotas, e as contagens de testes foram medidas com `pytest --collect-only` em worktrees temporárias em `/tmp` (removidas ao final). Nenhuma suíte completa foi executada; nenhum experimento foi rodado.

## Bases verificadas (SHAs exatos)

| Base | SHA | Verificação |
|---|---|---|
| `main` | `962c421b2da03fb994c10b5ba52314ceb73327d3` | `git rev-parse origin/main`; HEAD do clone; "Corrige nascimentos escalonados que nunca viravam membros ativos (#23)", 2026-12-07 |
| Correção | `004c4e9ad8809b310c0f0f83f2809af37a9927cb` | `git rev-parse origin/fix/key-door-chat-stall-audit-2026-12-07`; "Restore complete audit master plan", 2026-12-08 |
| Auditoria anterior (só referência) | `eab446ea31574ce22ee745ffc1eb324f3de4fb23` | `origin/audit/independent-2026-12-08`; PR #24, aberta em 2026-12-08 |
| Merge-base main↔correção | `962c421b2da03fb994c10b5ba52314ceb73327d3` | `git merge-base` — a correção diverge exatamente do tip da main; nenhum commit compartilhado além da main |

**Método desta frente.** (1) Inventário quantitativo e qualitativo do diff com `git diff --numstat/--name-status` e `git log`; (2) leitura do MASTER-PLAN na branch de correção e dos 31 relatórios `module-00-*`; (3) verificação pontual no diff dos módulos mais consequentes (00-01, 00-19, 00-24, 00-12/00-13, 00-31) e dos arquivos que a primeira auditoria apontou como intocados; (4) coleta de testes medida por mim (`pytest --collect-only`, `PYTHONPATH=src`, nas worktrees `/tmp/nlg-main` e `/tmp/nlg-fix`). As contagens "N passed" por módulo são alegações dos próprios relatórios `module-00-*`/§10 do plano — não foram reexecutadas aqui; onde eu verifiquei algo diretamente, digo explicitamente "verificado por mim".

---

## 1. Inventário completo do diff main→correção

### 1.1 Números globais (verificados por mim)

| Medida | Valor |
|---|---|
| Commits à frente da main | **80** (53 em 2026-12-07, 27 em 2026-12-08) |
| Merges na branch | **0** |
| Arquivos alterados | **133** — 87 adicionados, 46 modificados, **0 removidos** |
| Linhas | **+11.354 / −162** |
| Arquivos novos em `src/` | **2** |
| Arquivos novos em `tests/` | **7** |
| Arquivos novos em `audit-notes/` | **78** |
| Arquivos alterados em `README.md`, `REGRAS_DO_PROJETO.md`, `docs/`, `CHANGELOG.md`, `pyproject.toml`, `android/` | **0** |

### 1.2 O diff é 73% documentação

| Categoria | Adições | Remoções | Arquivos | % das adições |
|---|---|---|---|---|
| `audit-notes/` | +8.325 | 0 | 78 | **73,3%** |
| `src/` | +1.484 | −145 | 30 | 13,1% |
| `tests/` | +1.545 | −17 | 25 | 13,6% |

Detalhamento de `audit-notes/` (+8.325 linhas): 44 relatórios de inspeção `audit-update-*` (+6.063), 31 relatórios de módulo `module-00-*` (+1.274), MASTER-PLAN (+631), `audit-final-cross-document-contract-consistency` (+140) e `universal-learning-interaction-regression-contract` (+217). Ou seja: **por cada linha de código de produção adicionada, foram adicionadas 5,6 linhas de documentação de auditoria** — e o código de produção, por sua vez, é 89% aditivo (só 145 linhas removidas em `src/`).

Consequência direta: o diff não é uma reescrita do sistema. É um sistema quase intacto (ver §1.4) com uma camada de contratos/validação acoplada por cima e um volume documental muito maior que o código que ele descreve. Isso por si só não é defeito — documentação de auditoria tem valor — mas determina o que a correção *pode* ter feito: nada que exigisse remover ou substituir comportamento existente foi feito, porque quase nada foi removido.

### 1.3 Arquivos adicionados (87)

**Documentação (78):** MASTER-PLAN; 44 `audit-update-*` (inspeções por domínio, sem alteração de código — ver §1.5); 31 `module-00-*` (relatórios da Fase 0); `audit-final-cross-document-contract-consistency-2026-12-07.md`; `universal-learning-interaction-regression-contract-2026-12-07.md`.

**Código de produção (2 — e só 2):**

| Arquivo | Linhas | Papel |
|---|---|---|
| `src/neural_link_game/domain/interface_contract.py` | +97 | `InterfaceContract`: identidade, versão, largura, semântica, unidade, normalização, parâmetros, classe de acesso; assinatura canônica |
| `src/neural_link_game/memory/experiment_namespace.py` | +67 | `ensure_experiment_namespace` / `validate_experiment_id`: marcador de namespace em SQLite |

Nenhum arquivo novo de cérebro, hipótese, planejamento, memória de trabalho, atenção, recompensa ou comunicação. Os dois únicos módulos novos são **infraestrutura de contrato** — um descreve interfaces, o outro carimba experimentos em bancos.

**Testes (7):** `test_cooperative_payload_contract.py`, `test_event_dispatch_failures.py`, `test_event_envelope.py` (+243 linhas, o maior arquivo de teste novo), `test_event_failure_journal.py`, `test_interface_contracts.py`, `test_snapshot_interface_contracts.py`, `test_world_knowledge_failure_recovery.py` (+236 linhas).

### 1.4 Arquivos modificados em `src/` (30) — e o que NÃO foi tocado

Maiores mudanças em `src/` (adições/remoções):

| Arquivo | +/− | Natureza da mudança |
|---|---|---|
| `memory/world_knowledge.py` | +300/−22 | Journal de operações multi-arquivo, `PartialCommitError`, namespace, classificação de acesso no canal coletivo, ampliação da denylist de B |
| `engine/events.py` | +174/−5 | `WorldEvent` com envelope universal + `AccessClass`, `DispatchFailure`, `retry_failed()`, journal em memória |
| `engine/episode.py` | +134/−6 | Propagação de `experiment_id`, `require_context`, proveniência de decisão/ação/replay, preservação de mensagens desconhecidas |
| `persistence/experience_repository.py` | +124/−9 | Validação de identidade/experimento na exportação/importação, validação estrutural de `record_json` |
| `domain/interface_contract.py` | +97/0 | Novo (ver §1.3) |
| `domain/individual_snapshot.py` | +87/−5 | Persistência de `InterfaceContract`s e proveniência no snapshot |
| `memory/experiment_namespace.py` | +67/0 | Novo (ver §1.3) |
| `engine/world.py` | +63/−7 | Classificação explícita de eventos, contexto canônico |
| `memory/experience_deposit.py` | +58/−3 | Namespace |
| `evolution/coordinator.py` | +45/−9 | Propagação de `experiment_id`, repositório episódico no fluxo gerenciado |
| `domain/sensors.py` | +41/−40 | Proibição de `GoalVectorSensor` (módulo 00-24) + `SensorDescriptor` com contrato semântico |
| `curriculum/skills.py` | +35/−4 | Comparação de assinaturas de contrato na transferência |
| `persistence/generation_checkpoint_repository.py` | +31/−1 | Identidade/proveniência de checkpoints |
| `memory/population_memory.py` | +30/−2 | Namespace |
| `persistence/individual_repository.py` | +27/−1 | Identidade/proveniência |
| `domain/body_profile.py` | +26/0 | Exportação de contratos |
| `engine/recording.py` | +25/−13 | Envelope no registro episódico |
| `service/core_service.py` | +21/−6 | Propagação de `experiment_id` às sessões |
| `memory/collective_memory.py` | +18/−2 | Namespace + `experiment_id` na exportação/importação |
| demais (11 arquivos, ≤14 linhas cada) | — | `cooperation/codec.py`, `cooperation/team.py`, `domain/individual.py`, `engine/carry.py`, `engine/objectives.py`, `engine/phase_loader.py`, `engine/physics.py`, `engine/scenario.py`, `evolution/breeding.py`, `evolution/population.py`, `examples/run_a_to_b_population.py` |

**Arquivos centrais com ZERO linhas alteradas (verificado por mim com `git diff --numstat`, resultado vazio):**

| Arquivo | O que ele governa — e portanto não mudou |
|---|---|
| `domain/brain.py` | O cérebro: MLP feedforward, dimensionalidade fixa, sem recorrência, sem plasticidade em vida |
| `domain/scoring.py` | Recompensas/penalidades: −50 de inatividade, +2 de descoberta, `apply_progress_feedback` latente |
| `evolution/exploration.py` | Pressão de exploração −10 com catch-up |
| `evolution/evaluation.py` | Avaliação/ranking (`score` continua o default) |
| `memory/decision.py` | `MemoryReplayPolicy` / `EpisodicReplayPolicy` — replay que substitui a ação neural |
| `memory/semantic_memory.py` | Agregado semântico sem escopo de fase/experimento (A18) |
| `memory/semantic_knowledge.py` | Segunda memória semântica; `hypothesize_tool_material()` continua o único vestígio de hipótese |
| `engine/individual_map.py` | Mapa individual herdado, incluindo a célula-objetivo de B |
| `engine/individual_planning.py` | `IndividualPlanner` (navegação por célula-alvo, distância de Manhattan) |
| `evolution/planning.py` | Segundo planejador |
| `persistence/backup.py` | Backup padrão continua sem `runs/`, `individuals/`, `brains/` |
| `persistence/prefab_repository.py` | Prefabs sem fsync; listagem que oculta corrupção |

Isto é o fato estrutural mais importante do inventário: **toda a camada que decide o que o agente aprende, como é recompensado, como explora, como planeja e como lembra está byte-idêntica à main.** O que mudou foi a camada que *cerca* esses comportamentos com identidade, classificação e observabilidade. Nenhuma das 1.484 linhas adicionadas em `src/` altera o algoritmo de decisão, de aprendizagem ou de recompensa — com exceção parcial de `sensors.py`, que *remove* uma capacidade (ver §3.4).

### 1.5 Os 44 `audit-update-*`: inspeção, não implementação

Os 44 relatórios (6.063 linhas, 53% do diff inteiro) são inspeções estáticas por domínio — curiosidade, atenção, cooperação, concorrência, escalabilidade, validade científica, etc. — produzidas **antes** dos módulos 00-x (commits `31b3d940` a `37bfa748`, todos em 2026-12-07, todos `docs(audit):`). Nenhum deles altera código ou teste; vários nomeiam subsistemas que não existem no código (atenção, memória de trabalho, compreensão de mensagem, experimentação autônoma) como *lacunas a tratar em fases futuras*. Eles são a matéria-prima do MASTER-PLAN, não a execução dele. Quem lê "80 commits de correção" e imagina 80 unidades de código está lendo errado: **~46 dos 80 commits são documentação** (44 inspeções + consolidação + consistência), e os 34 restantes são os módulos 00-x.

### 1.6 Testes: +98/−3, medido por mim

Coleta executada por mim em 2026-12-08 (`pytest --collect-only -q`, `PYTHONPATH=src`, worktrees `/tmp/nlg-main` e `/tmp/nlg-fix`, exit 0, 0 erros de coleta em ambas):

| Base | Testes coletados | Arquivos de teste |
|---|---|---|
| `main` | **2.247** | 168 |
| Correção | **2.342** | 175 (+7 arquivos novos) |
| Diferença | **+98 / −3** | — |

Os 3 testes removidos (verificado por `comm` sobre as listas de IDs) são exatamente as 3 permissões de orientação a B que o módulo 00-24 transformou em proibição:

- `tests/test_phase1_goal_leakage_regressions.py::test_goal_vector_can_only_be_restored_with_explicit_boolean_authorization`
- `tests/test_world_boundary_sensor.py::WorldBoundarySensorTests::test_goal_guidance_requires_explicit_phase_authorization`
- `tests/test_episode_memory_repository.py::test_import_rejects_incompatible_documents[{"kind": "individual_episodic_memory", "schema_version": 2, "episodes": []}]`

Os 98 adicionados concentram-se em 18 arquivos: `test_episode_memory_repository.py` (+22), `test_event_envelope.py` (+14, arquivo novo), `test_collective_memory_boundaries.py` (+14), `test_world_knowledge_failure_recovery.py` (+7, arquivo novo), `test_population_memory_2_plus_x.py` (+5), `test_cooperative_payload_contract.py` (+5, arquivo novo), `test_world_knowledge_round.py` (+4), `test_snapshot_interface_contracts.py` (+4, arquivo novo), `test_phase1_goal_leakage_regressions.py` (+4), `test_interface_contracts.py` (+4, arquivo novo), `test_core_service.py` (+3), e mais 8 arquivos com +1/+2 cada.

**Limites desta medição:** coleta, não execução. Não executei a suíte completa em nenhuma das duas branches; os "N passed" por módulo (§2) são alegações dos relatórios, não medições minhas. Não há evidência, neste diff, de execução verde completa sobre o HEAD da correção — os relatórios citam suítes crescentes (2.278 → 2.342 passed) sem log de CI anexado, e a CI do repositório não roda no clone.

### 1.7 Histórico da branch de correção: atomizado, sem merge, sem PR

- **80 commits, 0 merges**, todos em 2026-12-07 (53) e 2026-12-08 (27). Primeiro commit do intervalo: `31b3d940` ("docs(audit): define universal learning and interaction regression contract"); último: `004c4e9a` ("Restore complete audit master plan").
- **Autores:** duas identidades, mesma pessoa — `Alexandre <xandelsw@gmail.com>` (47 commits) e `Kyra2214 <219906698+Kyra2214@users.noreply.github.com>` (33 commits). Nenhum outro autor; nenhum revisor identificável nas mensagens.
- **Granularidade:** 48 dos 80 commits tocam **exatamente 1 arquivo**; os maiores commits do intervalo têm 748 linhas (4 arquivos), 620 (1 arquivo — a criação do MASTER-PLAN), 368, 355 e 329 linhas. O padrão é "um documento por commit" nas inspeções e "um módulo por commit" na Fase 0 — rastreável, mas atomizado ao ponto de nenhuma unidade de trabalho ser revisável como um todo (cada módulo 00-x reescreve o MASTER-PLAN inteiro junto com seu código — ver §1.8).
- **Sem PR, sem referência de revisão:** nenhuma das 80 mensagens cita PR, issue ou revisão; `git log --merges` vazio; o §10 do plano registra "CI: não iniciado. PR/merge: não iniciado" no estágio 00-08 e nunca atualiza esse campo depois. **Em relação à main, nada mudou neste aspecto** — a main também acumula merges diretos sem PR e squash sem referência — mas a branch de correção *reproduz* o padrão que a primeira auditoria apontou como risco, em vez de corrigi-lo: o trabalho mais importante do projeto continua fora da main, sem porta de entrada definida.
- **A branch `-v2` continua divergente e sem precedência resolvida:** `origin/fix/key-door-chat-stall-audit-2026-12-07-v2` está em `57903402` (5 commits, correção real de key-door em `phase_validation.py`). Verifiquei que **nenhum arquivo de `phase_validation` aparece no diff main→correção** — a correção key-door de fato não está na branch de correção, e a branch de correção não está na `-v2`. Fundir só uma perde a outra; nada no diff ou no plano resolve isso. (A branch `audit/independent-2026-12-08`, PR #24, adiciona uma terceira linha divergente ao mesmo repositório.)

### 1.8 O incidente do MASTER-PLAN: truncamento e restauração (verificado por mim)

- Commit `74f9aeed` ("Audit durable EventBus failure journal", 2026-12-08 11:54 UTC): 4 arquivos, **MASTER-PLAN +5/−614** — de 620 para 11 linhas. No mesmo commit entraram o módulo 00-31 (`module-00-31-event-failure-journal.md`, +33), `engine/events.py` (+46) e `test_event_failure_journal.py` (+50).
- Commit seguinte, `004c4e9a` ("Restore complete audit master plan", 28 segundos depois na mesma sessão de trabalho, ~2 minutos antes do início da primeira auditoria): restaura o plano com **631 linhas** (11 a mais que as 620 originais — o conteúdo do módulo 00-31 foi incorporado na restauração).
- **Mecanismo verificado:** 34 dos 80 commits tocam o MASTER-PLAN (`git log -- <plano> | wc -l` = 34). Cada módulo 00-x reescreve o arquivo inteiro (append do seu §10 + reescrita completa), em vez de anexar um delta. Qualquer commit intermediário que gere o arquivo a partir de um estado parcial — exatamente o que aconteceu em `74f9aeed` — destrói o plano; a restauração dependeu de o autor perceber a perda em menos de um minuto. Não há, no diff, nenhum mecanismo introduzido depois do incidente para impedir a recorrência (o plano continua sendo reescrito inteiro; nenhum commit após `004c4e9a` altera o formato de atualização; o plano continua ausente da main, onde um truncamento idêntico nem seria detectado por comparação).
- **Causa:** não determinável pelo histórico (o commit não explica a geração parcial). O fato registrável é o mecanismo + a ausência de proteção posterior, não a intenção.
- **Agravante documental:** o cabeçalho do plano (§1, linhas 1–26) continua afirmando "Nenhuma correção de produção ou teste foi iniciada" e "Este documento não autoriza nem executa alterações de código", enquanto o §10 documenta 31 módulos com código de produção alterado. E o bloco de estado do §10 está congelado no estágio do módulo 00-08 ("suíte completa 2.281 passed", "CI: não iniciado. PR/merge: não iniciado", base `a5a8bca1` — base que **não é ancestral da main**, só existe na branch), embora o §10 continue até o módulo 00-31 (suíte alegada 2.342). O plano, como documento, não foi revisado depois que virou diário de execução.

---

## 2. Módulos 00-01 a 00-31 da Fase 0: o que cada um realmente implementa

Tabela consolidada. "Alegado" = §10 do MASTER-PLAN e o relatório `module-00-*` correspondente (com o "passed" alegado). "Verificação" = primeira auditoria (§4.2) + minhas verificações pontuais neste diff (arquivos alterados pelo commit do módulo, leitura do diff relevante). Onde digo "confirmado no escopo alegado", significa: o código faz o que o relatório diz, dentro dos limites que o próprio relatório admite.

| Módulo | Alegação (passed alegado) | Verificação |
|---|---|---|
| 00-01 Barreira de B na memória coletiva | Amplia allowlist de aliases de B (34 passed) | **Parcial.** Verificado por mim: commit `e2283cc7` adiciona ~19 aliases a `_COLLECTIVE_PRIVATE_KEYS` em `memory/world_knowledge.py:47-51` (`goal_vector`, `goal_distance`, `bearing`, `destination`, `distance_to_goal`, …). Mas a sanitização continua sendo **denylist por nome** (`_sanitize_collective_payload`, normalização por `casefold` + troca de `-`/espaço por `_`): qualquer apelido novo (`alvo`, `destino`, `heading_to`, `goal-position` com outro separador) passa. A política positiva por classe de acesso, prometida para o módulo 0.2, nunca chegou como padrão universal (ver §3.2). A sonda da primeira auditoria (`goal_distance`/`bearing`) hoje seria bloqueada — o que prova a ampliação, não o fechamento. |
| 00-02 Envelope universal de evento | `WorldEvent` com identidade, ator/alvo, decisão/ação, consequência, proveniência, versão, classificação (22 passed) | **Parcial.** Contrato puro confirmado no diff de `engine/events.py` (+174/−5: `AccessClass`, `WorldEvent.to_dict/from_dict`, validação em `__post_init__`). Propagação automática a produtores/episódios/memórias não concluída — o próprio §10 admite. Default do dataclass continua `AccessClass.PUBLIC` (`events.py`, campo `access_class`); a remoção do default silencioso só veio no 00-25 e só no modo gerenciado. |
| 00-03 Identidade de episódio no fluxo real | `World` + `EpisodeRunner` propagam `episode_id` (21 passed) | **Parcial.** Confirmado no diff de `episode.py`/`world.py`; `experiment_id`, ator/alvo, decisão/ação e persistência ficaram pendentes (fechados parcialmente nos módulos seguintes). |
| 00-04 Persistência do envelope | `EpisodeRecorder` grava envelope completo via `to_dict()` (53 passed) | **Implementado, sem validação suficiente** para origem completa (ator/alvo/decisão/ação). |
| 00-05 Namespace e isolamento de memória | `PopulationMemoryManager` persiste `experiment_id` (171 passed) | **Parcial.** Construtores diretos de memórias ainda dependem de caminhos distintos; identidade não propagada universalmente aos registros. |
| 00-06 Namespace na fronteira coletiva | `WorldKnowledgeMemory` valida `experiment_id`, persiste `access_class` (207 passed) | **Parcial.** `CollectiveMemory`/`CollectiveExperienceDeposit` só foram fechados no 00-07. |
| 00-07 Namespace direto em `CollectiveMemory` | Validação de namespace no SQLite, rejeição de divergência (55 passed; suíte 2.278) | **Confirmado no escopo alegado.** Diff de `collective_memory.py` (+18/−2) mostra `validate_experiment_id`, `ensure_experiment_namespace` e rejeição de import com namespace divergente. |
| 00-08 Propagação de identidade na origem | `World.emit_event`, `EpisodeRunner`, IDs sequenciais (62 passed; suíte 2.281) | **Confirmado no escopo alegado.** Diff de `episode.py` mostra `_decision_sequence`/`_action_sequence` e correlação decisão↔ação só para a mesma tupla devolvida por `decide()`. |
| 00-09 Semântica e versionamento | `SensorDescriptor`/`InterfaceContract` (127 passed) | **Confirmado no escopo alegado.** `interface_contract.py` novo (+97) e `sensors.py` com `semantic_version`, `unit`, `normalization`, `parameters`, `access_class` (verificado por mim). **Mas:** legados sem contratos são aceitos como fallback explícito — a compatibilidade, não a exigência, é o default. |
| 00-10 Recuperação do despacho de eventos | `EventBus`, `DispatchFailure`, `retry_failed()` (25 passed) | **Parcial.** Journal **em memória** (`self._failures: list` em `events.py:116`, verificado por mim); `retry_failed()` existe mas **não tem nenhum chamador em produção** (`git grep retry_failed` em `src/` só retorna a definição). Um handler com defeito agora não aborta o despacho restante — avanço real — mas a falha some no reinício se ninguém persistir o journal. |
| 00-11 Recuperação de flush/close da memória coletiva | Retenção de batch quando flush falha (36 passed; suíte 2.290) | **Parcial.** Sem atomicidade distribuída entre bancos principal/chat. |
| 00-12 Observabilidade de commit parcial | `PartialCommitError` (37 passed) | **Parcial.** Torna o parcial **explícito**, não o resolve. Verificado por mim: `PartialCommitError` não tem nenhum handler/chamador em produção — só o seu próprio teste (`test_world_knowledge_failure_recovery.py:115`) afirma que ele é levantado. Nenhuma reconciliação automática existe. |
| 00-13 Journal de operação e recuperação idempotente | Tabela `world_knowledge_operations`, `operation_status()` (38 passed) | **Parcial.** Journal existe por arquivo (principal e chat separadamente); sem atomicidade distribuída nem retry automático de operação ambígua. `operation_id` reutilizado é recusado — o que evita replay silencioso, mas também transforma uma retomada legítima em erro observável sem caminho de reconciliação. |
| 00-14 Recuperação do arquivamento em depósito separado | (53 passed) | **Confirmado no escopo alegado.** |
| 00-15 Correlação operação↔cursor | (14 passed) | **Confirmado no escopo alegado.** |
| 00-16 Observabilidade de tipos desconhecidos | Mensagens desconhecidas preservadas em `_unhandled_collective_messages` (58 passed) | **Confirmado no recebimento; confirma a lacuna da Fase 2.** O próprio §10 admite: `transition-evidence` continua sendo convertido direto em memória individual sem ciclo de aceitação (ver §3.3). |
| 00-17 Revalidação do portão — Fase 0 aberta | Gate review, 4 lacunas, nenhum código alterado | **Confirmado como revisão.** Lacunas: (1) snapshot sem namespace/proveniência vinculantes; (2) contexto universal opcional em produtores legados; (3) barreira de B ainda é autorização genérica, não política vinculante; (4) registros heterogêneos sem envelope universal. |
| 00-18 Identidade/proveniência de snapshots/checkpoints | `IndividualSnapshot` com `experiment_id`/namespace/proveniência (47 passed) | **Parcial.** Não fecha política vinculante anti-B nem contexto obrigatório em produtores. Legados aceitos com `allow_legacy=True`. |
| 00-19 Modo normativo de contexto | `EventBus(require_context=True)` (14 passed) | **Implementado, sem validação suficiente como barreira global.** Verificado por mim: o default de `EventBus.__init__` continua `require_context=False` (`events.py:111`); só `EpisodeRunner` liga o modo estrito, e só quando recebe `experiment_id` (`episode.py:156`). `World()` standalone, scripts, CLIs e qualquer outro produtor continuam no modo permissivo. A barreira normativa é opt-in por construção, não default. |
| 00-20 Propagação do contexto canônico aos episódios gerenciados | (42 passed) | **Confirmado no fluxo gerenciado principal**; produtores/tabelas heterogêneos pendentes. |
| 00-21 Identidade por registro na memória episódica | Schema 2 (71 passed) | **Parcial.** Uso standalone sem identidade continua possível. |
| 00-22 Repositório episódico no fluxo gerenciado | Integração de 2 gerações reais (74 passed) | **Confirmado no escopo alegado.** Corrige inclusive o defeito da primeira auditoria de episódios não persistidos no serviço (`CoreService` agora injeta o repositório). |
| 00-23 Reavaliação integrada do portão — Fase 0 aberta | 5 lacunas restantes; baterias 72/115/109/51/26 passed | **Confirmado como revisão.** Lacunas: (1) autorização genérica ainda podia conduzir sensores de B; (2) default PUBLIC + envelopes importados sem validação universal; (3) `WorldKnowledgeMemory` do `CoreService` sem `experiment_id` + exportação episódica sem validação; (4) contratos semânticos fora de snapshots + mensagens cooperativas sem versão; (5) limites de classificação multi-arquivo, recuperação durável do `EventBus`, retomada após lifecycle ilegível. |
| 00-24 Barreira vinculante de B — `GoalVectorSensor` | `allow_goal_guidance=true` rejeitado; leitura direta proibida (75 passed) | **Confirmado nos caminhos testados — verificado por mim no diff.** `GoalVectorSensor.read()` e `nearest_target()` agora levantam `ValueError` ("GoalVectorSensor é proibido"); `build_sensors_from_config()` rejeita `allow_goal_guidance=true` e não-booleano; `_goal_guidance_authorization()` em `phase_loader.py` rejeita `true` e retorna sempre `False`. É o módulo mais consequente da Fase 0 — e **não está na main**. Ressalva: a proibição é por exceção explosiva, não por remoção do tipo (ver §4.3). |
| 00-25 Classificação explícita nos eventos de `World` | Default PUBLIC removido no modo gerenciado (88 passed) | **Confirmado no produtor `World` gerenciado.** 36/36 chamadas internas auditadas com classificação explícita. Eventos de bootstrap pré-contexto sem reescrita retroativa; consumidores downstream não aplicam classes uniformemente. |
| 00-26 Namespace da memória coletiva gerenciada | `CoreService` vincula `WorldKnowledgeMemory` ao `experiment_id` (39 passed) | **Confirmado no escopo alegado** — com um opt-in de adoção de legado restrito (banco único, identidade explícita). |
| 00-27 Validação de identidade na exportação episódica | `_validate_loaded_experiment()` por linha (89 passed) | **Confirmado no escopo alegado.** |
| 00-28 Validação estrutural do `record_json` | JSON estrito, schema v1, conflito de identidade = erro (85 passed) | **Parcial.** Não valida semanticamente cada evento/ação; não altera `save_episode()`; legados sem `kind` permanecem opacos. |
| 00-29 Contratos semânticos em snapshots | `IndividualSnapshot` persiste `InterfaceContract`s; restauração compara assinatura (68 passed) | **Confirmado no escopo alegado.** Snapshots sem contratos aceitos como legado explícito. |
| 00-30 Contrato semântico do payload cooperativo | `TeamMessage.payload_contract` (84 passed) | **Parcial.** Não fecha o envelope universal de todas as mensagens; o codec continua empacotando números — agora com versão e semântica declaradas, não com significado. |
| 00-31 Journal recuperável de falhas do `EventBus` | `failures_snapshot()` / `restore_failures_snapshot()` (23 passed; suíte alegada 2.342) | **Parcial.** Verificado por mim: o journal é a lista em memória do 00-10 com serialização manual; **sem persistência automática, sem atomicidade distribuída, sem retry automático** — "o chamador deve armazenar o journal", e nenhum chamador em `src/` o faz. É o commit que truncou o MASTER-PLAN (§1.8). |

### 2.1 Balanço da Fase 0 (contagem própria)

- **Confirmados no escopo alegado:** 00-07, 00-08, 00-09, 00-14, 00-15, 00-20, 00-22, 00-24, 00-25, 00-26, 00-27, 00-29 — **12 de 31** (e 00-24/00-25/00-26/00-27/00-29 são os que fecham lacunas nomeadas pelo portão 00-23).
- **Parciais ou sem validação suficiente:** 00-01, 00-02, 00-03, 00-04, 00-05, 00-06, 00-10, 00-11, 00-12, 00-13, 00-18, 00-19, 00-21, 00-28, 00-30, 00-31 — **16 de 31**.
- **Revisões de portão (sem código):** 00-17, 00-23 — **2 de 31**.
- O trabalho é real, incremental e bem documentado, com regressões focadas por unidade. Mas a distribuição importa: **mais da metade dos módulos é parcial por admissão do próprio plano**, e os parciais concentram-se exatamente nos itens 2 e 5 da Fase 0 (envelope universal e integridade transacional) — os dois itens que são pré-requisito de todas as fases seguintes.

### 2.2 O portão da Fase 0: ABERTO — e sem terceira revalidação

- **Portão (§5 do plano):** "nenhuma API genérica pode violar regra normativa; todo dado tem identidade, classificação e versão; tipo desconhecido não desaparece silenciosamente." É uma propriedade universal, não um teste — e **não existe arquivo de teste de portão** no diff (`git grep` por `phase0.*gate`/`phase_0_gate` em `tests/` e `src/` retorna vazio, verificado por mim). O portão é verificado por relatórios humanos (00-17, 00-23), não por execução.
- **Duas revalidações, ambas "portão aberto":** 00-17 (4 lacunas) e 00-23 (5 lacunas). Entre elas, 6 módulos; **depois da 00-23, mais 8 módulos foram implementados (00-24 a 00-31) sem nenhuma nova revalidação registrada** — e os módulos 00-24 a 00-31 fecham nominalmente 4 das 5 lacunas da 00-23 (a 5ª — recuperação durável do `EventBus` e retomada após lifecycle ilegível — foi tratada só parcialmente pelo 00-31, e a retomada após lifecycle ilegível não foi tratada: nenhum arquivo de lifecycle aparece no diff).
- **Estado consolidado congelado:** o bloco de estado do §10 parou no módulo 00-08. Quem lê só o §10 não sabe que existem 23 módulos depois dele.
- **Conclusão desta frente:** a Fase 0 não fecha por critério interno do próprio plano, e o plano não define o que fecharia o portão após os módulos 00-24–00-31. Uma fase com 31 unidades, 2 revisões que a mantêm aberta e 8 unidades pós-revisão sem revalidação não é uma fase em andamento — é um programa sem critério de saída operacional. A divisão proposta pela primeira auditoria (0a fechável com portão executável em teste; 0b para versionamento/migração) continua sem implementação.

---

## 3. Fases 1–7: nenhuma unidade registrada

Verificação por mim: em `audit-notes/` na branch de correção, os únicos arquivos `module-*` são `module-01.md`…`module-12.md` (a segunda auditoria independente de 2026-12-06 — somente leitura, nenhum corrigiu código) e `module-00-01`…`module-00-31` (Fase 0). **Não existe nenhum `module-01-*` de implementação, nenhum diretório de fase 1–7, nenhum commit com mensagem de fase 1–7.** O MASTER-PLAN §5 descreve as fases 1–7 apenas como proposta; o §10 registra somente Fase 0.

| Fase do plano | Unidades implementadas | Evidência |
|---|---|---|
| Fase 0 — Contratos fundamentais | 31 módulos (00-01–00-31) + 2 revisões de portão | §10 do plano; diff |
| Fase 1 — Percepção, decisão e interação | **0** | Nenhum módulo, nenhum commit; `brain.py`, `decision.py`, `individual_planning.py` intocados |
| Fase 2 — Experiência, memória e comunicação | **0** | Nenhum ciclo de aceitação; `transition-evidence` continua incorporado direto (admitido no 00-16); `semantic_memory.py` intocado |
| Fase 3 — Aprendizagem, hipótese e transferência | **0** | Nenhuma hipótese, plasticidade ou transferência comportamental; `brain.py`, `scoring.py`, `semantic_knowledge.py` intocados |
| Fase 4 — Autonomia, agenda e planejamento | **0** | A14–A16 sem tratamento; `exploration.py`, `scoring.py` intocados |
| Fase 5 — Ambientes abertos e cooperação | **0** | Só o contrato de payload (00-30); nenhum modelo de mensagem, nenhum fallback genérico |
| Fase 6 — Atomicidade, recuperação e interface | **0 como fase** (itens antecipados parcialmente dentro da Fase 0: 00-11–00-15, 00-31) | Sem atomicidade distribuída; sem injeção de falhas; `backup.py`, `prefab_repository.py` intocados |
| Fase 7 — Validação científica, escala e Android | **0** | Nenhum teste multi-seed automático, nenhum teste em aparelho; `android/` intocado no diff |

Isto confirma a avaliação da primeira auditoria e a agrava num ponto: **o plano está sendo executado como se a Fase 0 fosse o projeto inteiro.** 80 commits, 100% do esforço de implementação, concentram-se numa fase que o próprio plano define como preliminar — e a fase preliminar não fecha. Não há sequer um esboço executável das fases seguintes, nem um marco que diga "Fase 0 encerrada, Fase 1 iniciada".

---

## 4. O plano mestre está sendo executado na ordem certa?

### 4.1 O que foi seguido

A ordem interna da Fase 0 seguiu, em linhas gerais, a sequência do §5: segredo de B (00-01) → envelope (00-02) → identidade (00-03/00-04) → namespace (00-05–00-07) → origem (00-08) → semântica (00-09) → falhas/recuperação (00-10–00-15) → tipos desconhecidos (00-16) → revisão de portão (00-17) → snapshots (00-18) → modo normativo (00-19) → propagação (00-20–00-22) → reavaliação (00-23) → fechamento das lacunas do portão (00-24–00-31). O ciclo "implementar → revalidar → implementar a lacuna" funcionou duas vezes e é um mérito de processo: as revisões 00-17 e 00-23 encontraram lacunas reais (inclusive lacunas novas, como o default PUBLIC) em vez de carimbar aprovação.

### 4.2 Onde a ordem falha — três violações, uma delas interna ao próprio plano

1. **A Fase 0 não fecha e continua absorvendo trabalho que pertence a fases posteriores — sem decisão explícita.** Os módulos 00-24–00-31 são, na prática, uma segunda Fase 0 executada depois que a primeira foi declarada aberta duas vezes. O plano não prevê "Fase 0, parte 2"; prevê encerrar ou revalidar. O resultado é expansão de escopo sem revalidação: 8 módulos após a última revisão de portão.
2. **Atomicidade antes da memória — violada na prática, apesar de antecipada no papel.** O plano põe "política de falhas observáveis e integridade transacional" como item 5 da Fase 0, mas a implementação transacional de verdade na Fase 6. A correção antecipou *observabilidade* (00-12: `PartialCommitError`; 00-13: journal por arquivo) para dentro da Fase 0, mas não *atomicidade*: não existe commit/rollback entre arquivos, não existe reconciliação automática, e o journal de falhas do `EventBus` é volátil. A memória coletiva continua sendo construída sobre persistência sem protocolo transacional — exatamente a inversão que a primeira auditoria apontou — agora com a diferença de que a falha é visível em vez de silenciosa. Visibilidade não é atomicidade.
3. **Validação no fim — mantida.** A Fase 7 continua sendo a fase final, e o backlog de validação (§8) continua sendo texto: nenhum teste multi-seed, nenhum controle (sem memória / com memória / com herança / mutação / acaso), nenhum teste de transferência comportamental foi adicionado no diff. Os 98 testes novos são todos de contrato/persistência/regressão de invariante — necessários, mas incapazes de dizer se algo foi *aprendido*. A ordem de testes do §8 (invariantes → persistência → integração → executor real → memória multi-geração → causalidade/transferência → cooperação/falhas → escala → UI) foi seguida até o item 3 e parada aí: não há teste de integração ponta a ponta percepção → decisão neural real → ação → consequência → memória → nova decisão em loop fechado com cérebro não-scriptado (a primeira auditoria já registrava essa ausência; o diff não a preenche).

### 4.3 Dependências violadas ou invertidas (evidência no diff)

| Dependência (plano §5) | Estado real |
|---|---|
| Fase 2 depende de atomicidade (Fase 6 / item 5 da Fase 0) | Memória coletiva com namespace e classificação, mas sem transação entre arquivos; ciclo de aceitação da Fase 2 teria de ser retrofitado sobre ingestão que incorpora por padrão |
| Fase 1 depende dos contratos de sensor (Fase 0, item 4) | Contratos existem como metadado (`InterfaceContract`), mas o cérebro continua interpretando observação por posição; `sensor_layout()` só descreve |
| Fase 3 depende de plasticidade em vida (não está em nenhuma fase) | `brain.py` intocado; nenhuma fase cria o substrato |
| Fase 5 depende de modelo de mensagem (Fase 2) | `TeamMessage.payload_contract` versiona um vetor numérico; não há modelo de mensagem |
| Fase 6 (injeção de falhas) depende de falhas observáveis | Falhas observáveis em memória; injeção de falhas não existe em nenhuma fase executada |

### 4.4 Rastreabilidade do plano: o plano não cita a própria matéria-prima

Verificado por mim: o MASTER-PLAN contém **0 ocorrências** de `module-01`, `module-02` ou `audit-update` (grep sobre o arquivo na branch de correção). Ele afirma consolidar "as auditorias existentes" e nunca cita os módulos 01–12 nem os 44 `audit-update-*` — justamente os documentos que produziram os achados A14–A39 que a Fase 0 deveria endereçar. Consequência prática, verificável no diff: achados sem dono nominal no plano continuam sem tratamento (ver §5).

---

## 5. Lacunas do plano: o que a primeira auditoria apontou e o plano não cobre

### 5.1 Achados A14–A39 e DOC sem tratamento — e o diff confirma a ausência

| Achado (primeira auditoria) | Tratamento no plano / na branch | Evidência no diff |
|---|---|---|
| A14–A16 (pressão punindo exploração válida; −51 D9+inatividade) | Nenhum; tema da Fase 4, não iniciada | `evolution/exploration.py` e `domain/scoring.py`: 0 linhas alteradas |
| A18 (agregado semântico sem escopo) | Nenhum | `memory/semantic_memory.py`: 0 linhas |
| A19 (mensagem vira hipótese sem aceite) | Adiado deliberadamente para a Fase 2 (00-16 admite) | `transition-evidence` continua incorporado direto |
| A21–A23 (penalidades fora dos eventos, deltas incompatíveis, −30 por etiqueta) | Nenhum | `domain/scoring.py`: 0 linhas |
| A24–A27 (ranking `score` default, empate por ordem de entrada, A→B com chave própria, recompensa tardia) | Decisões de política não tomadas | `evolution/evaluation.py`: 0 linhas; `score` continua default |
| A30–A32 (validação de snapshots/checkpoints) | Parcial (identidade/semântica, módulos 00-18/00-29) | Casos de validação de valores não tratados |
| A33 (artefatos parciais após exceção no executor A→B) | Nenhum | Nenhum arquivo do executor alterado além de 8 linhas em `run_a_to_b_population.py` (propagação de namespace) |
| A35 (metadata `"false"`) | Corrigido na main e testado; não citado em nenhum módulo 00 | Causa-raiz (`bool("false")==True`) nunca nomeada no plano |
| A36 (`ranking_mode=stable` perdido no resume) | Código existe, sem teste de round-trip | Nenhum teste novo de checkpoint cobre o round-trip |
| M2-01 (obstáculo rotacionado deslocado) | Fora do escopo da Fase 0; nenhuma fase posterior o lista | `engine/physics.py`: +9/−0 (só classificação de eventos, não geometria) |
| DOC-01–05 (contradições documentais) | Nenhum — e o plano reproduz o padrão | `README.md`/`docs/STATUS.md`: 0 linhas no diff; continuam afirmando 662 testes e `continue-on-error: true` para o JUnit |

### 5.2 Problemas estruturais que o plano não contempla como itens (primeira auditoria §6, confirmados intocados)

- **Plasticidade em vida:** nenhuma fase introduz recorrência, plasticidade, atenção ou memória de trabalho. `brain.py` intocado.
- **Saúde numérica do cérebro:** mutação gaussiana sem bound, sem monitor de norma/saturação. Não é item de nenhuma fase.
- **Deriva/esquecimento da memória:** aceite não durável (sets em memória perdidos no reinício); recusa semântica sem registro. Não tratado.
- **Escalabilidade/concorrência:** `limit=10_000` em `read_collective_messages`, lock global no `CoreService`, sem CAS por experimento. Nenhuma fase define limites.
- **Backup e fsync:** `backup.py` e `prefab_repository.py` intocados; `runs/` continua fora do backup padrão.
- **Android como fronteira de informação:** endpoints de trajetória/observação/ativação sem distinção indivíduo/pesquisador; `android/` intocado no diff; Fase 7 não iniciada.
- **Duplicação:** memória semântica ×2, coletiva ×3, planejamento ×2, objetivos ×2 — nenhuma fase prevê consolidação; a correção *adiciona* um terceiro mecanismo de namespace (`experiment_namespace.py`) sobre o isolamento por diretório existente, em vez de unificar.
- **Episódios no serviço:** corrigido pelo 00-22 (único item desta lista com tratamento).
- **Reinterpretação silenciosa de checkpoint / `action_schema` string livre:** intocados.

---

## 6. Novos problemas introduzidos pela correção

Estes problemas não existiam na main — ou existiam em forma mais fraca — e foram criados pelo próprio trabalho de correção. São distintos de "problemas pendentes": são regressões de desenho e de processo.

### 6.1 [NOVO] Proibição por exceção explosiva em vez de remoção do tipo

O módulo 00-24 não remove `GoalVectorSensor`: ele mantém a classe, o descritor e a rota de configuração, e faz `read()` e `nearest_target()` levantarem `ValueError`. Qualquer snapshot legado, fase antiga ou código de terceiros que instancie o sensor agora **falha em runtime com exceção**, em vez de falhar na validação de configuração ou degradar com segurança. A proibição é real nos caminhos testados, mas o mecanismo escolhido (exceção no caminho quente de leitura sensorial) transforma um erro de configuração em falha de execução — e mantém o tipo proibido como parte pública da API de sensores. A alternativa arquitetural (remover o sensor e o tipo `goal_vector` do vocabulário de configuração) não foi tomada.

### 6.2 [NOVO] Modo normativo opt-in com legados em toda parte: dois sistemas, não um

A correção cria um modo estrito (`require_context=True`, `AccessClass` explícita, namespace validado) que **não é o default em nenhum ponto de entrada**: `EventBus.__init__` default `require_context=False`; `World()` standalone mantém fallback PUBLIC; snapshots, checkpoints, exportações e importações aceitam legados com `allow_legacy=True` — flag que aparece em **5 arquivos de `src/`** (`world_knowledge.py`, `experience_repository.py`, `generation_checkpoint_repository.py`, `individual_repository.py`, `core_service.py`). O resultado é um sistema de duas classes: o fluxo gerenciado com `experiment_id` é normativo; todo o resto (scripts, CLIs, uso direto de construtores, bancos antigos) continua permissivo por default. Cada `allow_legacy=True` é uma decisão de compatibilidade legítima isoladamente — e, em conjunto, uma superfície de bypass permanente que nenhum teste de portão cobre, porque o portão não existe como teste (§2.2).

### 6.3 [NOVO] Observabilidade sem durabilidade: o journal que ninguém persiste

Módulos 00-10/00-31 criam `DispatchFailure`, `failures_snapshot()` e `restore_failures_snapshot()` — mas o journal vive numa lista em memória do `EventBus`, `retry_failed()` não tem chamador em produção, e nenhum código em `src/` chama `failures_snapshot()` para persistir. O mesmo padrão se repete no 00-12/00-13: `PartialCommitError` é levantado e observado, mas nenhum handler existe; `operation_status()` permite consultar o estado, mas nenhuma reconciliação automática existe. A correção troca **falha silenciosa por falha visível sem recuperação** — um avanço de diagnóstico, mas que pode ser lido (e foi lido, nos relatórios, como "recuperação") como se a falha estivesse tratada. A distinção entre "observável" e "recuperado" está escrita nos próprios relatórios dos módulos; está apagada nos resumos de suíte ("2.342 passed").

### 6.4 [NOVO] Denylist maior, falsa sensação de fechamento

O módulo 00-01 amplia a lista de chaves privadas com 19 aliases — e o relatório do módulo admite que a política positiva ficou pendente. Mas o *efeito prático* da correção é que a suíte agora tem 34 testes parametrizados passando sobre a lista ampliada, o que cria evidência de "B protegido" para uma propriedade que continua sendo "B protegido contra os nomes que conhecemos". A primeira auditoria provou por sonda que a lista fica atrás de um apelido novo; a correção adiciona apelidos à lista sem mudar o mecanismo. O risco novo é de processo: cada alias adicionado aumenta a confiança sem aumentar a garantia.

### 6.5 [NOVO] O plano como ponto único de falha — agravado, não corrigido

O incidente `74f9aeed` (§1.8) aconteceu *durante* a execução do plano e o plano não ganhou nenhuma proteção depois dele: continua reescrito inteiro a cada módulo (34 commits), continua ausente da main, continua com cabeçalho contraditório e estado congelado no 00-08. Pior: a correção adicionou **mais um motivo para o plano existir só na branch** — 31 módulos de Fase 0 que só fazem sentido com o plano ao lado — sem criar o merge, o versionamento ou o congelamento de escopo que o protegeriam. O risco de governança apontado pela primeira auditoria como "o maior risco de cronograma" aumentou em magnitude (mais trabalho fora da main) sem nenhuma mitigação.

### 6.6 [NOVO] Complexidade de namespace em três camadas

Antes da correção, o isolamento era por diretório/gerenciador. Depois, há (a) isolamento por diretório, (b) marcador de namespace persistido no SQLite (`experiment_namespace.py`), e (c) `experiment_id` propagado por construtores e validado em import/export. As três camadas precisam concordar; a camada (b) tem um opt-in de adoção de legado (00-26) que escreve o marcador num banco antigo — ou seja, o marcador, que deveria ser a prova de pertencimento, pode ser acrescentado retroativamente por decisão do serviço. Isso não é defeito comprovado de vazamento — é acoplamento novo: mais um mecanismo para manter, mais um caminho de bypass para auditar, e nenhuma fase prevê a unificação dos três.

### 6.7 [NOVO] Replay com proveniência, sem mudança de mecanismo

O diff de `episode.py` adiciona `_track_selected_action(..., source="collective-memory"/"episodic-memory")` e `decision_id`/`action_id` ao redor do replay — mas `MemoryReplayPolicy`/`EpisodicReplayPolicy` (`memory/decision.py`) têm **0 linhas alteradas** e a arquitetura de substituição permanece: a memória ainda pode devolver a ação em vez da ação neural, agora com um rótulo de proveniência. A primeira auditoria pediu "memória como entrada, nunca como substituição"; a correção entregou "substituição com proveniência". É um avanço de auditabilidade, não de arquitetura — e, como o replay coletivo continua inerte por contradição interna (sanitização remove `state`/`action` que a política exige), a proveniência marca um caminho que na prática não executa.

---

## 7. Pergunta central: a arquitetura está evoluindo para um motor de inteligência geral ou só ganhando camadas de proteção sobre um solver A→B?

**Resposta desta frente, com base no diff real: só ganhando camadas de proteção sobre o solver A→B — e camadas boas, mas camadas.**

A evidência é aritmética e está no §1:

1. **O que um motor geral precisaria ganhar — e não ganhou:** recorrência/plasticidade no cérebro (0 linhas em `brain.py`); sinal de aprendizagem que não seja o score do avaliador (0 linhas em `scoring.py`/`evaluation.py`); ciclo de hipótese (0 arquivos novos, 1 vestígio de função intacto); planejamento que não seja célula-alvo (0 linhas nos dois planejadores); memória como entrada (0 linhas em `decision.py`); modelo de mensagem (0 arquivos novos; `TeamMessage` ganhou um campo de contrato, não significado); latente fixo cérebro–mundo (os contratos descrevem a interface existente, não a estabilizam — legados sem contrato continuam aceitos).
2. **O que ganhou:** identidade, classificação, namespace, journal, observabilidade de falha parcial e uma proibição vinculante de B — tudo na categoria "integridade do sistema atual", nada na categoria "nova capacidade cognitiva". Os 2 únicos arquivos novos de `src/` são um descritor de contrato e um carimbo de namespace.
3. **O padrão das mudanças é uniformemente aditivo e defensivo:** 87 adições, 0 remoções, 145 linhas removidas em `src/` contra 1.484 adicionadas — e das removidas, 40 são a desativação do `GoalVectorSensor`. Um projeto que evolui em capacidade remove comportamento antigo e o substitui; este diff quase só adiciona guardas ao redor do comportamento antigo.
4. **A própria sequência de execução confirma:** 100% do esforço em Fase 0 (contratos), 0% nas fases que criariam capacidade (1–5), e a Fase 0 não fecha. Se a Fase 0 fosse um trampolim, veríamos ao menos o início da Fase 1; vemos, em vez disso, a Fase 0 se expandindo (8 módulos após a última revisão de portão).

**Qualificação necessária:** as camadas de proteção são trabalho real e, em vários pontos, o trabalho certo — a proibição de `GoalVectorSensor` (00-24) fecha a rota autorizada de B de forma vinculante; o namespace por experimento (00-05–00-07, 00-26) e a validação de exportação (00-27/00-28) são barreiras genuínas; a observabilidade de commit parcial e de tipos desconhecidos elimina duas classes de falha silenciosa. Um solver A→B íntegro é um pré-requisito de um motor geral, não um desvio. O erro seria confundir o pré-requisito com o objetivo: **nada neste diff move o sistema de "executor que se move numa grade com replay tabular" para "agente que formula hipóteses, aprende em vida e transfere conhecimento"** — e o plano, como executado, não tem nenhum item agendado que o faça, porque os itens que o fariam (plasticidade, hipótese, latente fixo, sinal intrínseco) não estão em nenhuma das 8 fases como mecanismos, apenas como nomes de domínio nos relatórios de inspeção.

Em uma frase: **o diff prova integridade crescente sobre a mesma arquitetura; não prova — nem tenta provar — evolução em direção a um motor de inteligência geral.**

---

## 8. Avaliação do plano mestre (como documento e como programa)

### 8.1 O que o plano acerta — preservado pela execução

- Princípios inegociáveis (§2) corretos e citados como referência pelos módulos; níveis de evidência (§2.4) e a distinção receber/aceitar/compreender/usar orientaram de fato as decisões de escopo (o 00-16 adia o ciclo de aceitação para a Fase 2 em vez de improvisá-lo).
- Contratos (§4) como inventário: o §4 é o melhor material do projeto e foi executado com fidelidade — envelope, namespace, semântica versionada e observabilidade existem agora como código, não só como texto.
- Honestidade sobre limites (§9): a auditoria estática, a ausência de prova de vazamento no fluxo padrão e o caráter de proposta da ordem são admitidos no próprio plano — e as revisões de portão 00-17/00-23 praticam essa honestidade ao manter o portão aberto.
- O ciclo implementar→revalidar→corrigir a lacuna funcionou duas vezes.

### 8.2 O que o plano erra — e a execução confirmou

| Falha do plano | Confirmação na execução |
|---|---|
| Não rastreável até os achados (0 citações a módulos 01–12 e `audit-update-*`) | Achados sem dono nominal (A14–A16, A18, A21–A27, A33, M2-01, DOC-01–05) continuam sem tratamento (§5.1) |
| Cabeçalho contradiz o corpo; estado congelado no 00-08 | Verificado: §1 afirma "nenhuma correção iniciada"; bloco de estado parado em 2.281 passed |
| Sem plano de merge | 80 commits fora da main; "PR/merge: não iniciado" desde o 00-08; `-v2` sem precedência; agora há uma terceira branch divergente (PR #24) |
| Critérios de conclusão não operacionais; portão da Fase 0 é propriedade universal | Nenhum teste de portão existe; portão verificado por relatório humano duas vezes |
| Duas numerações colidem (módulos 01–12 vs. 00-01–00-31; 25 fases do produto vs. 8 do plano) | Nenhuma renomeação feita; o §10 admite "o plano não define numeração formal 0.7" |
| Base fora da main (`a5a8bca1` não é ancestral da main) | Verificado: merge-base é `962c421b`; a base declarada só existe na branch |
| Sem governança do próprio plano | Incidente `74f9aeed` sem mitigação posterior; 34 reescritas integrais do arquivo |
| Ordem errada como execução (Fase 6 tardia, Fase 7 como etapa final) | Confirmado: atomicidade só como observabilidade; validação como trilha inexistente; 0 testes de transferência comportamental adicionados |
| Não cobre os problemas de capacidade (plasticidade, saúde do cérebro, deriva de memória, escala, Android como fronteira) | Confirmado pelo diff: arquivos correspondentes com 0 linhas alteradas (§1.4, §5.2) |

### 8.3 Veredito sobre o plano

Como **diagnóstico e inventário de contratos**: bom, e a execução prova que é executável nessa função — 31 módulos entregues, 12 confirmados no escopo alegado, 2 revisões honestas de portão. Como **programa de execução para um motor de inteligência geral**: inadequado no formato atual, pelos motivos do §3 da primeira auditoria, todos confirmados por este diff — e agravado por um defeito novo que só a execução revelou: **o plano, executado literalmente, produz um programa que não termina** (Fase 0 com 31 unidades e portão aberto, 8 unidades após a última revisão, sem critério de saída). O plano precisa ser dividido (0a fechável com portão executável), ter a atomicidade mínima antecipada, a validação dissolvida em trilha contínua — e precisa ganhar os itens de capacidade que hoje só existem como nomes nos relatórios de inspeção.

---

## 9. Recomendações objetivas para o próximo passo (ordem proposta)

1. **Congelar a Fase 0 por decisão explícita (imediato, governança).** Ou encerrar 0a com um teste de portão executável (um arquivo, poucos testes nomeando cada contrato fundamental), ou declarar por escrito que a Fase 0 continua aberta e qual é o próximo portão. Sem isso, o próximo módulo 00-32 será apenas mais um.
2. **Escrever o teste de portão da Fase 0 (P1, testes).** Snapshot preserva namespace/proveniência; produtor genérico sem contexto é recusado; B não é entregável por nenhuma API (incluindo snapshot restaurado); registro heterogêneo tem identidade. Hoje o portão é um relatório — é por isso que ele não fecha.
3. **Decidir o destino das três branches antes de qualquer nova fase (imediato, governança).** Mergear ou rejeitar explicitamente a branch de correção (80 commits) **e** a `-v2` (5 commits, correção key-door real) **e** a `audit/independent-2026-12-08` (PR #24), resolvendo precedência. Fundir só uma perde as outras duas.
4. **Proteger o MASTER-PLAN contra perda (P1, processo).** Versionar o plano, parar de reescrevê-lo inteiro a cada módulo (anexar deltas), espelhá-lo na main ou descartá-lo explicitamente, corrigir o cabeçalho (§1) e o bloco de estado (§10, parado no 00-08). O incidente `74f9aeed` deve gerar uma regra, não só uma restauração.
5. **Trocar denylist por política positiva (P0, arquitetura).** Classificar todo campo/evento/mensagem por classe de acesso e rejeitar o desconhecido por padrão — a começar pelo `_sanitize_collective_payload`, que continua por nomes. Sem isso, cada novo alias é um novo teste passando sobre a mesma garantia fraca.
6. **Tornar o modo normativo o default (P1, arquitetura).** `require_context=True` por padrão no `EventBus`; eliminar ou inventariar cada `allow_legacy=True` (5 arquivos) com data de expiração. Um sistema de duas classes não é uma barreira.
7. **Dar recuperação real às falhas observáveis (P1, código).** Persistir o journal do `EventBus` (ou remover a pretensão de "journal recuperável" do título do 00-31); dar um handler a `PartialCommitError` com reconciliação — ou documentar que a política é "falhar visivelmente e abortar", sem chamar isso de recuperação.
8. **Atualizar README/STATUS (P1, documentação).** 2.247 testes coletados na main `962c421b` (2.342 na correção), JUnit bloqueante desde `7f7570bf`, ausência de execução verde completa sobre o HEAD. O diff de 0 linhas nesses arquivos é, por si, um achado.
9. **Abrir o trabalho de capacidade em paralelo (P2, arquitetura — fora do plano atual).** Latente fixo cérebro–mundo, plasticidade em vida, sinal de aprendizagem externo-binário, memória como entrada. Com critérios próprios, antes de declarar que o projeto caminha para um motor geral. Sem isso, a próxima fase continuará sendo proteção.
10. **Não iniciar a Fase 1 antes de fechar 0a e decidir o merge.** Construir percepção/decisão sobre uma Fase 0 aberta, fora da main e sem portão executável é construir o segundo andar antes da fundação — a mesma inversão que a Fase 2 já comete em relação à atomicidade.

---

## 10. Classificação dos achados da primeira auditoria pertinentes a esta frente

(Refere-se aos achados de plano/sequência/inventário da primeira auditoria; a classificação completa dos demais achados — vazamento de B, testes, arquitetura — é das frentes 3, 4 e 1/2. Legenda: RESOLVIDO / PARCIAL / PENDENTE / REGRESSÃO / NÃO COMPROVADO.)

| Achado da primeira auditoria | Classificação | Justificativa (evidência nesta frente) |
|---|---|---|
| "Nada da auditoria de 2026-12-07 está na main" | **PENDENTE** | Diff main→correção existe só na branch; 0 arquivos de `README`/`docs` citam o plano; nenhum merge |
| "Fase 0 não fecha após 31 módulos" | **PENDENTE** | Portão aberto após 00-17 e 00-23; 8 módulos após a última revisão sem revalidação; sem teste de portão |
| "Plano sem plano de merge" | **PENDENTE** | 80 commits, 0 merges, "PR/merge: não iniciado"; `-v2` sem precedência; terceira branch (PR #24) agora existe |
| "Cabeçalho do plano contradiz o corpo; estado congelado no 00-08" | **PENDENTE** | Verificado no arquivo atual: §1 inalterado, bloco de estado parado no 00-08 |
| "MASTER-PLAN quase perdido (74f9aeed)" | **REGRESSÃO** (de processo) | O incidente ocorreu durante a execução; nenhuma proteção posterior foi introduzida; 34 reescritas integrais continuam |
| "Critérios globais não operacionais; portão da Fase 0 é propriedade universal" | **PENDENTE** | Nenhum teste de portão no diff; portão verificado por relatório humano |
| "Plano não cita módulos 01–12 nem audit-update-*" | **PENDENTE** | Verificado: 0 ocorrências no MASTER-PLAN atual |
| "Base declarada a5a8bca1 não é ancestral da main" | **PENDENTE** | Merge-base verificado: `962c421b`; base declarada só existe na branch |
| "Fase 6 tardia; Fase 7 como etapa final" | **PENDENTE** | Atomicidade só como observabilidade; 0 testes de transferência comportamental; validação não virou trilha |
| "Fases 1–7 sem unidade registrada" | **PENDENTE** | Verificado: 0 módulos/commits de fases 1–7 |
| "Testes: 2.247 na main, 2.342 alegados na branch" | **RESOLVIDO** (como medição) | Coleta medida por mim: 2.247 e 2.342; +98/−3 com os 3 removidos identificados nominalmente |
| "Módulo 00-24 é o mais importante e não está na main" | **PENDENTE** (quanto à main) / **RESOLVIDO** (quanto à branch) | Proibição verificada no diff da branch; main intocada |
| "Ordem proposta: dividir Fase 0, antecipar atomicidade, dissolver Fase 7" | **PENDENTE** | Nenhuma das três mudanças foi implementada; a execução seguiu o plano literal |

---

## Apêndice A — Inventário de commits (resumo)

- Intervalo: `31b3d940` … `004c4e9a` (80 commits, 2026-12-07 a 2026-12-08), merge-base `962c421b`.
- Por tipo (classificação própria por mensagem): ~46 commits `docs(audit):` (44 inspeções + consolidação + consistência); 31 commits de módulos 00-x (código + teste + relatório); 2 revisões de portão (00-17, 00-23); 1 restauração (`004c4e9a`).
- Por autor: Alexandre (47), Kyra2214 (33) — mesma pessoa, duas identidades.
- Maiores commits: 748 linhas (4 arquivos), 620 (MASTER-PLAN, 1 arquivo), 368, 355, 329 linhas. 48 commits de 1 arquivo.
- Commits-chave verificados nesta frente: `37bfa748` (consolidação do plano), `e2283cc7` (aliases de B), `fe36589e` (envelope universal), `0f26d943` (barreira vinculante de B), `74f9aeed` (truncamento do plano), `004c4e9a` (restauração), `638c4236` ("keep phase 0 gate open after integrated audit"), `03acdd63` (repositório episódico gerenciado).

## Apêndice B — Evidências por arquivo/comando (índice)

- SHAs e merge-base: `git rev-parse origin/main origin/fix/key-door-chat-stall-audit-2026-12-07 origin/audit/independent-2026-12-08`; `git merge-base origin/main origin/fix/...`.
- Diff global: `git diff --stat/--numstat/--name-status origin/main...origin/fix/key-door-chat-stall-audit-2026-12-07` (133 arquivos, +11.354/−162; audit-notes +8.325, src +1.484/−145, tests +1.545/−17; 0 remoções).
- Arquivos intocados: `git diff --numstat` vazio para `domain/brain.py`, `domain/scoring.py`, `evolution/exploration.py`, `evolution/evaluation.py`, `memory/decision.py`, `memory/semantic_memory.py`, `memory/semantic_knowledge.py`, `engine/individual_map.py`, `engine/individual_planning.py`, `evolution/planning.py`, `persistence/backup.py`, `persistence/prefab_repository.py`.
- Proibição de B: diff de `domain/sensors.py` (+41/−40) e `engine/phase_loader.py` (+4/−2); `GoalVectorSensor.read()`/`nearest_target()` levantam `ValueError`.
- Denylist: `git show e2283cc7`; `_COLLECTIVE_PRIVATE_KEYS` em `memory/world_knowledge.py:39-52` (correção).
- Modo normativo opt-in: `git grep require_context` (default `False`, `events.py:111`; só `episode.py:156` liga); `git grep allow_legacy` (5 arquivos em `src/`).
- Journal volátil: `git grep failures_snapshot|retry_failed|PartialCommitError` (sem chamador em produção; só testes).
- Portão: `git grep phase0.*gate` em `tests/`/`src/` (vazio); `module-00-17` (4 lacunas) e `module-00-23` (5 lacunas) via `git show`.
- Incidente do plano: `git show --stat 74f9aeed` (+5/−614 no plano); `git log -- <plano>` = 34 commits.
- Rastreabilidade: `grep -c "module-01|module-02|audit-update"` no MASTER-PLAN = 0.
- Testes: `pytest --collect-only -q` com `PYTHONPATH=src` em worktrees `/tmp/nlg-main` (2.247, exit 0) e `/tmp/nlg-fix` (2.342, exit 0); `comm` sobre as listas de IDs (+98/−3, removidos identificados nominalmente em §1.6).
- `-v2`: `git rev-parse origin/fix/key-door-chat-stall-audit-2026-12-07-v2` = `57903402`; `phase_validation` ausente do diff main→correção.
- Documentos da primeira auditoria reutilizados: `~/workspace/auditoria-neurallinkgame-2026-12-08/RELATORIO-FINAL-AUDITORIA-INDEPENDENTE.md` (§§1–4, 6, 8–10) e frentes `01-plano-e-modulos.md`, `02-branches-e-diff.md`, `05-arquitetura-e-riscos.md`.

## Apêndice C — Limites desta frente

- A suíte completa **não** foi executada (apenas `pytest --collect-only` nas duas branches); as classificações baseiam-se na leitura dos diffs e nos registros de execução dos próprios módulos. Contagens "N passed" por módulo são alegações dos documentos, salvo onde indicado como medido por coleta.
- As verificações por módulo (§2) cobrem todos os 31 módulos quanto a alegação/escopo, com verificação direta no diff para os módulos 00-01, 00-02, 00-07, 00-08, 00-09, 00-10, 00-12, 00-13, 00-16, 00-17, 00-19, 00-23, 00-24, 00-25, 00-26, 00-27, 00-28, 00-29, 00-30 e 00-31; para os demais, a verificação apoia-se na primeira auditoria (§4.2) e na leitura do §10 do plano.
- A causa do truncamento do MASTER-PLAN em `74f9aeed` não pode ser determinada pelo histórico — registra-se o mecanismo e a ausência de proteção posterior.
- Não foi verificado se existem PRs abertos para as branches key-door (só pelo GitHub, fora do clone); a branch `audit/independent-2026-12-08` tem o PR #24, aberto em 2026-12-08.
- O clone `~/workspace/nlg-audit-compare` não foi modificado; as worktrees temporárias `/tmp/nlg-main` e `/tmp/nlg-fix` foram removidas ao final.
