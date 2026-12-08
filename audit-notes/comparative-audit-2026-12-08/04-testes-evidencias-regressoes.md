# Auditoria comparativa — Frente 4. Testes, evidências e regressões

**Repositório:** `Kyra2214/NeuralLinkGame` — https://github.com/Kyra2214/NeuralLinkGame
**Data:** 2026-12-08
**Fatia:** evidência e testes, comparando `main` vs branch de correção (somente leitura)

## 0. Referências exatas analisadas

| Branch | SHA | Descrição |
|---|---|---|
| `main` (`origin/main`) | `962c421b2da03fb994c10b5ba52314ceb73327d3` | "Corrige nascimentos escalonados que nunca viravam membros ativos (#23)", 2026-12-07 |
| correção (`origin/fix/key-door-chat-stall-audit-2026-12-07`) | `004c4e9ad8809b310c0f0f83f2809af37a9927cb` | "Restore complete audit master plan", 2026-12-08; 80 commits à frente da main |
| auditoria anterior (`origin/audit/independent-2026-12-08`) | `eab446ea31574ce22ee745ffc1eb324f3de4fb23` | só referência; não analisada aqui como código |

**Diff main→correção:** 133 arquivos, +11.354/−162 linhas. Desse total, `tests/`: 25 arquivos alterados (7 adicionados, 0 removidos, 18 modificados), +1.545/−17 linhas; `src/`: 30 arquivos alterados, +1.484/−145 linhas.

## 1. Método e limites — ler antes de usar os números

- O clone em `~/workspace/nlg-audit-compare` **não foi modificado**: `git status` limpo ao final (só `__pycache__` gerado pelas execuções nos clones de `/tmp`, fora dele). Nenhum checkout foi feito nele; as branches foram lidas via `git show` / `git diff` / `git log`.
- Execução em **dois clones locais separados** em `/tmp/nlg-cmp-main` (detached em `962c421b`) e `/tmp/nlg-cmp-fix` (detached em `004c4e9a`), ambos com `git status` limpo ao final. Venv em `/tmp/nlg-cmp-venv` (Python 3.12.3, pytest 9.2.0, só `pytest` instalado — nenhuma dependência do projeto além do próprio `PYTHONPATH=src`).
- **Diferente da primeira auditoria, a suíte completa FOI executada nas duas branches** (ver §3). Isso foi possível porque a tarefa desta frente autoriza execução seletiva de testes seguros e não destrutivos, e a suíte usa `tmp_path` / SQLite temporários: nenhum banco de experimento, histórico ou artefato persistente foi tocado. Tempo total: ~2 min por branch.
- "Coletado" ≠ "passou": as contagens de coleta (§2) foram confirmadas por execução (§3). Onde digo "comprovado", refiro-me a teste **executado por mim nesta frente**, não a número citado em documento.
- **O que NÃO foi feito:** nenhuma execução Android/Kotlin/JUnit; nenhum benchmark multi-seed; nenhum teste de estresse/injeção de falha; nenhum experimento de aprendizagem. A suíte Python é o escopo desta frente.

## 2. Contagem de testes coletados (`pytest --collect-only`)

| Medida | main | correção | Δ |
|---|---|---|---|
| Arquivos `.py` em `tests/` | 169 | 176 | +7 |
| Testes coletados | **2.247** | **2.342** | **+95** |
| Testes adicionados (ids) | — | 98 | — |
| Testes removidos (ids) | — | 3 | — |
| Erros de coleta | 0 | 0 | 0 |

Reproduz exatamente os números da primeira auditoria (2.247 / 2.342, +98/−3). Os números alegados nos documentos continuam desatualizados na branch de correção: `README.md:37` e `docs/STATUS.md:5` ainda citam "662 testes e 14 subtests" no commit `ad11534` (2026-12-05) — **nenhum arquivo em `docs/`, `.github/`, `README.md` ou `CHANGELOG.md` foi alterado no diff main→correção** (0 linhas de diff nesses caminhos).

### 2.1 Os 3 testes removidos — todos intencionais, nenhum é perda de cobertura

| Teste removido | Por quê (verificado) |
|---|---|
| `test_phase1_goal_leakage_regressions.py::test_goal_vector_can_only_be_restored_with_explicit_boolean_authorization` | **Substituído por 4 testes que afirmam o contrário** (ver §4.1): o caminho autorizado de B foi fechado; o teste antigo afirmava que a restauração com `allow_goal_guidance=True` funcionava. Manter o teste seria contradizer a correção. |
| `test_world_boundary_sensor.py::WorldBoundarySensorTests::test_goal_guidance_requires_explicit_phase_authorization` | Mesmo motivo; substituído por `test_goal_guidance_is_rejected_even_with_explicit_authorization` no mesmo arquivo. |
| `test_episode_memory_repository.py::test_import_rejects_incompatible_documents[{"kind": "individual_episodic_memory", "schema_version": 2, ...}]` | **Caso parametrizado substituído, não removido:** `schema_version: 2` deixou de ser "incompatível" e passou a ser o formato novo válido (`assert schema_version == 2` no teste de exportação); o caso incompatível correspondente passou a ser `schema_version: 3`. A cobertura do cenário "versão incompatível é rejeitada" continua existindo, com o número atualizado. |

