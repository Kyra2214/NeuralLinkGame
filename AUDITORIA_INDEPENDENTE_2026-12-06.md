# Auditoria técnica independente — NeuralLinkGame

**Estado:** parcial; auditoria em andamento.
**Referência auditada:** branch `main`, commit `6dca6f508348ecd5dc6e530e23a003e7b44c3250`.
**Branch de publicação do relatório:** `audit/neural-link-game-6dca6f5`.
**Escopo desta branch:** somente este documento; o código da `main` auditada não foi alterado.

A auditoria é feita diretamente sobre o código do commit fixado, sem usar auditorias anteriores como ponto de partida. Os resultados aqui são parciais e não equivalem à aprovação final. Classificações: **Conforme**, **Violação comprovada**, **Parcialmente conforme**, **Risco arquitetural** e **Não verificável**.

## Plano e andamento — 13 fases

Há 12 revisões estáticas especializadas, seguidas por validação e síntese ponta a ponta. O estado é atualizado a cada publicação nesta branch.

| Fase | Escopo | Estado após a publicação 3 |
|---:|---|---|
| 1 | Leitura integral da documentação e contratos oficiais | **Publicada** no commit `82269c704526d4fdb816d33ee7379e84dff602f9` |
| 2 | Movimento, mundo, física, missão e ciclo do episódio | **Publicada** no commit `0da93bcbc9484af1b9deca44532713a01637374b` |
| 3 | Sensores, observações, planejamento individual e interface cérebro–ação | **Publicada nesta atualização** |
| 4 | Exploração, pressão exploratória, repetição, curiosidade e inatividade | Em execução |
| 5 | Descobertas, conhecimento espacial/global e memória coletiva/herdada | Aguardando análise |
| 6 | Pontuação, métricas, ranking e seleção evolutiva | Aguardando análise |
| 7 | Evolução populacional, reprodução, herança genética e diversidade | Aguardando análise |
| 8 | Persistência, checkpoints, restauração e isolamento de experimentos | Aguardando análise |
| 9 | Executor A→B e integração real ponta a ponta | Aguardando análise |
| 10 | Serviço, execução ao vivo, recuperação e compatibilidade de regimes | Aguardando análise |
| 11 | Cooperação, mensagens, currículo e generalização | Aguardando análise |
| 12 | Configurações, CLI, exemplos secundários e módulos auxiliares | Aguardando análise |
| 13 | Execução da suíte completa e testes direcionados; consolidação final de evidências, limitações e prioridades | Suíte e testes dirigidos executados; síntese final pendente |

## Fase 1 — Documentação e contratos oficiais

**Resultado:** leitura documental apenas; não é auditoria de implementação e não estabelece conformidade do código. Foram lidos integralmente `README.md`, `REGRAS_DO_PROJETO.md`, `CHANGELOG.md`, `RESUME_SESSION.md` e todos os arquivos de `docs/`, inclusive conteúdo histórico e `docs/AUDITS.md`. Relatórios anteriores foram tratados como contexto histórico, não como premissas para procurar falhas.

As regras oficiais exigem missão sem pistas, com exploração como processo central; proíbem fornecer direção, distância, localização, rota ou caminho de B; exigem evidência contextual para penalidades; determinam -50 após dez passos consecutivos sem movimento nem ação relevante; e estabelecem pressão global de -10 por intervalo configurado após tolerância. A primeira descoberta global válida recebe +2 uma única vez; conhecimento existente vale 0; a conclusão deve ser registrada sem bônus numérico não autorizado. Falhar em alcançar B não prova exploração improdutiva e colisão isolada não é erro de caminho.

A documentação descreve núcleo Python separado da interface Android, execução por ticks, redes neurais e população, memória individual/coletiva, persistência versionada e serviço JSON. Também distingue testes unitários, build Android e evidência experimental como tipos distintos de validação.

**Inconsistências documentais — contexto, não defeitos de código comprovados:**

- `docs/ENGINE.md:317-327` e `docs/PROJECT.md:1786` descrevem `GoalVectorSensor` como vetor/direção/distância até a chegada, em tensão com a regra normativa de `REGRAS_DO_PROJETO.md:11-14`. A regra primária prevalece.
- `docs/DECISIONS.md:229`, `docs/ENGINE.md:524-528` e `docs/F1A4_STABLE_ELITISM.md:37` divergem sobre o default de elitismo.
- As fotografias de estado em `README.md`, `docs/ENGINE.md` e `docs/STATUS.md` citam commits diferentes do commit auditado. Isso não substitui a verificação do código atual.

## Fase 2 — Movimento, missão e ciclo do episódio

**Resultado:** quatro achados estáticos. A suíte geral não foi executada nesta fase; os testes abaixo foram lidos, não tratados como prova automática de conformidade.

### MOV-01 — A inatividade não recebe a penalidade obrigatória no regime contextual

