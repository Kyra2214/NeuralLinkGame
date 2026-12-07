# Correções da auditoria independente — 2026-12-06

## Controle da execução

- Repositório: `Kyra2214/NeuralLinkGame`.
- Branch: `fix/audit-independent-2026-12-06`, criada diretamente de `origin/main`.
- SHA inicial confirmado de `main`/`origin/main`: `6dca6f508348ecd5dc6e530e23a003e7b44c3250`.
- Comparação da base auditada com `origin/main`: sem diferenças (`git diff` vazio no checkpoint inicial).
- A árvore estava limpa ao criar a branch. `main` não foi modificada.
- A especificação está em `/home/ubuntu/upload/pasted_content.txt`; README, regras oficiais, CHANGELOG e documentação técnica pertinente foram consultados.
- O relatório `AUDITORIA_INDEPENDENTE_2026-12-06.md` foi recuperado da branch remota `audit/neural-link-game-6dca6f5` e lido integralmente antes das correções.

## Módulo 1 — Contratos de penalidade e regimes

**Situação:** corrigido, validado e publicado.

### Achados investigados e causa

- `EpisodeRunner.step()` em `src/neural_link_game/engine/episode.py` condicionava ao regime `legacy` a aplicação da inatividade `-50` e a chamada de `ExplorationPressureTracker.advance()`. Isso contrariava as regras oficiais de inatividade e pressão, que não são desligadas pelo rótulo de regime.
- A inatividade só acumulava quando não havia deslocamento **e** o vetor de ação era nulo. Assim, um comando ineficaz podia impedir a penalidade apesar de não haver movimento mensurável nem interação relevante.
- `ScoreTracker.apply_repeated_cell_penalty()` em `src/neural_link_game/domain/scoring.py` aplicava `policy.repeated_cell` (padrão `-30`) exclusivamente por `visit_count == 3`, sem evidência contextual. A reprodução direta na base auditada produziu `score=-30` e evento `cell.repeated` na terceira visita.
- Consumidores de produção: nenhum encontrado para `apply_repeated_cell_penalty`; a API continuava publicamente invocável e os testes existentes legitimavam seu contrato. O executor A→B escolhe `contextual` por padrão, enquanto `EpisodeRunner` genérico começa em `legacy`; os rótulos ficam registrados como metadados. Ambos agora seguem os mesmos contratos oficiais de penalidade.
- Testes antigos afirmavam que `contextual` suprimia inatividade/pressão e foram atualizados para refletir a regra normativa. Com planejamento contextual habilitado, D9 (`-1`) e a regra separada de inatividade (`-50`) podem produzir eventos distintos; ambos são agora explicitamente verificados nos testes de integração existentes.

### Correção e regressões

- Removida a supressão por `penalty_regime` da aplicação de `-50` e do avanço da pressão `-10`; a publicação de consequências de penalidade também não depende do regime.
- Inatividade agora se baseia em deslocamento medido e em eventos de interação relevantes; a simples existência de um comando neural não conta como movimento/ação produtiva.
- As APIs antigas `apply_repeated_cell_penalty()` e `apply_penalty(kind="cell.repeated")` falham fechadas com `RuntimeError`, sem alterar score/eventos. O campo `ScorePolicy.repeated_cell` foi mantido inerte apenas para compatibilidade de serialização.
- Regressões atualizadas/adicionadas em `tests/test_penalty_regime.py`, `tests/test_domain_experience_scoring_movement.py`, `tests/test_contextual_planning_configuration.py` e `tests/test_individual_planning.py`; testes existentes de interação sem movimento e ausência de alerta por terceira entrada foram preservados/executados.
- Changelog atualizado.

### Testes executados

Com `PYTHONPATH=src`, `pytest` real instalado no ambiente efêmero:

```text
PYTHONPATH=src python3 -m pytest -q \
  tests/test_penalty_regime.py \
  tests/test_domain_experience_scoring_movement.py \
  tests/test_progress_feedback.py \
  tests/test_contextual_planning_configuration.py \
  tests/test_contextual_planning_episode.py \
  tests/test_individual_planning.py \
  tests/test_example_run_a_to_b_main_setup.py
111 passed in 1.63s
```