### 2.2 Os 98 testes adicionados, por arquivo

| Arquivo | + | O que cobre (resumo; detalhe no §4) |
|---|---|---|
| `tests/test_episode_memory_repository.py` | 22 | Identidade de episódio/experimento vinculada na exportação/importação; envelopes internos malformados rejeitados atomicamente |
| `tests/test_event_envelope.py` (novo) | 14 | Envelope universal de evento: identidade, classificação explícita, contexto, rejeição de tipo desconhecido sem perda silenciosa |
| `tests/test_collective_memory_boundaries.py` | 14 | Remoção recursiva de 14 apelidos semânticos de B em mensagens coletivas (`goal_distance`, `bearing` etc.) |
| `tests/test_world_knowledge_failure_recovery.py` (novo) | 7 | Falha de flush/close/commit preserva lote pendente para retry; journal de operação multi-arquivo |
| `tests/test_population_memory_2_plus_x.py` | 5 | Namespace de experimento em memória coletiva/depósito; histórico legado não pode ser marcado retroativamente |
| `tests/test_cooperative_payload_contract.py` (novo) | 5 | Contrato versionado de payload cooperativo; rejeição de contrato diferente antes de decodificar; legado explícito |
| `tests/test_world_knowledge_round.py` | 4 | Namespace de conhecimento aplicado na reabertura; adoção explícita de histórico legado; classe de acesso persistida no chat |
| `tests/test_snapshot_interface_contracts.py` (novo) | 4 | Snapshot persiste contratos de sensor/ação; rejeita mudança de versão/identidade e mesma forma com semântica diferente |
| `tests/test_phase1_goal_leakage_regressions.py` | 4 | Fechamento total de B (ver §4.1) |
| `tests/test_interface_contracts.py` (novo) | 4 | Contratos versionados de sensor/ação; rejeita prefixo igual com semântica diferente |
| `tests/test_core_service.py` | 3 | Coordenador gerenciado rejeita repositório sem identidade; experimento preservado em run/resume |
| `tests/test_persistence_evolution_gaps.py` | 2 | Checkpoint e repositório individual vinculados a experimento/proveniência |
| `tests/test_event_failure_journal.py` (novo) | 2 | Journal de falhas do EventBus: round-trip e retry após correção do handler |
| `tests/test_event_dispatch_failures.py` (novo) | 2 | Handler que falha é isolado e registrado; retry só reentrega as falhas |
| `tests/test_collective_memory_import_validation.py` | 2 | Export/import preserva e impõe namespace; legado sem namespace não entra em experimento marcado |
| `tests/test_world_boundary_sensor.py` | 1 | Orientação a B rejeitada mesmo com autorização explícita |
| `tests/test_interactions_scenario_sensors_physics.py` | 1 | Eventos de zona-objetivo classificados como segredo de missão |
| `tests/test_episode_collective_queries.py` | 1 | Replay de memória coletiva não é atribuído à decisão neural |
| `tests/test_collective_chat.py` | 1 | Tipo de mensagem recebida desconhecido é observável sem aceite automático |

**Concentração:** 89 dos 98 testes novos (91%) estão em 6 temas — identidade/namespace de experimento (39), envelope de evento (14), apelidos de B no chat (14), contratos de interface/snapshot/payload (13) e recuperação de falhas (9). Nenhum teste novo toca planejamento, penalidades, hipóteses, generalização, transferência, ranking, replay como substituto de decisão (além do 1 teste de atribuição) ou aprendizagem.

### 2.3 Arquivos de teste relevantes que NÃO mudaram (contagem idêntica main = correção)

| Arquivo | Testes | Tema do achado anterior sem nenhum teste novo |
|---|---|---|
| `test_semantic_knowledge.py` | 10 | A18 — agregado semântico sem escopo de fase/experimento (`SemanticMemory.signature()` arredonda para 1 casa; `query()` recupera só por hash) |
| `test_phase2_exploration_penalties_semantic.py` | 4 | Módulo 4 — pressão sobre exploração válida, sobreposição D9/−50, microdeslocamento anti-inatividade |
| `test_generalization_evaluation.py` | 3 | Critério 11 — generalização (estrutural) |
| `test_skill_transfer_matrix.py` | 1 | Critério 11 — transferência (estrutural) |
| `test_curriculum_generalization_detector.py` | 4 | Critério 11 — detector de overfitting (estrutural) |
| `test_atomic_publish.py` | 3 | Publicação atômica |
| `test_run_recovery.py` | 4 | Recuperação de execução |
| `test_evolution_benchmark.py` | 3 | Benchmark multi-seed (escala mínima) |
| `test_stable_ranking.py` | 9 | A36 — `ranking_mode=stable` perdido no checkpoint (código persiste, mas sem teste de round-trip) |
| `test_individual_planning.py` / `test_contextual_planning.py` | 13 / 10 | Regra dos 10 passos; planos declarados |
| `test_memory_sensor_integration.py` | 6 | Memória como entrada, não ação prescrita |
| `test_integration_consolidation.py` | 13 | Integração do ciclo 2+X |
| `test_episode_replay.py` | 43 | Replay de episódios |