**Classificação:** Violação comprovada. **Gravidade:** Alta.
**Regra:** `REGRAS_DO_PROJETO.md:27-31` exige -50 ao completar dez passos consecutivos sem movimento e sem ação relevante, sem condicionar a regra ao regime selecionado.

No fluxo A→B, `run_a_to_b_population.py:461-462` usa `contextual` por padrão e propaga o regime à vida em `:546-550`. Em `engine/episode.py:691-709`, a penalidade de -50 só é aplicada no regime `legacy`. Portanto, uma vida A→B imóvel e sem interação pode passar dez passos sem receber a penalidade normativa. `tests/test_penalty_regime.py:72-89` codifica explicitamente a ausência de penalidade contextual após 15 passos imóveis, em conflito com a regra oficial.

### MOV-02 — A pressão por ausência de descoberta global é suprimida no regime contextual

**Classificação:** Violação comprovada. **Gravidade:** Alta.
**Regra:** `REGRAS_DO_PROJETO.md:42-46` exige -10 por intervalo configurado sem descoberta global válida, respeitada a tolerância inicial.

`EpisodeRunner.step` só avança `exploration_pressure` no regime `legacy` (`engine/episode.py:723-730`); o fluxo A→B usa `contextual` por padrão (`run_a_to_b_population.py:461-462, 546-550`). Assim, no caminho padrão, o relógio de pressão não avança e a penalidade não pode ocorrer. `tests/test_penalty_regime.py:110-122` verifica a supressão contextual, enquanto `tests/test_exploration_pressure.py:44-77` cobre a cobrança do tracker isoladamente.

### MOV-03 — Uma configuração de fase pode expor diretamente a direção e a distância até B

**Classificação:** Risco arquitetural (não confirmado no default A→B). **Gravidade:** Média.

`engine/phase_loader.py:85-113` encaminha `phase.metadata["agent_sensors"]` a `build_sensors_from_config`. `domain/sensors.py:193-234, 650-655` aceita `type=goal_vector` e retorna deltas e distância normalizados até a entidade de chegada dentro do alcance. O perfil A→B e os sensores padrão lidos omitem esse sensor, mas não foi localizada guarda que impeça sua ativação por uma fase configurada. O default está coberto em `tests/test_example_run_a_to_b_make_life.py:129-136`; isso não prova a segurança de todas as configurações.

### MOV-04 — A morte pode ser observada pelos objetivos somente no tick seguinte

**Classificação:** Risco arquitetural. **Gravidade:** Média.

A sequência integrada observada em `engine/episode.py:531-547, 744-809` chama física antes de objetivos, mas os objetivos consultam eventos recentes atualizados por `world.finish_step` posteriormente (`engine/world.py:74-80`). A física publica morte em `engine/physics.py:518-562`. Isso pode adiar a falha até o próximo tick e permitir que um timeout coincidente determine o motivo terminal. `tests/test_objective_conditions.py:137-145` pré-carrega o evento e não cobre a ordem integrada de `EpisodeRunner.step`; nenhum cenário físico foi executado nesta fase.

**Comportamentos conformes observados neste escopo:** o fluxo A→B padrão lido omite `GoalVectorSensor` e os raios ignoram o objetivo; a repetição por terceira entrada de célula não aplica automaticamente -30; interações relevantes sem deslocamento são reconhecidas no contador de inatividade; colisões não são automaticamente convertidas em `path.wrong`; o tick registra observação/ação, efeitos do ambiente, eventos, score e experiência.

## Fase 3 — Sensores, observações e plano individual

**Resultado:** dois achados classificados como violações comprovadas e um risco arquitetural. O perfil populacional A→B filtra sensores explícitos de objetivo, mas outros caminhos de execução não herdam necessariamente essa proteção.

### SEN-01 — O executor A→B de indivíduo único fornece detecção local de B pelos raios

**Classificação:** Violação comprovada. **Gravidade:** Média.
**Regra:** `REGRAS_DO_PROJETO.md:12-13` proíbe fornecer posição, direção, distância ou informação equivalente sobre o objetivo.

O executor `examples/run_single_goal.py:28-48` cria a fase de referência e inicia `EpisodeRunner.run_brain` diretamente, sem o filtro aplicado pela fábrica populacional. A fase cria B como zona circular (`examples/reference_maps.py:261-285`). A suite padrão inclui RaySensor com `ignored_entity_types` vazio (`domain/sensors.py:310-390`); ao entrar no alcance, os raios incluem a zona `goal` e codificam sua categoria como 3 (`sensors.py:691-703`). A distribuição angular dos raios informa localização relativa e distância local. O filtro de goal existe em `run_a_to_b_population.py:268-285`, mas não no executor single-goal nem no carregamento geral de fases.

**Comportamento esperado:** ocultar B de todos os sensores em todos os caminhos A→B, incluindo raios padrão e configuração explícita de sensores.

**Lacuna de teste:** `tests/test_example_run_a_to_b_make_life.py:129-169, 211-225` cobre o filtro da fábrica populacional; `tests/test_example_run_single_goal_main.py:80-84` verifica topologia, não ocultação; `tests/test_ray_sensor_geometry.py` cobre geometria genérica, não a categoria `goal`.