Uma execução exploratória inicial, antes de atualizar as expectativas dos testes antigos, identificou quatro falhas que codificavam a supressão de inatividade em `contextual`; após atualizar as expectativas para o contrato oficial, os sete arquivos direcionados passaram (111 testes). A reprodução direta do comportamento antigo da API de terceira visita ocorreu antes da correção.

### Publicação e risco residual

- SHA do commit/publicação: `9e88d9c4238a38bfd33c159a4a758f2b21c8f6ff` (`fix(penalties): enforce official penalty contracts`).
- Confirmação remota: `git ls-remote origin refs/heads/fix/audit-independent-2026-12-06` retornou o mesmo SHA; branch local acompanha `origin/fix/audit-independent-2026-12-06` e estava limpa após a publicação.
- Risco residual principal do Módulo 1: o campo legado `repeated_cell` ainda aparece em serialização, mas nenhuma API pode aplicá-lo.

## Módulo 2 — Sensores e localização de B

**Situação:** corrigido, validado e publicado.

### Achados investigados e causa

- `run_single_goal.py` criava `EpisodeRunner` diretamente; os sensores padrão do indivíduo usavam `RaySensor` com `ignored_entity_types=()` e podiam codificar a categoria e a distância local da entidade `goal`.
- O carregador de fases aceitava `goal_vector` e `proximity` para `goal` em metadata sem uma autorização explícita, e o snapshot de indivíduo descartava `ignored_entity_types` ao serializar/restaurar raios.

### Correção e regressões

- `RaySensor` agora ignora `goal` por padrão, cobrindo também o caminho individual e corpos criados diretamente.
- `build_sensors_from_config` rejeita `goal_vector` e proximidade de `goal` sem `allow_goal_guidance=True`; a autorização precisa estar expressa na metadata da fase e é propagada pelo `PhaseLoader`.
- Snapshots preservam a lista de entidades ignoradas pelos raios; snapshots antigos continuam seguros porque a ausência do campo restaura o default que ignora `goal`.
- Regressões adicionadas em `tests/test_world_boundary_sensor.py` e `tests/test_body_profiles.py` para autorização explícita, default seguro e round-trip do snapshot.

### Testes executados

```text
PYTHONPATH=/tmp/nlg-pytest:src python -m pytest -q \
  tests/test_world_boundary_sensor.py \
  tests/test_body_profiles.py \
  tests/test_example_run_single_goal_main.py \
  tests/test_interactions_scenario_sensors_physics.py
69 passed in 5.42s
```

### Publicação e risco residual

- SHA do commit/publicação: `74a3168dc22b37c9dbbb35f53a233fd7f5e00827` (`fix(sensors): prevent unauthorized goal leakage`).
- Confirmação remota: `git ls-remote origin refs/heads/fix/audit-independent-2026-12-06` retornou `74a3168dc22b37c9dbbb35f53a233fd7f5e00827`.
- Risco residual: `GoalVectorSensor` continua disponível somente quando uma fase declara explicitamente `allow_goal_guidance`; essa exceção documentada não é usada pelos exemplos A→B. A proteção de sensores customizados construídos manualmente fora das fábricas continua responsabilidade do chamador.

## Módulo 3 — Descoberta global e recompensa

**Situação:** corrigido, validado e publicado.

### Achados investigados e causa

- `CollectiveMemory` derivava `record_id` de `context_id + discovery_id`, permitindo dois registros para a mesma célula espacial quando indivíduos usavam contextos de decisão diferentes.
- A criação de reivindicações de recompensa em promoção, validação manual e importação não filtrava consistentemente `independent_confirmation`, permitindo que um relato inicial não elegível fosse escolhido como autor do `+2`.

### Correção e regressões