## 3. Execução da suíte completa — as duas branches estão verdes

Comandos (executados por mim, nesta frente):

```bash
cd /tmp/nlg-cmp-main && PYTHONPATH=src /tmp/nlg-cmp-venv/bin/python -m pytest tests -q -p no:cacheprovider
cd /tmp/nlg-cmp-fix  && PYTHONPATH=src /tmp/nlg-cmp-venv/bin/python -m pytest tests -q -p no:cacheprovider
```

| Branch | Resultado | Duração |
|---|---|---|
| main (`962c421b`) | **2.247 passed, 33 subtests passed** — exit 0 | 117,23 s |
| correção (`004c4e9a`) | **2.342 passed, 33 subtests passed** — exit 0 | 126,97 s |

- **0 falhas, 0 erros, 0 testes pulados, 0 xfail, 0 warnings** em ambas as execuções. Não há marcadores `skip`/`xfail` em nenhum teste das duas branches.
- **Os 2.244 testes comuns às duas branches passam nas duas.** Nenhum teste que existia na main mudou de resultado na branch de correção.
- **Isto é evidência nova em relação à primeira auditoria**, que não executou a suíte completa e registrou apenas que "não existe evidência de execução completa verde sobre a main `962c421b`". Agora existe — produzida por esta frente, fora do repositório (logs em `/tmp/run-main.log` e `/tmp/run-fix.log`).
- **"33 subtests" é real e estável nas duas branches.** A dúvida da primeira auditoria ("14 subtests" congelado, só 5 ocorrências de `subTest`) resolve-se assim: os 5 pontos de `subTest` no código (`test_ray_sensor_geometry.py`, `test_execution_budget.py`, `test_episode_time_limit.py`, `test_chat_and_inherited_memory.py`) rodam em loops que totalizam 33 subtests em tempo de execução. O número "19 subtests" que aparece nos módulos 00-05/00-06 refere-se a **baterias focadas**, não à suíte completa — não é contradição, é diferença de escopo (ver §7).
- **Limite:** verde da suíte Python não é verde de CI (Kotlin/JUnit e APK não foram executados aqui) e não prova aprendizagem, generalização ou transferência — a própria `docs/STATUS.md:13` admite isso, e nada no diff muda esse fato.

## 4. Evidência por tema: o que os testes novos realmente provam

### 4.1 Fechamento de B — comprovado por execução, com sonda reproduzida

**Mudança de código:** `GoalVectorSensor.read()` e `nearest_target()` agora levantam `ValueError("GoalVectorSensor é proibido…")` em vez de devolver o vetor (`src/neural_link_game/domain/sensors.py`, diff main→correção); `IndividualSnapshot.from_dict()` e `build_sensors_from_config()` rejeitam `goal_vector` e `proximity(goal)` mesmo com `allow_goal_guidance=True`; `PhaseLoader` rejeita metadata `allow_goal_guidance=True`. Commits: `0f26d943` ("fix: enforce binding secret goal sensor policy", 2026-12-08) e `e2283cc7` ("fix(memory): harden collective goal secrecy aliases", 2026-12-07).

**Testes novos (executados, todos passam na correção):**

| Teste | O que prova |
|---|---|
| `test_goal_vector_cannot_be_restored_even_with_explicit_authorization` | Snapshot com `goal_vector` não é restaurado nem com `allow_goal_guidance=True` |
| `test_goal_vector_direct_read_and_target_query_are_fail_closed` | `read()` e `nearest_target()` diretos levantam erro |
| `test_phase_metadata_true_cannot_authorize_goal_guidance` | Metadata `allow_goal_guidance=True` na fase é rejeitada no load |
| `test_goal_proximity_is_rejected_in_sensor_configuration_and_snapshot` | `proximity` com alvo `goal` é rejeitado em config e em snapshot |
| `test_goal_guidance_is_rejected_even_with_explicit_authorization` (`test_world_boundary_sensor.py`) | Mesma barreira no sensor de fronteira do mundo |

**Sonda de sanitização — reproduzida por mim nas duas branches** (script em `/tmp/probe_alias.py`, `WorldKnowledgeMemory.publish_message` → `read_messages`, mesmo payload da sonda da primeira auditoria: `{"goal_distance": 5, "bearing": 1.2, "destination": {"x": 3, "y": 4}}` aninhado):

| Branch | Leitura de volta |
|---|---|
| main | `{'lesson': 'door-opened', 'nested': {'bearing': 1.2, 'destination': {}, 'goal_distance': 5}, 'result': 'positive'}` — **o vazamento por apelidos se reproduz exatamente como na primeira auditoria** |
| correção | `{'lesson': 'door-opened', 'nested': {}, 'result': 'positive'}` — **apelidos removidos recursivamente** |