### OBS-01 — A observação persistida pode não ser a entrada que produziu a ação

**Classificação:** Violação comprovada. **Gravidade:** Média.
**Contrato:** `docs/ENGINE.md:345-347` estabelece que o registro do episódio armazena o vetor efetivamente usado na decisão; a rastreabilidade da transição é necessária para análise/reprodução.

No A→B populacional, a decisão de publicação coletiva está habilitada (`run_a_to_b_population.py:258-267`). `EpisodeRunner._compute_observation` acrescenta um indicador quando há publicação pendente (`episode.py:387-391`). `observe` fornece esse vetor ao cérebro e o trace conserva `NetworkTrace.inputs` (`episode.py:1053-1091`; `domain/brain.py:40-53, 99-145`). Ainda dentro de `decide`, a resolução da publicação remove a pendência e invalida o cache (`episode.py:1763-1797, 1853-1877`). Depois, `step` recalcula e registra a observação posterior à remoção em `record_observation` e `ExperienceStep` (`episode.py:519-540, 2040-2089`). Com uma pendência, o indicador pode ser 1 no vetor neural e 0 no vetor persistido para o mesmo tick.

**Impacto:** trace, observação registrada e experiência podem atribuir a ação a estados distintos, degradando reprodutibilidade e interpretação do aprendizado.

**Lacuna de teste:** `tests/test_collective_flags.py:80-95` testa o indicador e a limpeza da fila, mas não compara o trace do cérebro com o registro e a experiência na sequência completa `observe → decide → step`.

### SEN-02 — Snapshot do raio não preserva a exclusão de `goal`

**Classificação:** Risco arquitetural. **Gravidade:** Baixa.

A fábrica A→B adiciona `goal` a `RaySensor.ignored_entity_types` (`run_a_to_b_population.py:274-276`). Porém, `domain/individual_snapshot.py:59-99, 130-178, 213-240` serializa/restaura os parâmetros do sensor sem preservar esse campo; a instância restaurada usa a lista vazia padrão. Caso esse snapshot seja reinstalado em um mundo que contenha B, os raios voltariam a detectá-lo. Não foi encontrado consumidor automático que reconecte esse snapshot ao executor A→B; por isso o achado é condicional, não violação do caminho padrão.

**Lacuna de teste:** não foi localizado round-trip de `IndividualSnapshot` que verifique a preservação de `ignored_entity_types`.

**Comportamentos conformes observados neste escopo:** a fábrica populacional A→B remove `GoalVectorSensor`, faz raios ignorarem `goal` e exclui `goal` dos alvos do `ProximitySensor`; o mapa individual/plano consultados usam posição e história próprias, sem marcação de B; o plano contextual avalia a ação já escolhida e não a substitui; a rede neural recebe vetor numérico e o trace preserva suas entradas; não encontrei memória/replay ativo no construtor A→B examinado.

**Prioridades sugeridas:** (1) centralizar a sanitização anti-goal em todos os caminhos de observação; (2) registrar um snapshot imutável da entrada neural para trace, observação e experiência; (3) preservar a configuração de exclusão no snapshot de sensores; (4) esclarecer e testar o escopo de `ObservationMask` quando entradas adicionais são anexadas.

## Validação de testes executada até aqui

O ambiente inicial não tinha `pytest`. A suíte foi executada após instalar pytest 9.2.0 em um ambiente virtual temporário em `/tmp`, sem instalar dependências no repositório. O comando foi `PYTHONPATH=src python -m pytest -ra -p no:cacheprovider tests`, com caches Python redirecionados para `/tmp`.

- Suíte completa: **2.198 aprovados, 0 reprovados**, em **69,11 s** pelo resumo do pytest (71 s pelo relógio de shell). O sumário `-ra` não reportou testes ignorados nem avisos; não discriminou subtests.
- Testes dirigidos: `test_penalty_regime.py`, `test_exploration_pressure.py`, `test_example_run_a_to_b_make_life.py`, `test_world_boundary_sensor.py`, `test_objective_conditions.py` e `test_episode_time_limit.py`: **72 aprovados e 5 subtests aprovados**, em **2,04 s** pelo pytest (4 s pelo relógio de shell).
- A aprovação da suíte confirma apenas que os testes implementados passaram; não elimina as contradições normativas MOV-01/MOV-02 nem prova que os caminhos não cobertos estão conformes.
- `git status --short` permaneceu limpo na `main` após as execuções. Não foi feito build Android/JUnit nem benchmark em aparelho.

## Registro de publicações

| Publicação | Fases incluídas | Commit da branch | Estado |
|---:|---|---|---|
| 1 | Fase 1 | `82269c704526d4fdb816d33ee7379e84dff602f9` | Enviada |
| 2 | Fase 2 | `0da93bcbc9484af1b9deca44532713a01637374b` | Enviada |
| 3 | Fase 3 | Este commit | Enviada nesta atualização |