- A identidade de `spatial-cell:x:y` agora é canônica por `phase_id`, revisão e célula; descobertas semânticas continuam contextualizadas.
- A mesma função de identidade é usada em registro, consulta de validação e verificação de importação/exportação.
- Todos os caminhos de criação de recompensa escolhem somente evidências com confirmação independente, preservando o primeiro descobridor elegível.
- Regressões adicionadas em `tests/test_collective_discovery_two_source_validation.py` para contextos distintos e relato inicial não elegível.

### Testes executados

```text
PYTHONPATH=/tmp/nlg-pytest:src python -m pytest -q \
  tests/test_collective_discovery_two_source_validation.py \
  tests/test_collective_memory_integrity.py \
  tests/test_population_memory.py \
  tests/test_integration_consolidation.py
25 passed in 6.34s
```

### Publicação e risco residual

- SHA do commit/publicação: `9f0defb54d0ac32cbd272ea76cf74bbbd30b71f3` (`fix(discovery): canonicalize spatial identity and eligible rewards`).
- Confirmação remota: `git ls-remote origin refs/heads/fix/audit-independent-2026-12-06` retornou `9f0defb54d0ac32cbd272ea76cf74bbbd30b71f3`.
- Risco residual: registros espaciais antigos gravados com identidade contextual não são automaticamente mesclados por uma migração destrutiva; novas gravações respeitam a identidade canônica e bancos antigos devem ser reconciliados por migração explícita.

## Módulo 4 — Pressão exploratória e validação tardia

**Situação:** corrigido e validado localmente; publicação pendente do commit exclusivo.

### Achado investigado e causa

- `EpisodeRunner.report_discovery()` consultava a validação depois de classificar o relato, mas calculava `is_new` como `classified_as_new and independently_validated`. Na promoção pela segunda fonte, a descoberta ficava validada, porém o evento era `discovery.known` sem qualquer sinal consumível pela pressão exploratória; a pressão podia permanecer estagnada.
- O executor populacional atualizava `last_discovery_round` somente para `discovery.new`. Recompensas tardias eram aplicadas ao autor original, inclusive após sua morte, mas não reiniciavam o relógio de estagnação.

### Correção e regressões

- A transição `não validada → validada` agora é marcada explicitamente como `globally_validated`; ela reinicia `record_green()` para células espaciais sem converter o segundo relato em descoberta individual nem pagar bônus local duplicado.
- O laço populacional reconhece a marca em `discovery.known` e atualiza o marco ao aplicar recompensa tardia. `CollectiveMemory.pending_rewards()` passa a devolver a identidade e o payload canônicos, e o log registra a célula apenas para rastreabilidade.
- Adicionada regressão integrada em `tests/test_integration_consolidation.py` para duas fontes, pressão verde única, evento conhecido promovido, recompensa única ao primeiro observador e preservação da célula canônica.

### Testes executados

```text
PYTHONPATH=/tmp/nlg-pytest:src python -m pytest -q \
  tests/test_integration_consolidation.py::test_late_independent_validation_resets_pressure_without_duplicate_bonus \
  tests/test_collective_discovery_two_source_validation.py \
  tests/test_example_run_a_to_b_main_loop.py
54 passed in 1.08s

PYTHONPATH=src python -m compileall -q src tests
git diff --check
```

O smoke integrado de três indivíduos e 100 rodadas foi executado separadamente e falhou com `sqlite3.OperationalError: database is locked` em `PopulationMemoryManager.consolidate_and_release`; a falha é registrada como achado de concorrência/persistência do Módulo 5 e não foi mascarada no Módulo 4.

### Publicação e risco residual

- SHA do commit/publicação: `b19efc366d9f65548c59194d09a952f29534d430` (`fix(audit): reset exploration on late discovery validation`).
- Confirmação remota: `git ls-remote origin refs/heads/fix/audit-independent-2026-12-06` retornou `b19efc366d9f65548c59194d09a952f29534d430`.
- Risco residual: a contenção SQLite na consolidação populacional permanece sem correção até o Módulo 5; a aplicação tardia reinicia a estagnação pelo marco de aplicação, sem usar a célula para orientar o comportamento.