Os 14 testes parametrizados `test_collective_chat_strips_semantic_goal_aliases_recursively` (commit `e2283cc7`, `world_knowledge.py` +322/−22) são, portanto, **testes de regressão verdadeiros de uma mudança real de comportamento**, não testes de código já existente. Verificação adicional: o arquivo `test_collective_memory_boundaries.py` tem 6 testes na main e 20 na correção; os 14 novos não existem na main.

**Limites que os testes NÃO cobrem (permanecem para as frentes 2/3):** célula-objetivo herdada no acervo espacial (nenhum teste novo de herança de mapa com B); `apply_progress_feedback` — **não tocado no diff** (`git diff -S apply_progress_feedback` só encontra menções em documentos); replay de memória como substituto de decisão — só 1 teste novo, de **atribuição** (`test_collective_memory_replay_is_not_misattributed_to_neural_decision`), não de **não-substituição** da decisão.

### 4.2 Envelope de evento, identidade e proveniência — cobertura nova e executada

- `tests/test_event_envelope.py` (14 testes, commits `fe36589e`, `3030aed3`, `a9d83023`, `52978511`, `cd899c68`, `83f61c32`): identidade e classificação obrigatórias, rejeição de identidade em branco, tipo desconhecido observável sem aceite automático (`test_unknown_received_message_type_is_observable_without_auto_acceptance`), envelope persistido no gravador de episódios, ação e trace de rede ligados à decisão (`test_episode_recorder_links_action_and_network_trace_to_decision`), contexto propagado sem reescrever histórico de bootstrap.
- `tests/test_episode_memory_repository.py` (+22): exportação vinculada a experimento, importação que rejeita identidade conflitante (episode/individual/phase/revision) e envelopes internos malformados **atomicamente** (nenhum registro parcial importado nos casos parametrizados).
- **Limite:** os testes provam identidade e validação de envelope nos fluxos cobertos; não provam que **toda** experiência relevante tem rastreabilidade (registros semânticos continuam sem identificador de fase/experimento — ver §2.3, A18).

### 4.3 Contratos semânticos versionados — cobertura nova e executada

- `tests/test_interface_contracts.py` (4 testes, commit `732fd2ae`): descritor de sensor expõe contrato versionado e assinatura estável; transferência rejeita mesmo prefixo com semântica diferente; esquema de ação versionado rejeita nomes sem versão; perfil do corpo exporta contratos de sensor e ação.
- `tests/test_snapshot_interface_contracts.py` (4 testes, commit `4a556ea2`): snapshot persiste os contratos completos; rejeita mudança de versão/identidade do contrato de ação e sensor com mesma forma e semântica diferente; snapshot sem contratos continua explicitamente legado.
- `tests/test_cooperative_payload_contract.py` (5 testes, commit `10c121dd`): codec publica contrato versionado; rejeita contrato diferente antes de decodificar; mensagem legada sem contrato continua explicitamente decodificável; snapshot do barramento preserva o contrato.
- **Limite:** os testes cobrem sensor, ação e payload cooperativo; mensagens cooperativas **não têm versão semântica do payload** em todos os caminhos (o próprio MASTER-PLAN, módulo 0.29/0.31, registra isso como pendente) e não há teste de compatibilidade para produtores genéricos heterogêneos.

### 4.4 Recuperação de falhas e persistência — cobertura nova, mas com limite estrutural

- `tests/test_world_knowledge_failure_recovery.py` (7 testes, commits `ebe3b979`, `165ba7bf`, `2e7ceaf6`, `5d0b0dc7`, `29738497`, `fa01c9b6`): falha de flush/close mantém o lote pendente para retry; falha de commit do segundo arquivo relata estado parcial; journal de operação marca ambos os arquivos após sucesso; cursor separado de depósito recupera após falha de delete de chat e restart; retry idempotente com identidade de operação compartilhada.
- `tests/test_event_failure_journal.py` (2 testes, commit `74f9aeed`) e `tests/test_event_dispatch_failures.py` (2 testes, commit `c7862b5d`): journal versionado com `failures_snapshot()` / `restore_failures_snapshot()`; handler que falha é isolado; retry reentrega só as falhas.
- **Limite estrutural (achado desta frente): o journal de falhas do EventBus é em memória, com snapshot/restore explícitos — nenhum código de produção o persiste.** `grep` em `src/` por `failures_snapshot`/`restore_failures_snapshot` só encontra a definição em `engine/events.py`; nenhum chamador de produção existe (só os testes). Ou seja: a falha continua observável e recuperável **se alguém exportar e restaurar o journal**, mas um crash do processo ainda perde as falhas pendentes. A recuperação durável do EventBus, apontada como pendente no módulo 0.31, **não tem teste de durabilidade** (nenhum teste reinicia o processo e verifica o journal). Classificação do critério 13: parcial, com avanço real nos fluxos de `WorldKnowledgeMemory`, não no EventBus.
- `tests/test_persistence_evolution_gaps.py` (+2): checkpoint vincula experimento e expõe proveniência; repositório individual vincula namespace e permite legado explicitamente.

### 4.5 Replay de memória e decisão — 1 teste novo, insuficiente para o achado

- Novo: `test_collective_memory_replay_is_not_misattributed_to_neural_decision` (`test_episode_collective_queries.py`). Ele prova **atribuição** (o replay não é registrado como se fosse decisão neural). Não prova que o replay **não substitui** a decisão neural no `EpisodeRunner.decide()` — o achado central da primeira auditoria. `engine/episode.py` mudou (+140/−? no diff), mas `test_integration_consolidation.py` (13 testes, o arquivo que mais se aproxima do ciclo) e `test_memory_sensor_integration.py` (6) **não mudaram**. Nenhum teste executa o loop fechado percepção → decisão neural real → ação → consequência → memória → nova decisão com cérebro não-scriptado. **Não comprovado como resolvido por esta frente.**

### 4.6 O que não tem nenhum teste novo (e continua sem evidência)

- **Hipóteses testáveis/refutáveis (critério 10):** 0 testes novos; `test_semantic_knowledge.py` continua com 10 testes de consulta, nenhum de ciclo de vida de hipótese.
- **Generalização/transferência (critério 11):** 0 testes novos; 3+1+4 testes estruturais, 0 comportamentais.
- **Aceitação de conhecimento — ciclo receber/examinar/aceitar/rejeitar/adiar/incorporar (critério 5):** 0 testes novos; continua 1 teste de aceite (`test_phase2_…::test_semantic_chat_requires_receiver_acceptance`).
- **Penalidades/exploração (Módulo 4):** 0 testes novos; os defeitos reproduzidos (D9/−50, microdeslocamento, pressão sobre exploração válida) continuam sem regressão dedicada.
- **A18 — agregado semântico sem escopo:** 0 testes novos; `SemanticMemory` não foi tocado no diff de `src/`.
- **A21–A23, A26–A27 (penalidades fora de eventos, deltas incompatíveis, −30 por etiqueta, seleção score-first, recompensa tardia):** 0 testes novos; `apply_progress_feedback` e o avaliador não foram tocados.
- **A36 — `ranking_mode` persistido:** código persiste/restaura, mas 0 testes de round-trip por checkpoint.

## 5. Regressões — nenhuma encontrada na execução; 4 mudanças intencionais que parecem regressão

**Resultado da comparação de execução:** nenhum teste comum mudou de resultado; nenhuma falha de integração entre módulos apareceu nas duas execuções completas. **Nenhuma REGRESSÃO encontrada por execução.**

As 4 mudanças de comportamento que poderiam ser lidas como regressão são intencionais, documentadas nos módulos 00 e travadas por testes:

| Mudança | Por que não é regressão |
|---|---|
| `GoalVectorSensor.read()`/`nearest_target()` agora levantam erro | É o fechamento do achado central; o caminho normal A→B nunca instancia o sensor (`test_normal_a_to_b_path_has_no_goal_vector_sensor_or_goal_direction` continua passando) |
| `WorldKnowledgeMemory` em modo gerenciado exige classe de acesso explícita e rejeita `PUBLIC` presumido | Barreira de classificação; fluxos legados/standalone continuam explícitos (testes de legado passam) |
| `CollectiveMemory.import_json()` rejeita exportação com `experiment_id` divergente; legado sem namespace não entra em experimento marcado | Isolamento entre experimentos; comportamento legado preservado por caminho explícito (testes de legado passam) |
| `schema_version` 2 de memória episódica passou a ser o formato válido (era "incompatível") | Evolução de formato com migração explícita; legado v1 continua importável (`test_import_preserves_legacy_episode_envelope_without_identity_metadata` passa) |

**Ressalva:** "nenhuma regressão na suíte" não é "nenhuma regressão no produto". A suíte não cobre aprendizagem, generalização, transferência, cooperação real nem Android; uma regressão nessas dimensões seria invisível aqui. E o modo estrito de contexto **não foi ativado globalmente** (módulo 0.19): o `EpisodeRunner` real não recebe uniformemente o `experiment_id` — ou seja, parte das barreiras novas só existe nos fluxos gerenciados testados, não em todos os fluxos de produção. Isso é uma limitação de cobertura, não uma regressão observada.

## 6. Teste de portão da Fase 0 e unidades das Fases 1–7

- **Teste de portão integrado da Fase 0: NÃO EXISTE.** Busca em `tests/` da correção por `phase0`, `phase_0` e `gate` não encontra nenhum teste com esse nome ou função; os únicos acertos são incidentais (`propagates`, `aggregates`, `delegates`). O portão continua sendo **revalidado por relatório** (módulos 00-17 e 00-23), não por suíte. O MASTER-PLAN registra, após o módulo 0.31: "A Fase 0 permanece aberta. Próxima unidade: revalidar o portão integrado…". Os cinco contratos fundamentais do portão têm testes dispersos (ver §4), mas **nenhum arquivo os reúne como portão** — não há como rodar "o portão" e obter um veredicto.
- **Fases 1–7: nenhuma unidade registrada.** Não existe arquivo de teste, módulo ou commit da branch de correção referente a fases 1–7 além dos arquivos de regressão `test_phase1_goal_leakage_regressions.py` e `test_phase2_exploration_penalties_semantic.py`, que são **da main** (o primeiro foi modificado para o fechamento de B; o segundo não mudou). O plano mestre não define unidades 1.x–7.x concluídas.
- **Consequência para a classificação:** sem portão executável, a afirmação "Fase 0 fechada" não pode ser produzida por teste em nenhuma das branches. As 31 unidades 0.1–0.31 existem como relatórios + testes dispersos; o fechamento formal depende de decisão humana sobre os relatórios, exatamente como na primeira auditoria.