## Módulo 5 — Integridade de batch e concorrência/persistência

**Situação:** corrigido e validado localmente; publicação pendente do commit exclusivo.

### Achados investigados e causa

- O smoke populacional reproduziu `sqlite3.OperationalError: database is locked` em `PopulationMemoryManager.consolidate_and_release()`. A causa foi comprovada: o executor abria `WorldKnowledgeMemory` sobre o mesmo `heritage.sqlite3` usado pela herança; `world_knowledge.round()` mantinha uma transação por rodada enquanto a consolidação tentava iniciar outra transação exclusiva.
- Após o isolamento dos bancos, o smoke revelou uma segunda falha de integridade no mesmo fluxo de batch: `transition-evidence` local carregava `consequences` como lista, enquanto a mesclagem de herança assumia sempre um dicionário agregado e falhava com `ValueError`.

### Correção e regressões

- O executor agora usa `world-knowledge.sqlite3` separado, mantendo `heritage.sqlite3` exclusivo para consolidação/herança e `chat.sqlite3` para o canal temporário. O resumo final expõe o novo caminho.
- A mesclagem de `transition-evidence` normaliza listas/tuplas de consequências por contagem e dicionários agregados, preservando a soma sem perder eventos nem aceitar estruturas inválidas silenciosamente.
- Os testes de setup verificam a criação do banco mundial separado, e o smoke integrado verifica o caminho real de três indivíduos por 100 rodadas.

### Testes executados

```text
PYTHONPATH=/tmp/nlg-pytest:src python -m pytest -q \
  tests/test_integration_consolidation.py::test_runner_smoke_with_three_individuals_and_hundred_rounds \
  tests/test_example_run_a_to_b_main_setup.py \
  tests/test_population_memory_2_plus_x.py \
  tests/test_population_memory.py
31 passed in 4.78s

PYTHONPATH=src python -m compileall -q src tests
git diff --check
```

### Publicação e risco residual

- SHA do commit/publicação: `8acf62fe364781c77249ef654ae41f8c9bfafc34` (`fix(audit): isolate population memory transactions`).
- Confirmação remota: `git ls-remote origin refs/heads/fix/audit-independent-2026-12-06` retornou `8acf62fe364781c77249ef654ae41f8c9bfafc34`.
- Risco residual: consumidores externos que deliberadamente apontam `WorldKnowledgeMemory` e `PopulationMemoryManager` para o mesmo arquivo continuam podendo criar contenção; o executor oficial agora respeita a separação documentada. A normalização cobre os formatos observados, mas não substitui validação semântica de payloads arbitrários importados.

## Módulo 6 — Persistência e concorrência

**Situação:** corrigido e validado localmente; publicação pendente do commit exclusivo.

### Achado investigado e causa

- `ExperimentRepository.record_generation()` lia o manifesto antes de preparar/publicar os artefatos e depois gravava essa cópia sem serialização. Dois escritores concorrentes podiam ler a mesma lista de gerações e o último `os.replace()` apagar do índice a geração adicionada pelo outro, embora os arquivos de geração e sidecars permanecessem no disco.
- `finish_experiment()` usava o mesmo padrão lido-modificado-gravado e podia disputar a atualização do manifesto com o registro de uma geração.

### Correção e regressões

- Adicionado lock advisory por experimento com `fcntl.flock()` em arquivo separado `.manifest.lock`; a publicação dos artefatos imutáveis continua fora do lock, e a atualização do manifesto relê o estado mais recente dentro da seção crítica antes de gravar atomicamente.
- `finish_experiment()` passou a usar o mesmo lock para não perder gerações ao atualizar status/horário de término.
- Adicionada regressão determinística em `tests/test_experiment_repository.py`: dois escritores são sincronizados após a leitura inicial do manifesto e devem preservar as gerações `[0, 1]`. A mesma propriedade foi validada adicionalmente com dois processos independentes.