## 7. Qualidade dos testes e veracidade das alegações nos documentos

### 7.1 O que os testes novos provam de verdade vs. o que espelham

- **Prova real de comportamento:** os testes de B (§4.1) e de apelidos (§4.1, sonda reproduzida) provam **mudança de comportamento observável** — falhariam na main. O mesmo vale para os testes de envelope rejeitando identidade em branco e para os de importação rejeitando identidade conflitante: são testes de barreira, que afirmam o comportamento do sistema e não a implementação interna.
- **Espelho de implementação (risco moderado):** parte dos testes de contrato afirma mensagens de erro literais (`match="proibido"`) e formatos de snapshot exatos. Isso é adequado para contratos fail-closed, mas torna os testes frágeis a refatorações de mensagem — e significa que eles provam "a barreira existe com esta forma", não "a barreira é a política correta". A política em si (proibir B em qualquer API) continua sendo uma decisão documentada, não testada.
- **Testes finos demais para o peso da alegação:** `test_event_failure_journal.py` (2 testes) prova round-trip do journal, não recuperação durável; `test_atomic_publish.py` (3) e `test_run_recovery.py` (4) continuam sendo a única cobertura dos pontos que o Módulo 8 apontou como falhos, sem nenhum teste novo.
- **Ausência de seleção por área:** continua sem `conftest.py`, sem configuração pytest (`pytest.ini`/`setup.cfg`/`[tool.pytest]`), sem marcadores além de `parametrize` (120 ocorrências) e 1 `filterwarnings`. Não existe um modo canônico de rodar "só regressões de B", "só integração" ou "só o portão da Fase 0" — a ordem de testes do plano mestre (§8) continua não executável como seleção. Isso é dívida de validação, não defeito de um teste.

### 7.2 Alegações de "passed" nos módulos 00-01 a 00-31 — verificadas no estado final

| Alegação | Verificação desta frente |
|---|---|
| Módulo 0.31: "suíte completa passou com **2.342 passed, 33 subtests passed**" | **Confirmada por execução independente** (§3): 2.342 passed, 33 subtests, exit 0. |
| Módulos 00-07 a 00-30: suíte completa crescendo 2.278 → 2.335 passed, sempre "33 subtests" | **Plausível e consistente** com a coleta final (2.342) e com a progressão de +98 testes ao longo das unidades. **Não re-verifiquei cada número intermediário no seu SHA histórico** (exigiria checkout de ~25 commits intermediários); a série é monotônica e coerente com o diff, mas cada ponto intermediário individualmente é alegação do relatório, não medição minha. |
| "19 subtests" nos módulos 00-05/00-06 | **Explicado, não é erro:** são baterias focadas (171 e 207 testes), não a suíte completa. A suíte completa tem 33 subtests nas duas branches (§3). |
| Baterias focadas por módulo (ex.: 0.23: 72/115/109/51/26 passed para os cinco contratos) | **Não re-executadas individualmente** — as baterias são subconjuntos dos arquivos citados e todos esses arquivos passam na execução completa da correção. Os números exatos de cada bateria são alegações dos relatórios. |
| README/STATUS: "662 testes, 14 subtests, commit ad11534" | **Continua desatualizado nas duas branches** — e a correção não tocou esses arquivos (§2). A primeira auditoria já havia apontado isso; a correção não o resolveu. |
| CI: cobertura em 7 arquivos, sem `--fail-under`, JUnit bloqueante | **Inalterado** — nenhum diff em `.github/workflows/`. A contradição documental sobre JUnit "informativo" apontada na primeira auditoria continua existindo nos docs. |

## 8. Os 20 critérios globais de aceite — estado por teste em cada branch

Legenda: **C** = Confirmado por teste executado · **P** = Parcial (há teste, mas não cobre o critério) · **SV** = Sem validação suficiente · **NI** = Não implementado. "→" indica movimento main→correção.