### Testes executados

```text
PYTHONPATH=/tmp/nlg-pytest:src python -m pytest -q \
  tests/test_experiment_repository.py \
  tests/test_atomic_publish.py \
  tests/test_atomic_publish_edges.py
34 passed in 0.48s

PYTHONPATH=src python -m compileall -q src tests
git diff --check
```

Também foi executada uma reprodução controlada com dois processos independentes; resultado: `process concurrency: ok`, com o manifesto preservando `[0, 1]`.

### Arquivos alterados, publicação e risco residual

- Código: `src/neural_link_game/lab/repository.py`.
- Testes: `tests/test_experiment_repository.py`.
- Documentação: este relatório e `CHANGELOG.md`.
- SHA do commit de código: `7ba07c4ef21309d3a4e2ae34a18af576ccd4da86` (`fix(storage): preserve experiment manifest under concurrency`).
- Confirmação remota do código: `git ls-remote origin refs/heads/fix/audit-independent-2026-12-06` retornou `7ba07c4ef21309d3a4e2ae34a18af576ccd4da86`.
- Risco residual: escritores externos que alterem diretamente o JSON sem participar do lock continuam fora do contrato; leitores podem observar somente manifestos completos porque a gravação permanece atômica, mas não há reconciliação automática de arquivos de geração órfãos que já existiam antes da correção.

## Módulo 7 — Evolução e identidade

**Situação:** corrigido e validado localmente; publicação pendente do commit exclusivo.

### Achado investigado e causa

- `PopulationBreeder.breed()` derivava `next_population_id` como `g{generation}-{population_id[:28]}`. Populações distintas com o mesmo prefixo de 28 caracteres produziam a mesma população descendente e, por consequência, os mesmos `member_id`/`brain_id` gerados pela `PopulationFactory`.
- A colisão podia confundir genealogia, relatórios e consumidores que cruzam dados de populações diferentes. A origem foi reproduzida com dois namespaces que divergiam somente depois do prefixo truncado.

### Correção e regressões

- Criada `_next_population_id()`: preserva o namespace completo quando o limite de 40 caracteres permite; quando precisa compactar, mantém uma parte legível e acrescenta digest SHA-256 determinístico derivado do `population_id` completo e da geração. O resultado continua dentro do contrato da `PopulationFactory`.
- `PopulationBreeder` passou a usar essa derivação em vez de truncar silenciosamente os primeiros 28 caracteres.
- Adicionada regressão em `tests/test_multi_generation_progression.py` verificando dois pais com prefixo comum, IDs descendentes distintos, limite de tamanho e distinção dos IDs de membros.
- A lacuna separada de expor `MutationConfig` como parâmetro de primeira classe do `EvolutionCoordinator` foi investigada e permanece como risco de API/documentação, sem evidência de colisão de identidade; não foi alterada artificialmente neste módulo.

### Testes executados

```text
PYTHONPATH=/tmp/nlg-pytest:src python -m pytest -q \\
  tests/test_multi_generation_progression.py \\
  tests/test_evolvable_topology.py \\
  tests/test_topology_mutation_edges.py \\
  tests/test_heterogeneous_topologies.py \\
  tests/test_persistence_evolution_gaps.py
50 passed in 0.64s

PYTHONPATH=src python -m compileall -q src tests
git diff --check
```

### Arquivos alterados, publicação e risco residual

- Código: `src/neural_link_game/evolution/breeding.py`.
- Testes: `tests/test_multi_generation_progression.py`.
- Documentação: este relatório e `CHANGELOG.md`.
- SHA do commit de código/publicação: `4611b13d29fba181bacb4c7c4f56b244002baf2b` (`fix(evolution): preserve descendant identity namespaces`).
- Confirmação remota: `git ls-remote origin refs/heads/fix/audit-independent-2026-12-06` retornou `4611b13d29fba181bacb4c7c4f56b244002baf2b`.
- Risco residual: a unicidade depende do digest truncado quando o ID completo não cabe no limite de 40 caracteres; o espaço de 96 bits torna colisões acidentais impraticáveis, mas consumidores externos que imponham uma política de IDs diferente precisam preservar o contrato. A genealogia continua limitada ao escopo do repositório/experimento que a registra.