| # | Critério (resumido) | main | correção | Evidência na correção |
|---|---|---|---|---|
| 1 | Nenhuma rota fornece B ou proxy | P | **P ↑** | Fechamento de B testado em 5 rotas + 14 apelidos (§4.1); faltam herança de célula-objetivo e `apply_progress_feedback` |
| 2 | Experiência com identidade rastreável | P | **P ↑** | Envelope (14) + export/import com identidade (22); semântica sem fase/experimento (A18) persiste |
| 3 | Tipos/campos desconhecidos não descartados silenciosamente | SV | **P ↑** | Tipo desconhecido observável + metadata desconhecida rejeitada; outros caminhos (snapshot, etc.) sem teste |
| 4 | Política uniforme privado/coletivo/restrito | P | **P ↑** | Classes explícitas em modo gerenciado + import com namespace; modo standalone sem classificação uniforme |
| 5 | Receber/examinar/aceitar/rejeitar/adiar/incorporar/recuperar/usar distinguíveis | SV | SV | 0 testes novos; continua 1 teste de aceite |
| 6 | Conhecimento herdado recuperável por conteúdo, múltiplas origens | P | P | 0 testes novos; linhagem coberta como antes |
| 7 | Sensores/ações com semântica versionada e compatibilidade comprovada | P | **C ↑** | 4 + 4 + 5 testes de contrato (interface, snapshot, payload) — o núcleo do critério está testado |
| 8 | Indivíduo percebe/decide/executa interações gerais | P | P | +1 teste (zona-objetivo classificada); resto inalterado |
| 9 | Espera/investigação ≠ inatividade improdutiva | P | P | 0 testes novos |
| 10 | Hipóteses testáveis/restringíveis/refutáveis sem apagar evidências | SV | SV | 0 testes novos |
| 11 | Generalização/transferência em contextos realmente novos | SV | SV | 0 testes novos; 8 testes estruturais, 0 comportamentais |
| 12 | Objetivos intermediários escolhidos pelo indivíduo sem revelar B | P | P | 0 testes novos |
| 13 | Recuperação de falhas parciais sem divergência silenciosa | P | **P ↑** | +13 testes de falha/recuperação; journal do EventBus em memória, sem persistência em produção (§4.4) |
| 14 | Snapshots/migrações preservam significado, versão, configuração, identidade | P | **P ↑** | Contratos de snapshot confirmados (4); migração de documentos inalterada |
| 15 | Observabilidade explica decisão e consequência | P | **P ↑** | Ação+trace ligados à decisão no envelope; sem teste ponta a ponta "por quê" |
| 16 | UI só confirma operações concluídas pelo serviço | SV | SV | 0 testes instrumentados; inalterado |
| 17 | Métricas separam desempenho/retenção/generalização/transferência/causalidade/plasticidade/evolução | P | P | 0 testes novos |
| 18 | Reprodutível, multi-seed, com controles e incerteza | SV | SV | 0 testes novos; benchmark continua manual e em escala mínima |
| 19 | Escala/expiração preservam dados e evidências | P | P | 0 testes novos |
| 20 | Validação real ARM64/Android | NI | NI | 0 testes instrumentados; inalterado |

**Contagem — main:** 0 C · 13 P · 6 SV · 1 NI (a primeira auditoria agrupava 2 dos P como "dependem de testes só na branch"; a contagem por critério é a mesma).
**Contagem — correção:** **1 C · 13 P · 4 SV · 2 NI.** Movimento real: critério 7 (P→C), critério 3 (SV→P), e avanço dentro de P nos critérios 1, 2, 4, 13, 14, 15. **Nenhum critério saiu de SV/NI para C além do 7; nenhum critério NI foi tocado.**

## 9. Recomendações objetivas (ordem proposta, só para a dimensão de testes)

1. **Criar o teste de portão da Fase 0** — um arquivo, um teste por contrato fundamental (snapshot preserva namespace/proveniência; produtor genérico sem contexto é recusado; nenhuma API entrega B; registro heterogêneo tem identidade; falha parcial não diverge silenciosamente). Hoje os cinco contratos têm testes dispersos em 6+ arquivos e o portão só existe em relatório. Sem isso, "Fase 0 fechada" continuará sendo decisão humana sem veredicto executável.
2. **Persistir o journal de falhas do EventBus ou declarar explicitamente que ele é volátil** — hoje o teste prova round-trip, mas nenhum código de produção chama `failures_snapshot()`; um crash perde as falhas. Ou há um chamador de produção com teste de durabilidade (restart), ou o módulo 0.31 deve ser reclassificado como "observabilidade em memória".
3. **Atualizar README/STATUS/CHANGELOG para 2.342 testes na correção** (e 2.247 na main) e corrigir a descrição do JUnit — a correção deixou a documentação de testes exatamente como estava, e qualquer "N passed" futuro continuará incomparável.
4. **Escrever as regressões que continuam faltando para defeitos já reproduzidos** (as mesmas da primeira auditoria, nenhuma atendida): D9/−50, microdeslocamento, pressão sobre exploração válida; A18 (agregado semântico sem escopo); A21–A23; A36 (round-trip de `ranking_mode`); A27 (recompensa tardia). São ~10 testes pequenos.
5. **Um teste de transferência comportamental mínimo** (critério 11) e **um teste de ciclo de vida de hipótese** (critério 10) — hoje são 0 comportamentais nos dois critérios; sem eles, os critérios 10 e 11 não têm como sair de SV.
6. **Dar à suíte seleção por área** (`conftest.py` + marcadores `regressao_b`, `integracao`, `lento`) e um portão de cobertura mínimo — sem isso, a ordem de testes do plano mestre (§8) não é executável e não existe subconjunto rápido confiável para o portão.
7. **Rodar a suíte completa em CI sobre a branch de correção antes de qualquer merge** — as execuções desta frente provam verde local (Python 3.12.3, pytest 9.2.0, ~2 min), mas não há evidência de execução CI sobre o HEAD `004c4e9a` no repositório.