## Módulo 8 — Coerência entre decisão neural, trace e experiência

**Situação:** corrigido, validado localmente; publicação do código/testes e da documentação será feita em commits separados.

### Achado investigado e causa

- Quando a saída neural de publicação consumia uma publicação pendente, `_resolve_collective_publication_choice()` alterava o estado do runner e invalidava o cache de observação no mesmo tick. `step()` podia então recalcular uma observação diferente daquela realmente fornecida ao cérebro e registrada pelo trace neural.
- A divergência contaminava a transição persistida e o `ExperienceStep`: o trace representava uma entrada, enquanto `EpisodeRecorder.record_observation()` e a experiência podiam representar outra entrada, com dimensões/valores diferentes do ponto de decisão.
- O caminho sem `forward_with_trace()` também passava o objeto original de observação ao cérebro, em vez da tupla normalizada usada pelo contrato de decisão.

### Correção e regressões

- `decide()` agora normaliza e congela a observação efetivamente usada no cérebro junto ao tick. `step()` reutiliza essa mesma tupla quando executado no mesmo tick, mesmo que a decisão coletiva invalide o cache.
- Tanto `forward_with_trace()` quanto `brain.decide()` recebem a tupla normalizada; o cálculo de diagnóstico usa a mesma fonte.
- Adicionada regressão em `tests/test_episode_collective_queries.py` com publicação pendente e saída neural extra: a entrada do trace, a observação persistida e a observação do `ExperienceStep` precisam ser idênticas.

### Testes executados

```text
PYTHONPATH=/tmp/nlg-pytest:src python3 -m pytest -q \
  tests/test_episode_collective_queries.py \
  tests/test_collective_flags.py \
  tests/test_domain_experience_scoring_movement.py \
  tests/test_example_run_single_goal_main.py \
  tests/test_integration_consolidation.py
111 passed in 10.54s

PYTHONPATH=src python3 -m compileall -q src tests
git diff --check
```

### Arquivos alterados e risco residual

- Código: `src/neural_link_game/engine/episode.py`.
- Testes: `tests/test_episode_collective_queries.py`.
- Documentação: este relatório e `CHANGELOG.md`.
- SHA do commit de código/testes: `42c2d77dea1e8664ca1379593391d34880e8e98d` (`fix(engine): preserve neural decision observation`).
- Confirmação remota do código: `git ls-remote origin refs/heads/fix/audit-independent-2026-12-06` retornou `42c2d77dea1e8664ca1379593391d34880e8e98d`.
- Risco residual: chamadas externas que invocam `step()` sem passar por `decide()` continuam usando a observação recalculada pelo runner; isso é o contrato do caminho de controle externo e não representa uma decisão neural rastreada. A regressão cobre a invalidação de cache causada pela decisão coletiva no mesmo tick.

## Módulo 9 — Detector e generalização

**Situação:** corrigido, validado e publicado.

### Achado investigado e causa

- `OverfittingDetector.evaluate()` calculava `overfitting_detected` com `any(gap > threshold for gap in gaps)`. Quando não havia amostras ou coortes comparáveis, `gaps` era vazio e `any(())` retornava `False`.
- Esse `False` confundia “não foi detectado” com “não há dados para avaliar”, produzindo uma aprovação artificial apesar de as taxas e gaps já estarem corretamente representados como `None`.
- O critério existente foi preservado: somente gaps observados entre coortes disponíveis são comparados ao limiar; nenhuma inferência é feita a partir da ausência de dados.

### Correção e regressões

- `GeneralizationReport.overfitting_detected` agora aceita `None` para resultado inconclusivo. O detector retorna `None` quando não existe ao menos uma comparação válida entre coortes.
- `False` continua significando que as comparações existentes ficaram dentro do limite; `True` continua significando que ao menos um gap excedeu o limite.
- Adicionado `tests/test_curriculum_generalization_detector.py`, cobrindo conjunto vazio, apenas treinamento, gap dentro do limiar e gap acima do limiar, inclusive a serialização do resultado inconclusivo.