## 10. Veredicto desta frente (só testes e evidências)

- **A correção é testada de verdade onde importa para a Fase 0:** 98 testes novos, todos passando; a suíte completa passa nas duas branches (2.247 e 2.342, 0 falhas); a sonda de vazamento por apelidos, reproduzida na main, está fechada na correção. O fechamento de B deixou de ser alegação e passou a ser **comportamento travado por teste** nas rotas cobertas.
- **Mas o avanço é concentrado e o portão continua sem teste:** 91% dos testes novos estão em 6 temas da Fase 0; 13 dos 20 critérios continuam parciais, 4 sem validação e 2 não implementados; não existe teste de portão da Fase 0 nem unidade das Fases 1–7; e as áreas que a primeira auditoria apontou como mais fracas para a inteligência geral — generalização, hipóteses, aceitação de conhecimento, aprendizagem como fenômeno — receberam **zero testes novos**.
- **Nenhuma regressão encontrada na execução.** As 3 remoções de teste são intencionais e cobertas por substitutos. A ressalva é de escopo: a suíte não vê aprendizagem, transferência, cooperação real nem Android, então "sem regressão na suíte" não equivale a "sem regressão no produto".
- **Classificação desta frente para a pergunta central (dimensão de testes):** a branch de correção **elimina limitações arquiteturais reais e testadas** no perímetro da Fase 0 (B, identidade, contratos, isolamento, recuperação de falhas em `WorldKnowledgeMemory`) — mas **fora desse perímetro ela é, até aqui, adição de barreiras sobre a mesma estrutura**: o executor, o cérebro, o planejamento, a memória semântica e a avaliação de generalização continuam com exatamente os mesmos testes — e portanto as mesmas evidências — da main.

## Apêndice — comandos executados (somente leitura / execução segura)

```bash
# Clones locais (a partir do clone em ~/workspace/nlg-audit-compare; ele não foi modificado)
git clone --quiet ~/workspace/nlg-audit-compare /tmp/nlg-cmp-main
git clone --quiet ~/workspace/nlg-audit-compare /tmp/nlg-cmp-fix
cd /tmp/nlg-cmp-fix && git fetch -q ~/workspace/nlg-audit-compare && git checkout --quiet --detach 004c4e9ad8809b310c0f0f83f2809af37a9927cb
cd /tmp/nlg-cmp-main && git checkout --quiet --detach 962c421b2da03fb994c10b5ba52314ceb73327d3
python3 -m venv /tmp/nlg-cmp-venv && /tmp/nlg-cmp-venv/bin/pip install -q pytest   # pytest 9.2.0

# Coleta (ambas as branches, 0 erros de coleta)
cd /tmp/nlg-cmp-main && PYTHONPATH=src /tmp/nlg-cmp-venv/bin/python -m pytest tests --collect-only -q   # 2247
cd /tmp/nlg-cmp-fix  && PYTHONPATH=src /tmp/nlg-cmp-venv/bin/python -m pytest tests --collect-only -q   # 2342

# Execução completa (logs em /tmp/run-main.log e /tmp/run-fix.log)
cd /tmp/nlg-cmp-main && PYTHONPATH=src /tmp/nlg-cmp-venv/bin/python -m pytest tests -q -p no:cacheprovider  # 2247 passed, 33 subtests, 117.23s, exit 0
cd /tmp/nlg-cmp-fix  && PYTHONPATH=src /tmp/nlg-cmp-venv/bin/python -m pytest tests -q -p no:cacheprovider  # 2342 passed, 33 subtests, 126.97s, exit 0

# Sonda de apelidos (script /tmp/probe_alias.py; WorldKnowledgeMemory em tmp dir)
cd /tmp/nlg-cmp-main && PYTHONPATH=src /tmp/nlg-cmp-venv/bin/python /tmp/probe_alias.py  # nested: {'bearing': 1.2, 'destination': {}, 'goal_distance': 5}
cd /tmp/nlg-cmp-fix  && PYTHONPATH=src /tmp/nlg-cmp-venv/bin/python /tmp/probe_alias.py  # nested: {}

# Execuções focais de confirmação
cd /tmp/nlg-cmp-main && PYTHONPATH=src /tmp/nlg-cmp-venv/bin/python -m pytest tests/test_collective_memory_boundaries.py -q  # 6 passed
cd /tmp/nlg-cmp-fix  && PYTHONPATH=src /tmp/nlg-cmp-venv/bin/python -m pytest tests/test_collective_memory_boundaries.py -q  # 20 passed
```

**O que NÃO foi feito:** nenhum commit, push, PR, merge ou alteração de arquivo no repositório ou nos clones (só `__pycache__` gerado pela execução nos clones de `/tmp`); nenhum banco de experimento ou histórico foi tocado; nenhuma suíte Kotlin/JUnit ou benchmark foi executada; nenhum arquivo em `~/workspace/nlg-audit-compare` foi alterado (`git status` limpo ao final).