### Testes executados

```text
PYTHONPATH=/tmp/nlg-pytest:src python3 -m pytest -q \
  tests/test_curriculum_generalization_detector.py \
  tests/test_curriculum_coverage_edges.py \
  tests/test_curriculum_orchestrator_transitions.py \
  tests/test_curriculum_phase16_regressions.py \
  tests/test_curriculum_serialization_and_generators.py
111 passed in 0.47s

PYTHONPATH=src python3 -m compileall -q src tests
git diff --check
```

### Publicação e risco residual

- Código: `src/neural_link_game/curriculum/generalization.py`.
- Testes: `tests/test_curriculum_generalization_detector.py`.
- SHA do commit de código/testes: `e1cdf0081c927d256e3c3e2631dc42bb857ce876` (`fix(curriculum): mark missing generalization samples inconclusive`).
- Confirmação remota do código: `git ls-remote origin refs/heads/fix/audit-independent-2026-12-06` retornou `e1cdf0081c927d256e3c3e2631dc42bb857ce876`.
- Risco residual: a ausência de uma coorte continua sendo inconclusiva, não uma falha; consumidores devem tratar `None` como estado sem evidência suficiente e não convertê-lo em aprovação. O detector não impõe um tamanho mínimo por coorte quando existe comparação, pois esse critério não estava definido neste achado.

## Módulo 10 — Ranking e seleção

**Situação:** investigado, sem defeito de produção confirmado; nenhuma alteração de código foi necessária.

### Fluxo investigado e critérios

- `EvolutionCoordinator` usa `ranking_mode="score"` por padrão e encaminha esse modo para `PopulationEvaluator`; `SelectionOperator` consome diretamente a ordenação produzida pelo avaliador.
- O ranking histórico usa o score bruto como primeiro critério e métricas locais somente como desempate. Essa escolha está explicitamente documentada como padrão histórico; `ranking_mode="stable"` é opt-in e não deve ser tornado padrão sem benchmark e decisão específica.
- O modo `stable` usa `reevaluable_fitness_key`: conclusão, descobertas individuais, células distintas, sobrevivência, mortes, caminhos errados, passos e novidade genética. `individual_progress()` é binário e depende somente de conclusão; não calcula aproximação espacial a B.
- A busca de consumidores mostrou que `progress_feedback` existe como API de scoring, mas não possui chamada de produção no executor atual. O ranking não lê `distance_traveled`, `distance_remaining` nem geometria de B como critério.

### Resultado, regressões e decisão

- Não foi encontrada orientação indireta para B no ranking efetivamente usado: a distância até B aparece somente em relatórios/diagnóstico, não na chave de seleção. Alterar o padrão `score` ou remover a API histórica sem evidência adicional violaria a decisão registrada em `docs/DECISIONS.md`.
- As regressões existentes em `tests/test_evaluation_ranking.py` e `tests/test_stable_ranking.py` cobrem score primário, desempate por conclusão/sobrevivência, estabilidade entre estados globais e ausência de distância na chave reavaliável. Nenhum teste artificial novo foi necessário.

### Testes executados

```text
PYTHONPATH=/tmp/nlg-pytest:src python3 -m pytest -q \
  tests/test_evaluation_ranking.py \
  tests/test_stable_ranking.py \
  tests/test_coordinator_run_generations_and_failure.py \
  tests/test_multi_generation_progression.py \
  tests/test_example_run_a_to_b_main_loop.py \
  tests/test_example_run_a_to_b_main_setup.py
113 passed in 2.67s

PYTHONPATH=src python3 -m compileall -q src tests
git diff --check
```

### Publicação e risco residual

- Nenhum arquivo de produção ou teste foi alterado no Módulo 10; a fase é documental e registra a decisão de preservar o contrato histórico.
- O relatório e `CHANGELOG.md` foram publicados no commit documental desta fase.
- Risco residual: `ranking_mode="score"` continua sensível a recompensas globais por compatibilidade histórica; o modo reavaliável existe para experimentos controlados, mas a comparação multi-seed e eventual mudança de padrão continuam dependentes de decisão explícita. A API manual `apply_progress_feedback()` permanece disponível para consumidores externos, embora sem consumidor de produção identificado nesta investigação.

## Módulo 11 — Interfaces CLI

**Situação:** corrigido, validado e publicado.

### Achado investigado e causa

- Os dois executores (`run_reference` e `run_single_goal`) declaravam `--max-steps` como `type=int`, mas não validavam positividade no parser.
- Com `--max-steps 0`, a execução avançava até `SimulationConfig` e levantava `ValueError`; no entry point isso resultava em traceback, não em uma mensagem de uso amigável. No CLI single-goal, a validação também ocorria depois de o parser aceitar o argumento, embora antes da escrita do resultado.

### Correção e regressões

- Adicionado conversor `_positive_max_steps()` em cada CLI. Valores não inteiros ou menores que 1 agora geram `argparse.ArgumentTypeError` com a mensagem `--max-steps deve ser um inteiro positivo.`.
- O comportamento padrão de `argparse` passa a produzir erro de uso em `stderr` e código 2, sem construir a fase, executar o episódio ou criar arquivos.
- As regressões dos dois CLIs foram atualizadas para exigir `SystemExit(2)`, mensagem amigável e, no single-goal, ausência de artefatos; os demais argumentos inválidos e entry points continuam cobertos.

### Testes executados

```text
PYTHONPATH=/tmp/nlg-pytest:src python3 -m pytest -q \
  tests/test_example_run_reference_main.py \
  tests/test_example_run_single_goal_main.py \
  tests/test_cli_expected_errors.py \
  tests/test_cli_main.py
156 passed in 14.89s

PYTHONPATH=src python3 -m compileall -q src tests
git diff --check
```

### Publicação e risco residual

- Código: `src/neural_link_game/examples/run_reference.py` e `src/neural_link_game/examples/run_single_goal.py`.
- Testes: `tests/test_example_run_reference_main.py` e `tests/test_example_run_single_goal_main.py`.
- SHA do commit de código/testes: `a0e788f2c62f3e6c4a5207dbe1ba55c19525a5e8` (`fix(cli): reject non-positive max steps cleanly`).
- Confirmação remota do código: `git ls-remote origin refs/heads/fix/audit-independent-2026-12-06` retornou `a0e788f2c62f3e6c4a5207dbe1ba55c19525a5e8`.
- Risco residual: outros CLIs que aceitam limites numéricos fora desses dois executores podem ter contratos próprios e não foram alterados neste módulo; a validação cobre especificamente a reprodução normativa de `--max-steps` nos dois CLIs solicitados.

## Fechamento global

**Situação:** concluído na branch `fix/audit-independent-2026-12-06`; `main` não foi modificada.

- Suíte completa: `2212 passed, 33 subtests passed in 61.84s` com `PYTHONPATH=/tmp/nlg-pytest:src python3 -m pytest -q`.
- `PYTHONPATH=src python3 -m compileall -q src tests` passou.
- `git diff --check` passou; árvore de trabalho limpa.
- SHA de `main` local e `origin/main`: `6dca6f508348ecd5dc6e530e23a003e7b44c3250`.
- SHA final da branch local e remota: `ae710fff74eb671dd48c0a64c0ea5173221676d8`.
- A validação global encontrou uma expectativa legada no teste de recompensa tardia; ela foi alinhada ao contrato canônico já publicado (campos `discovery_id` e `cell`) no commit `ae710fff74eb671dd48c0a64c0ea5173221676d8`, sem alteração de produção.
- Os riscos residuais individuais permanecem registrados nos Módulos 1–11; não foi iniciada uma segunda auditoria independente.
