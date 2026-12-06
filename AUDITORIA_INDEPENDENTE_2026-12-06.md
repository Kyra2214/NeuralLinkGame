# Auditoria técnica independente — NeuralLinkGame

**Estado:** concluída — 13 de 13 fases; conclusões limitadas pelas evidências e ressalvas abaixo.
**Referência auditada:** branch `main`, commit `6dca6f508348ecd5dc6e530e23a003e7b44c3250`.
**Branch de publicação do relatório:** `audit/neural-link-game-6dca6f5`.
**Escopo desta branch:** somente este documento; o código da `main` auditada não foi alterado.

A auditoria foi continuada sobre o código do commit fixado, preservando as publicações anteriores. A conclusão não significa aprovação integral: cada afirmação permanece delimitada pelas evidências, pelo escopo inspecionado e pelas limitações experimentais registradas. Classificações: **Conforme**, **Violação comprovada**, **Parcialmente conforme**, **Risco arquitetural** e **Não verificável**.

## Plano e andamento — 13 fases

Há 12 revisões estáticas especializadas, seguidas por validação e síntese ponta a ponta. O estado é atualizado a cada publicação nesta branch.

| Fase | Escopo | Estado após a conclusão da Fase 13 |
|---:|---|---|
| 1 | Leitura integral da documentação e contratos oficiais | **Publicada** no commit `82269c704526d4fdb816d33ee7379e84dff602f9` |
| 2 | Movimento, mundo, física, missão e ciclo do episódio | **Publicada** no commit `0da93bcbc9484af1b9deca44532713a01637374b` |
| 3 | Sensores, observações, planejamento individual e interface cérebro–ação | **Publicada** no commit `cdc619928ddd70052b15690d02d17fc9478a32e8` |
| 4 | Exploração, pressão exploratória, repetição, curiosidade e inatividade | **Publicada** no commit `cdc619928ddd70052b15690d02d17fc9478a32e8` |
| 5 | Descobertas, conhecimento espacial/global e memória coletiva/herdada | **Publicada** no commit `cdc619928ddd70052b15690d02d17fc9478a32e8` |
| 6 | Pontuação, métricas, ranking e seleção evolutiva | **Publicada** no commit `cdc619928ddd70052b15690d02d17fc9478a32e8` |
| 7 | Evolução populacional, reprodução, herança genética e diversidade | **Publicada** no commit `e46e3c2592310af4a61909da72ec9ccdde6b039f` |
| 8 | Persistência, checkpoints, restauração e isolamento de experimentos | **Publicada** no commit `b7f864eddb5d4631d185f945d792a56ad6d3104c` |
| 9 | Executor A→B e integração real ponta a ponta | **Publicada** no commit `1e068646d3e3084990ba6a7a795678ef748fd718` |
| 10 | Serviço, execução ao vivo, recuperação e compatibilidade de regimes | **Publicada** no commit `a21f69de591443a704dc002281bc2363ccef7dfd` |
| 11 | Cooperação, mensagens, currículo e generalização | **Publicada** no commit `c5e05644c6f2596d80fb09290a943ae1c243fd99` |
| 12 | Configurações, CLI, exemplos secundários e módulos auxiliares | **Publicada** no commit `46fcb9b1a92a4c40fd3042a34a9c20472f25b1fe` |
| 13 | Execução da suíte completa e testes direcionados; consolidação final de evidências, limitações e prioridades | **Concluída nesta publicação final** |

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

## Fase 4 — Exploração, pressão, repetição, curiosidade e inatividade

**Resultado:** dois achados classificados como violações comprovadas, duas conformidades parciais e dois riscos. A análise rastreou o episódio integrado, o classificador de descobertas, a memória coletiva, o executor populacional e os módulos puros de repetição, pressão e curiosidade. A existência de testes unitários aprovados não foi tratada como prova automática do comportamento ponta a ponta.

### EXP-01 — Descoberta global validada não reinicia a pressão exploratória no fluxo de duas fontes

**Classificação:** Violação comprovada. **Gravidade:** Alta.
**Regra:** `REGRAS_DO_PROJETO.md:42-46` exige pressão somente por intervalo sem nova descoberta global válida; uma descoberta válida deve reiniciar o relógio dessa pressão.

No episódio, `engine/episode.py:1979-2003` chama o classificador e, quando há verificador, define `is_new` como `classified_as_new and independently_validated`. A primeira evidência da mesma célula é candidata e ainda não validada; a segunda fonte pode promover o registro, mas o classificador retorna `False` porque o registro já existia. O caminho que chama `ExplorationPressureTracker.record_green` está condicionado a `is_new` em `engine/episode.py:2041-2059`. Assim, a promoção por duas fontes não chama `record_green` em nenhuma das duas observações.

Isso contradiz o contrato porque uma descoberta espacial global efetivamente validada não zera `steps_since_green` nem `penalties_applied`. A vida em regime `legacy` pode receber `exploration.pressure` mesmo após a validação da descoberta. A reprodução estática do fluxo da `CollectiveMemory` confirmou a sequência `first_classified=True`, validação ausente na primeira fonte, `second_classified=False`, validação presente na segunda fonte e recompensa pendente para o primeiro autor; a classificação usada pelo episódio não expõe a promoção como `is_new=True`.

**Lacuna:** não existe teste integrado que conecte duas fontes reais a `EpisodeRunner.report_discovery`, verifique `record_green`, o reset do tracker e a ausência de pressão indevida posterior. `tests/test_exploration_pressure.py:44-89` cobre o tracker diretamente, não a sua integração com a validação coletiva.

### EXP-02 — A estagnação populacional não reconhece a descoberta validada tardiamente

**Classificação:** Violação comprovada. **Gravidade:** Média.
**Regra:** a pressão e a resposta de exploração devem refletir descoberta global válida; a ausência de nova descoberta não pode ser inferida quando a memória coletiva já promoveu uma descoberta.

`examples/run_a_to_b_population.py:668-678` atualiza `last_discovery_round` somente para eventos `discovery.new` que contenham `metadata.consequence.cell`. A promoção por duas fontes ocorre como evento conhecido no ciclo de validação, enquanto a recompensa posterior aplicada em `examples/run_a_to_b_population.py:171-207` cria um evento `discovery.new` de `late_validation` apenas com `record_id` e sem célula. Portanto, a promoção validada não atualiza `last_discovery_round`. Em `:747-750`, `stagnant_rounds` pode crescer indevidamente até acionar mutação mais forte e injeção aleatória (`>=500` rodadas), apesar de existir uma descoberta global validada.

**Lacuna:** não foi localizado teste que conecte a promoção da `CollectiveMemory` a `last_discovery_round` e aos efeitos de estagnação do executor. Não foi executado experimento populacional para medir esse caminho.

### EXP-03 — Regimes de penalidade tornam exploração, inatividade e pressão não universais

**Classificação:** Parcialmente conforme; risco de política. **Gravidade:** Média.

`EpisodeRunner` inicia em `legacy` (`engine/episode.py:239, 264-267`), mas o executor A→B seleciona `contextual` por padrão (`examples/run_a_to_b_population.py:432-433, 461-462`). Em `engine/episode.py:701-731`, tanto a penalidade de inatividade `-50` quanto a pressão `-10` só são aplicadas no regime `legacy`; o regime contextual mantém o planejamento D9, mas desliga essas duas punições. Isso é coerente com D10 em `docs/PROJECT.md:2217-2219`, porém diverge da leitura literal e geral de `REGRAS_DO_PROJETO.md:27-46` se essas regras forem consideradas obrigatórias sem a exceção operacional documentada. A coexistência exige validação explícita por consumidor e não deve ser confundida com conformidade universal.

### EXP-04 — D9 está integrado, mas depende de configuração externa ao executor genérico

**Classificação:** Parcialmente conforme. **Gravidade:** Média.

Quando `contextual_planning_enabled` está ativo, `engine/episode.py:581-584, 982-1021` conecta o `IndividualPlanner`, `RepetitionTracker` e `ContextualPlanning`. `evolution/repetition.py:94-170` protege célula inédita, informação nova, plano coerente, obstrução e célula fora da janela; `evolution/planning.py:210-248` exige dez repetições comprovadas consecutivas. A fábrica A→B habilita os recursos, mas o `EpisodeRunner` genérico começa com planejamento contextual desativado. Consumidores que o instanciam diretamente não recebem automaticamente a política D8/D9; a conformidade depende do chamador preservar a configuração correta.

### EXP-05 — Curiosidade mede novidade estatística, não exploração útil

**Classificação:** Risco arquitetural, não uma violação normativa comprovada. **Gravidade:** Média.

`evolution/curiosity.py:20-113` quantiza observações, ações e próximas observações a uma casa decimal e mantém contagens globais. O executor A→B observa cada transição em `examples/run_a_to_b_population.py:644-664`; a curiosidade é usada como desempate depois do score em `:630-642` e acrescenta menos de um ponto à qualidade do `BehaviorArchive` em `evolution/behavior_archive.py:54-67`. O sinal não entra na decisão neural nem prova investigação semântica, retenção, reutilização ou melhoria causal. Isso é compatível com a separação documental entre curiosidade e descoberta, mas continua sem validação comportamental.

### EXP-06 — API pública ainda permite aplicar -30 por contagem sem proteção contextual

**Classificação:** Risco arquitetural. **Gravidade:** Média.

O caminho integrado do episódio mantém a penalidade de terceira entrada suspensa (`engine/episode.py:557-580`), e não foi localizado consumidor de produção para ela. Porém, `domain/scoring.py:129-137` ainda expõe `ScoreTracker.apply_repeated_cell_penalty`, que aplica `policy.repeated_cell` quando `visit_count == 3` sem receber qualquer evidência contextual. Um consumidor futuro pode chamar a API com base apenas na contagem, contrariando `REGRAS_DO_PROJETO.md:21-25`. Os testes que exercitam essa API isoladamente demonstram o contrato técnico antigo, não a proteção normativa exigida.

**Comportamentos conformes observados neste escopo:** o ranking não usa distância até B para julgar exploração (`evolution/evaluation.py:46-54`); inatividade considera deslocamento, comando e interações relevantes (`engine/episode.py:678-709`); repetição contextual distingue laço, obstrução, novidade e informação; troca de plano não apaga automaticamente a sequência improdutiva; o tracker de pressão tem janela inicial, limiar derivado e reset direto; `CuriosityArchive` não recebe coordenadas do objetivo nem mapa espacial e não possui interruptor de desativação.

**Prioridades sugeridas:** (1) separar explicitamente “registro novo” de “descoberta promovida/validada” e reiniciar a pressão somente após a validação global; (2) propagar a promoção validada, incluindo célula e rodada, para `last_discovery_round`; (3) definir um contrato único para regimes e impedir que consumidores selecionem combinações incompatíveis sem registro; (4) encapsular ou exigir evidência contextual na API de `-30`; (5) executar cenário integrado de duas fontes, pressão, estagnação e seleção antes de concluir conformidade.

## Fase 5 — Descobertas, conhecimento espacial/global e memória coletiva/herdada

**Resultado:** duas violações comprovadas de gravidade alta, duas conformidades parciais/riscos de gravidade média e dois pontos não verificáveis. Foram rastreados o identificador canônico de descobertas, a validação por duas fontes, as reivindicações de +2, o mapa individual, a memória coletiva, o chat/overlay e a consolidação da herança. A inspeção não tratou a existência de testes de contrato como prova de preservação ou aprendizagem ponta a ponta.

### MEM-01 — A deduplicação espacial não é global por célula

**Classificação:** Violação comprovada. **Gravidade:** Alta.
**Regra:** `REGRAS_DO_PROJETO.md:58-66` concede +2 somente ao primeiro descobridor global válido e 0 quando a informação já existe na memória coletiva.

`engine/episode.py:523-527, 562-577` usa `decision_context_id` ao reportar `spatial-cell:<x>:<y>`. Em `memory/collective_memory.py:355-361`, o `record_id` é derivado de `phase_id`, revisão, `context_id` e `discovery_id`. Assim, a mesma célula espacial em `ctx-a` e `ctx-b` gera registros distintos e pode receber duas classificações de novidade e duas reivindicações potenciais, embora represente a mesma célula global.

Uma reprodução mínima com a biblioteca padrão confirmou `True` para as duas chamadas de `spatial-cell:1:2` em contextos diferentes e dois registros na memória. O contexto pode ser relevante para descobertas semânticas, mas a identidade de uma célula espacial usada para o bônus global não pode mudar com o contexto de decisão sem uma regra explícita de escopo. O comportamento contradiz a deduplicação global exigida para células.

**Lacuna:** não há teste que reporte a mesma célula com dois `decision_context_id` e exija um único registro, uma única autoria e um único +2.

### MEM-02 — A reivindicação de +2 pode ser atribuída a uma evidência não elegível

**Classificação:** Violação comprovada. **Gravidade:** Alta.
**Regra:** `docs/PROJECT.md:437-445` exige duas fontes elegíveis e atribui a reivindicação única à primeira evidência elegível; relatos explicitamente não elegíveis não podem contar como confirmação nem receber a recompensa. `REGRAS_DO_PROJETO.md:60-62` reserva o bônus ao primeiro descobridor global válido.

`memory/collective_memory.py:431-465` conta apenas evidências com `independent_confirmation=1` para promover o registro. Porém, quando `was_candidate` fica verdadeiro, `:503-515` cria a reivindicação selecionando a primeira linha de `discovery_evidence` por `recorded_at, evidence_id`, sem filtrar `independent_confirmation`. Uma evidência inicial com `validated=False`, incompleta e não elegível pode, portanto, ser escolhida como autora do +2 quando duas fontes posteriores promovem o registro.

A reprodução com um relato inicial `unverified` sem `state/action/consequence`, seguido de duas fontes válidas, confirmou `validated=True` para o registro, mas a reivindicação pendente foi atribuída a `unverified`. Isso é uma violação direta de autoria e recompensa, ainda que a promoção por duas fontes em si funcione.

**Lacuna:** o teste `tests/test_collective_discovery_two_source_validation.py:59-101` verifica o payload promovido, mas não verifica que a recompensa é atribuída à primeira evidência elegível; não há cobertura equivalente no executor real, em importação ou com empates temporais.

### MEM-03 — A validação é parcialmente protegida, mas a integridade depende do chamador e dos caminhos de importação

**Classificação:** Conformidade parcial; risco arquitetural. **Gravidade:** Média.

`EpisodeRunner.report_discovery` exige `state`, `action` e `consequence` em `engine/episode.py:1967-1977`. A `CollectiveMemory` também recusa confirmação elegível sem essas evidências (`memory/collective_memory.py:346-352`) e `set_validation` exige duas fontes. Entretanto, o caminho `validated=False` aceita relatos incompletos por desenho, enquanto `import_json` e a consolidação fazem suas próprias promoções (`memory/collective_memory.py:809-1124`). O resultado é seguro apenas quando cada caminho preserva a distinção entre relato, evidência elegível e confirmação independente; MEM-02 demonstra que a própria criação da recompensa não mantém essa distinção.

### MEM-04 — Herança e persistência estrutural não comprovam disponibilização espacial ponta a ponta

**Classificação:** Risco arquitetural. **Gravidade:** Média.

O fluxo A→B carrega herança em `examples/run_a_to_b_population.py:239-247`, conecta as memórias e overlays em `:371-404`, e consolida antes de limpar o slot em `:783-816`. `PopulationMemoryManager` preserva referências, evidências e origem. Contudo, não foi demonstrado um cenário de falha/restart entre observação, consolidação e nascimento que prove atomicidade comportamental, nem um teste focado que mostre uma descoberta espacial herdada chegando à observação neural no mesmo caminho validado para contexto semântico e habilidade.

### MEM-05 — O canal espacial legado possui contratos divergentes

**Classificação:** Conformidade parcial; risco de política. **Gravidade:** Média.

`WorldKnowledgeMemory` recusa novas mensagens `area-discovery` em `memory/world_knowledge.py:798-802`, enquanto `SemanticKnowledgeMemory` ainda interpreta esse tipo legado (`memory/semantic_knowledge.py:115-118`). Não foi demonstrado vazamento novo de coordenadas no caminho atual, e a sanitização de chat remove comandos, posições e rotas; porém, consumidores diferentes mantêm semânticas divergentes para o mesmo tipo de mensagem. Isso dificulta afirmar que a política de não expor mapa é uniforme em todos os fluxos.

### MEM-06 — Retenção estrutural não permite concluir aprendizagem, reutilização ou generalização

**Classificação:** Não verificável. **Gravidade:** Alta.

Os bancos, referências, overlays e snapshots demonstram persistência e separação de canais, mas não provam que o conhecimento herdado melhora decisões, é reutilizado em mapas novos ou permanece correto após mudanças de fase. `docs/PROJECT.md:1215-1239` e os próprios limites documentais mantêm a validação comportamental como pendente. Não há evidência experimental suficiente para responder, nesta fase, se memória coletiva/herdada produz aprendizagem efetiva.

**Comportamentos conformes observados neste escopo:** a validação automática exige duas fontes individuais distintas; repetição do mesmo indivíduo e relato não elegível não contam como segunda confirmação; reivindicações são idempotentes; `query_for_agent` filtra registros não validados; o mapa global do observatório não é consultado pelos sensores; overlays semânticos são somente leitura; o chat sanitiza coordenadas, comandos e rotas; a herança preserva origem e evidência e a limpeza ocorre depois da consolidação no fluxo nominal.

**Prioridades sugeridas:** (1) separar identidade global de célula da identidade contextual de evidência; (2) filtrar `independent_confirmation=1` ao escolher o autor da recompensa; (3) adicionar testes de duas fontes com relatos não elegíveis, contextos distintos, importação e promoção tardia; (4) executar crash/restart entre consolidação e nascimento; (5) validar a entrada neural de descobertas herdadas; (6) unificar ou remover o tratamento legado de `area-discovery`.

## Fase 6 — Pontuação, métricas, ranking e seleção evolutiva

**Resultado:** quatro riscos/lacunas e conformidades importantes foram confirmados; não foi encontrada nesta fase uma nova violação normativa comprovada no fluxo integrado de seleção. A análise rastreou os eventos de score, métricas de episódio, modos de ranking, seleção de sobreviventes, elitismo, recompensas tardias e consumidores reais no coordenador populacional. O código foi confrontado diretamente com o commit `6dca6f508348ecd5dc6e530e23a003e7b44c3250`; os testes existentes não foram tratados como prova automática.

### SCO-01 — A API pública de repetição ainda permite -30 sem evidência contextual

**Classificação:** Risco arquitetural. **Gravidade:** Média.

`domain/scoring.py:129-137` expõe `ScoreTracker.apply_repeated_cell_penalty` e aplica `policy.repeated_cell` quando `visit_count == 3`. A assinatura exige apenas célula, contagem e tick; não exige plano, histórico recente, resultado, interação ou qualquer evidência de repetição improdutiva. Uma reprodução com a biblioteca padrão confirmou `score == -30` e um evento `cell.repeated` contendo somente célula e contagem.

O fluxo integrado não chama essa API: `engine/episode.py:557-580` registra a terceira entrada, mas suspende expressamente a penalidade por contagem isolada e delega repetição comprovada à D9. `git grep` no `src` do commit fixado encontrou apenas a própria definição da API. Portanto, não há violação integrada comprovada nesta evidência; permanece o risco de um consumidor futuro aplicar a punição contrariando `REGRAS_DO_PROJETO.md:21-25`.

### SCO-02 — `path.wrong` é pontuável, mas não possui produtor real no núcleo auditado

**Classificação:** Conformidade parcial / lacuna de integração. **Gravidade:** Média.

`ScoreTracker.consume` pontua `path.wrong` somente quando o payload identifica o indivíduo (`domain/scoring.py:90-92`), e `EpisodeRunner.report_wrong_path` fornece uma API explícita para emitir o evento (`engine/episode.py:2093-2119`). Porém, a busca no `src` do commit fixado encontrou apenas a definição de `report_wrong_path`, sem chamada produtora. Assim, `wrong_paths` tende a permanecer zero salvo chamada externa explícita, e o ranking não recebe essa evidência em um caminho automático demonstrado.

Isso não autoriza converter colisões em caminho errado: `collision.resolved` apenas incrementa `metrics.collisions` (`domain/scoring.py:96-100`), em conformidade com a regra que separa colisão física de erro semântico. O ponto que não foi demonstrado é a integração de um produtor legítimo de `path.wrong`; não há base para declarar que o sistema automaticamente reconhece caminhos improdutivos.

### SCO-03 — O modo histórico score-first continua padrão e pode privilegiar recompensa global

**Classificação:** Risco arquitetural / decisão de política. **Gravidade:** Média.

`EvolutionCoordinator` cria `PopulationEvaluator` com `ranking_mode="score"` por padrão (`evolution/coordinator.py:75-83`). Nesse modo, `PopulationEvaluator` ordena pela tupla `(score, *tail)` (`evolution/evaluation.py:246-249`), de modo que um score bruto maior decide antes de conclusão, descoberta individual, células distintas e demais métricas locais. Como `discovery.new` e `exploration.pressure` dependem da memória global, um indivíduo pode ganhar prioridade por uma recompensa global que não é estacionária entre gerações.

Existe uma alternativa explícita: `ranking_mode="stable"` usa `reevaluable_fitness` (`evaluation.py:235-249`), sem distância ou direção até B; `stable_score` e o score bruto são mantidos como diagnóstico/relatório. A reprodução confirmou os defaults `PopulationEvaluator().ranking_mode == "score"` e `SelectionPolicy().elite_count == 1`. Isso caracteriza risco de alinhamento e não uma violação comprovada, porque o projeto documenta `score` como modo histórico e oferece o modo estável para o consumidor que o selecionar.

### SCO-04 — A evidência de recompensa tardia entra antes da avaliação, mas a cobertura ponta a ponta é insuficiente

**Classificação:** Conformidade parcial; não verificável quanto à seleção em todos os casos. **Gravidade:** Média.

`EvolutionCoordinator.complete_generation` chama `apply_pending_discovery_rewards` antes de avaliar a população (`coordinator.py:418-420`). O método atualiza o histórico do membro, o `ScoreTracker` quando o episódio correspondente ainda está presente e o repositório episódico (`coordinator.py:170-217`), com idempotência por `record_id` nos caminhos observados. Isso preserva a intenção de incorporar a confirmação global antes da seleção.

Contudo, não foi executado um cenário completo que conecte candidato inicial, confirmação independente, promoção, recompensa tardia, membro ainda presente/removido e ranking subsequente. Também não há validação automatizada disponível neste ambiente para provar todos os caminhos de persistência e restauração. A ordem no coordenador é evidência de integração nominal, não prova de correção ponta a ponta em casos de fronteira.

### Conformidades observadas

- `ScorePolicy` mantém `+2`, `0`, `-1`, `-30` e `-1` para descoberta nova, descoberta conhecida, caminho errado, repetição e morte (`domain/scoring.py:34-40`); `mark_completed` somente registra conclusão (`scoring.py:185-186`) e não inventa bônus numérico.
- Score e métricas permanecem separados: passos, tempo, distância, colisões, caminhos errados, mortes e conclusão são campos próprios (`scoring.py:43-62`).
- O ranking estável exclui `discovery.new` e `exploration.pressure` de `stable_score` (`evaluation.py:19-25`) e usa descobertas por identidade, células distintas, conclusão, sobrevivência, custos locais e novidade genética (`evaluation.py:33-80`). Não usa distância/direção até B.
- A seleção valida população/geração, exige um ranking completo e ordenado, e preserva o prefixo dos melhores indivíduos conforme a chave ativa (`selection.py:63-108`).
- A elite é clonada sem mutação e a linhagem é registrada (`breeding.py:91-145`); portanto, no modo estável, a elite segue a avaliação estável, e no modo histórico segue o score-first.
- O ranking e a política de seleção são persistidos nos metadados/checkpoints e restaurados pelo coordenador (`coordinator.py:304-334, 624-640`).

### Inconsistências documentais registradas, sem tratá-las como defeitos de implementação

`docs/F1A1_STABLE_FITNESS.md:12-18` descreve `stable_score` como parte da chave, enquanto `docs/F1A3_REEVALUABLE_SELECTION.md:12-22` e o código atual o tratam como diagnóstico, deixando `reevaluable_fitness` como chave efetiva. `F1A4_STABLE_ELITISM.md:6-10` é coerente com o código e com `elite_count=1`, mas outras fotografias históricas/documentos citam elitismo desativado. Há também registros divergentes sobre o regime padrão do executor A→B. Esses conflitos exigem saneamento documental; não foram convertidos em violações do commit auditado porque os contratos mais recentes e os metadados efetivos descrevem o comportamento atual.

**Lacunas prioritárias:** (1) substituir a API de `-30` por uma operação que exija evidência contextual, ou encapsulá-la para impedir uso por contagem; (2) adicionar um produtor e teste integrado para `path.wrong`, sem derivá-lo de colisões; (3) comparar `score` e `stable` em benchmark multi-seed, incluindo recompensa tardia e seleção; (4) testar confirmação tardia com episódios presentes, ausentes, persistidos e restaurados; (5) alinhar `F1A1`, `F1A3`, `F1A4`, `ENGINE.md` e históricos sobre a chave estável, elitismo e regime padrão.

## Fase 7 — Evolução populacional, reprodução, herança genética e diversidade

**Resultado:** não foi confirmada violação das regras normativas fundamentais nesta fase. A reprodução nominal é de um progenitor por descendente, com cruzamento deliberadamente desligado; a cópia elitista preserva parâmetros/topologia e as mutações são derivadas de seeds. Foi confirmado um risco de colisão de identidades entre populações distintas e uma lacuna na configuração pública do regime de mutação pelo coordenador. A qualidade comportamental da evolução e da distância genética permanece não verificável sem experimentos.

### GEN-01 — IDs da próxima população perdem a parte final do namespace

**Classificação:** Risco arquitetural. **Gravidade:** Média.

`evolution/breeding.py:62-64` constrói `next_population_id` como `g{generation}-{population_id[:28]}`. `PopulationFactory.create` aceita IDs de até 40 caracteres (`evolution/population.py:180-182`), mas `Population.__post_init__` verifica duplicatas de membros e cérebros apenas dentro da própria população (`population.py:50-62`). Portanto, duas populações válidas com o mesmo prefixo de 28 caracteres e sufixos distintos geram o mesmo ID para a população descendente e os mesmos IDs para todos os seus membros.

Uma reprodução integrada, usando duas populações de entrada com prefixo comum de 28 caracteres e sufixos `-A` e `-B`, produziu o mesmo `g1-…` e os mesmos IDs `individual-000/001`; os pais registrados eram diferentes. Isso pode confundir agregadores, relatórios, comparações ou consumidores que assumam identidade global do indivíduo. A colisão em um repositório/experimento concreto não foi demonstrada; por isso o achado é risco, não violação comprovada. Não foi encontrado teste que verifique unicidade entre populações distintas ou que garanta a preservação do namespace de origem.

### GEN-02 — A taxa de mutação não é parâmetro de primeira classe no coordenador

**Classificação:** Conformidade parcial / lacuna de integração. **Gravidade:** Baixa.

`PopulationBreeder` aceita `mutation_config` (`evolution/breeding.py:19-29`), mas `EvolutionCoordinator.__init__` não o expõe e instancia o breeder sem esse argumento (`evolution/coordinator.py:50-88`). O coordenador grava a configuração atual em metadados e a restaura de checkpoints (`coordinator.py:304-334, 438-447, 630-632`), mas o caminho público de construção do coordenador começa sempre com os defaults da mutação, salvo alteração direta do objeto interno `coordinator.breeder.mutation`. A mutação determinística funciona no breeder; o ponto é que um consumidor normal do coordenador não consegue declará-la pela API usada no exemplo oficial de evolução.

Isso reduz a capacidade de comparar/configurar regimes de mutação sem acoplar o chamador a um detalhe interno. A documentação reconhece os valores como experimentais e a decisão de cruzamento desligado como intencional (`docs/DECISIONS.md:229-246`; `docs/ENGINE.md:573-612`); não se classifica a ausência de crossover como defeito.

### GEN-03 — Diversidade genética é um proxy de parâmetros, sem evidência de diversidade funcional

**Classificação:** Risco arquitetural documentado, não violação normativa. **Gravidade:** Média.

`evolution/genome_distance.py:14-33` alinha parâmetros achatados por índice, preenche diferenças de comprimento com zeros e soma uma penalidade baseada na assinatura de topologia. Essa métrica alimenta a novidade genética do ranking e a escolha farthest-first (`evolution/evaluation.py:213-220, 227-249`; `evolution/diversity.py:65-99`). Em topologias heterogêneas, índices correspondentes podem representar conexões funcionalmente diferentes; distância elevada, portanto, não prova diversidade de comportamento nem que a escolha de progenitores evite convergência funcional. O próprio contrato de `ENGINE.md:584-610` a define como heurística de pesquisa e deixa sua qualidade/estabilidade para experimentos.

Não foi localizado benchmark executado que compare a métrica com equivalência funcional, diversidade de comportamento ou sucesso evolutivo. A diversidade ativa reduz concentração somente dentro do conjunto de sobreviventes e não recupera diversidade já perdida; essa limitação é prevista em `docs/ENGINE.md:552-556` e `docs/DECISIONS.md:232, 241`.

**Comportamentos conformes observados:** `PopulationBreeder` seleciona apenas entre sobreviventes; inicia a seleção de diversidade no sobrevivente melhor rankeado e adiciona progenitores por distância mínima ao conjunto já escolhido (`breeding.py:50-60`; `diversity.py:65-99`); descendentes não elitistas recebem um único `parent_id`, mutação de parâmetros e, se configurada, mutação topológica (`breeding.py:91-145`); a elite é clonada sem mutação e acompanha a ordem de ranking (`breeding.py:92-100`); seeds são validadas e usadas por `random.Random` para reprodução/mutação (`breeding.py:44-45, 91-115`; `mutation.py:49-75`; `topology.py:54-85`); o coordenador registra populações na genealogia antes e depois da reprodução (`coordinator.py:430-437`). A topologia experimental recusa remoção/poda que torne qualquer saída inalcançável (`topology.py:122-151, 172-182`).

**Cobertura e limites:** foram lidos `tests/test_multi_generation_progression.py`, `tests/test_evolvable_topology.py`, `tests/test_topology_mutation_edges.py`, `tests/test_heterogeneous_topologies.py` e o teste de interface cooperativa que exercita a reprodução. Eles cobrem progressão/elite, determinismo topológico, operações de borda e topologias heterogêneas, mas não validam identidade global entre populações nem equivalência funcional da distância genética. Os arquivos de topologia/heterogeneidade declaram testes reservados ou não executados. Nesta fase, `compileall` passou e foi executada a reprodução integrada curta que confirmou GEN-01; `pytest` não está instalado no ambiente atual. Nenhum benchmark evolutivo foi executado.

**Prioridades sugeridas:** (1) gerar IDs de descendentes sem truncamento ambíguo e testar colisões entre namespaces; (2) expor `MutationConfig` no coordenador e persistir/restaurar o mesmo valor pelo fluxo público; (3) executar comparações multi-seed entre mutação paramétrica, mutação topológica, diversidade genética e diversidade comportamental antes de tratar a heurística como evidência de exploração evolutiva.

## Fase 8 — Persistência, checkpoints, restauração e isolamento de experimentos

**Resultado:** os checkpoints de geração e o diário de recuperação validam identidade/integridade e usam publicação atômica; o serviço observado separa diretórios por experimento. Foi identificado um risco de concorrência na atualização do manifesto do `ExperimentRepository`, distinto da publicação atômica de checkpoints. Nenhum teste foi executado nesta fase.

### PER-08-01 — Gravações concorrentes podem perder atualizações do manifesto

**Classificação:** Risco arquitetural. **Gravidade:** Média.

Em `lab/repository.py:71-74, 228-231`, `record_generation` lê o manifesto atual, acrescenta uma geração e grava o manifesto atualizado. A gravação passa por `_write_json` (`:477-481`) e `_write_text` (`:422-430`), que usa o mesmo nome temporário determinístico para cada escritor e substitui o arquivo, sem lock. Duas chamadas concorrentes para o mesmo experimento podem ler a mesma versão antiga e a última publicação perder a referência à geração adicionada pela outra; a disputa pelo temporário compartilhado também pode fazer uma escrita falhar. Os dados de geração/sidecars podem ficar no disco sem constar em `manifest['generations']`, usado por `history`/exportação (`:278-293, 371-399`).

Não foi demonstrada concorrência no uso serial de um único coordenador nem a ocorrência de perda em uma execução concreta. Por isso, a evidência sustenta um risco condicional, não uma falha observada no caminho serial. `tests/test_experiment_repository.py` cobre gravação/leitura serial e conteúdo imutável, mas não concorrência de `record_generation` nem consistência do índice após escritores simultâneos.

**Comportamentos conformes observados:** o repositório de checkpoints valida IDs, grava temporariamente no mesmo diretório, sincroniza e publica sem sobrescrita (`persistence/generation_checkpoint_repository.py:19, 90-130`; `persistence/atomic_publish.py:51-99`); calcula SHA-256 e verifica digest, schema e fase/revisão antes de reconstruir a população (`generation_checkpoint_repository.py:89, 147-234`). `RunRecoveryJournal` valida o run ID, sincroniza arquivo/diretório e rejeita JSON/envelopes incompatíveis (`persistence/run_recovery.py:13-17, 104-150`). O checkpoint é, por contrato, fronteira de geração e recusa episódios já avançados (`generation_checkpoint_repository.py:45-51`). O serviço deriva checkpoints, journal e memória coletiva da raiz `runs/<experiment_id>` (`service/core_service.py:886-905`). São conformidades locais de desenho; não provam recuperação após falha real de filesystem ou execução concorrente do manifesto.

**Cobertura e limites:** foram lidos `tests/test_persistence_evolution_gaps.py`, `tests/test_experiment_repository.py`, `tests/test_run_recovery.py`, `tests/test_run_recovery_failure_on_fresh_journal.py` e `tests/test_atomic_publish.py`, sem executá-los. A cobertura indicada inclui round-trip, digest/IDs, concorrência na publicação de checkpoints e recovery nominal, mas não a corrida do manifesto do repositório de experimentos. Nenhum teste ou crash controlado foi realizado nesta fase.

**Prioridade sugerida:** serializar gravações por experimento ou usar uma atualização transacional/atômica que detecte concorrência; adicionar teste concorrente que compare todos os sidecars existentes com as gerações listadas no manifesto após múltiplos escritores.

## Fase 9 — Executor A→B e integração real ponta a ponta

**Resultado:** não foi identificado novo achado estático sustentado no executor A→B dentro deste escopo. O caminho nominal conecta criação de vida, configuração de sensores/brain, execução do episódio, coleta de eventos, consolidação de memória e reprodução. Essa conectividade não demonstra eficácia de aprendizagem, sucesso de A→B, robustez a falhas ou conformidade universal; os achados publicados nas Fases 2–6 continuam válidos e não foram anulados por esta revisão.

**Integração nominal observada:** a fase de referência define start, goal e objetivo (`examples/reference_maps.py:261-303`). O executor configura as vidas, filtra `GoalVectorSensor`, manda o `RaySensor` ignorar `goal`, remove goal do alvo do `ProximitySensor`, dimensiona a interface neural e anexa o cérebro (`examples/run_a_to_b_population.py:259-333`). O laço principal liga `observe → decide → step`, registra curiosidade usando a observação base e coleta eventos de descoberta para métricas locais (`run_a_to_b_population.py:647-678`). Na vida encerrada, o fluxo nominal consolida memória antes da substituição e registra nascimento/linhagem (`:758-838`). O executor conecta o classificador/verificador de `CollectiveMemory`, a memória espacial e overlays de leitura; replay de decisão permanece desligado no caminho examinado (`:371-406`). Recompensas tardias são processadas por rodada e há proteção de idempotência por `record_id` nos sumários de vida (`:165-207, 840-842`).

Esses pontos são evidências de integração de chamadas e configuração no código, não de que a descoberta validada sempre reinicia pressão ou atualiza estagnação: tais caminhos permanecem cobertos pelos achados EXP-01/EXP-02 da Fase 4. Da mesma forma, o filtro de objetivo observado no executor populacional não corrige, por si só, o caminho individual `run_single_goal.py` apontado por SEN-01.

**Cobertura e limites:** foram lidos `tests/test_example_run_a_to_b_main_loop.py`, `tests/test_example_run_a_to_b_helpers.py` e `tests/test_integration_consolidation.py`, sem execução. Os testes do laço são parcialmente mockados; os testes de consolidação verificam cenários dirigidos de vida/memória. Nenhum episódio populacional completo, benchmark multi-seed, crash/restart ou experimento de aprendizagem foi executado nesta fase. Não se declara conformidade ponta a ponta com base apenas na chamada entre módulos.

## Fase 10 — Serviço, execução ao vivo, recuperação e compatibilidade de regimes

**Resultado:** um defeito comprovado de recuperação no endpoint batch permite que uma população parcialmente executada permaneça reutilizável na sessão. O caminho live e a restauração após reinício têm fluxos explícitos de recovery; não se deve generalizar a eles o defeito batch nem usar sua proteção para certificar o endpoint batch.

### SRV-10-01 — A execução batch deixa população parcial reutilizável após falha

**Classificação:** Violação comprovada. **Gravidade:** Média.

`service/core_service.py:595-611` chama `session.coordinator.run_generation(...)` e só substitui `session.population` após retorno bem-sucedido. A fronteira geral `handle` captura a exceção (`core_service.py:161-172`), mas não restaura, invalida nem remove a sessão. `EvolutionCoordinator.run_generation` inicia a geração, roda o lote e, se a execução estiver incompleta ou exceder orçamento, registra a falha e lança `TimeoutError` (`evolution/coordinator.py:219-245`) sem restaurar a população de entrada. `PopulationRunner.run_batch` pode avançar ticks antes de parar por limite (`engine/population_runner.py:148-174`). Portanto, depois da resposta de erro, outra chamada na mesma sessão pode retomar a mesma população em estado parcial, em vez de reiniciar da fronteira íntegra do checkpoint.

Isso contradiz a fronteira de geração documentada/implementada para o coordenador, segundo a qual uma geração parcial não deve ser avaliada nem reproduzida. O resultado posterior pode depender de repetir a chamada após a falha e incluir vidas/ticks já parcialmente consumidos.

**Distinção entre caminhos:** a execução live trata erro/abort chamando recovery (`service/live_run.py:108-122, 287-295`; `service/core_service.py:633-637, 658-666`). O diário/checkpoint retoma a geração pela fronteira íntegra e reconcilia checkpoint já publicado após interrupção (`evolution/coordinator.py:521-553`). Essas proteções não são aplicadas pelo handler batch apontado acima.

**Lacuna de teste:** `tests/test_coordinator_run_generations_and_failure.py:144-183` verifica registro e propagação de falhas pelo coordenador, mas não o serviço mantendo a sessão parcial e aceitando chamada subsequente. `tests/test_core_service.py:133-148` cobre recuperação em nova instância após geração concluída; `tests/test_live_run.py:102-113` cobre abort live, não reuso de sessão batch após falha. Os testes foram lidos, não executados.

**Outras conformidades observadas:** `CoreService.handle_json` valida JSON/roteamento e serializa exceções como resposta de erro (`service/core_service.py:161-182`); o worker de threads só é criado quando solicitado, tem limite e é encerrado em `finally` (`engine/population_runner.py:83-102, 183-188`). O regime do episódio é validado, preservado em reset e registrado em metadados (`engine/episode.py:239, 488-496, 2198, 2264`). A inspeção não encontrou configuração de regime pelo serviço; portanto, não se presume que ele use automaticamente o regime contextual do executor A→B.

**Cobertura e limites:** inspeção estática e leitura de `tests/test_core_service.py`, `tests/test_live_run.py`, `tests/test_coordinator_run_generations_and_failure.py` e `tests/test_penalty_regime.py`. Nenhum teste, requisição de escrita, falha forçada, build Android/Chaquopy ou recovery real foi executado nesta fase. O defeito batch é sustentado pelo fluxo de chamada, sessão preservada e avanço parcial possível; os efeitos específicos em processo Android ou falhas de I/O não foram validados.

**Prioridade sugerida:** após falha batch, restaurar do checkpoint de entrada ou invalidar a sessão até recovery explícita; cobrir o caso com uma primeira chamada parcial/falha seguida de tentativa na mesma sessão, verificando que não se reutilizam ticks parciais.

## Fase 11 — Cooperação, mensagens, currículo e generalização

**Resultado:** não foi confirmada violação nas dimensões neurais, sincronização cooperativa, papéis ou retenção nominal analisados. Foi identificado um risco de interpretação no detector de overfitting: a ausência de coortes de avaliação externas pode produzir `overfitting_detected=false`, igual ao valor usado quando gaps medidos não ultrapassam o limite. A implementação estrutural não demonstra especialização, transferência ou generalização comportamental.

### CUR-11-01 — Falta de amostras externas pode ser interpretada como generalização satisfatória

**Classificação:** Risco arquitetural. **Gravidade:** Média.

`curriculum/generalization.py:69-97` representa taxas/gaps ausentes como `None`, mas define `overfitting_detected` por `any(gap > threshold for gap in gaps)`. Se `gaps` estiver vazio, o resultado é `False`. O relatório também expõe `sample_counts` (`:35-46, 97`), que permite a um consumidor atento identificar a insuficiência de dados, porém o booleano sozinho não diferencia “sem overfitting detectado com amostras suficientes” de “não havia comparação possível”.

No orquestrador, a coorte padrão é `training` quando `metadata.curriculum.cohort` está ausente, e a coorte `novel` é inferida apenas quando `novel_evaluation_map` é verdadeiro (`curriculum/orchestrator.py:308-320, 341-351`). Assim, uma execução pode produzir resultados apenas de treino. Um consumidor que leia somente `overfitting_detected` pode interpretar um resultado inconclusivo como ausência de overfitting; isso é risco de apresentação/consumo, não prova de que os contadores de amostra sejam ocultos nem violação já observada.

**Lacuna de teste:** `tests/test_generalization_evaluation.py` cobre a agregação de execuções por fase em `PopulationEvaluator`, não `OverfittingDetector` nem relatórios sem coortes externas. Não foi localizado teste que exija estado explícito “inconclusivo/insuficiente” quando `evaluation`/`novel` está vazio.

**Comportamentos conformes observados:** `CooperativeDecisionCodec` declara dimensões de entradas/saídas com papel e mensagens, e `PopulationFactory` rejeita dimensões incompatíveis (`cooperation/codec.py:12-14, 64-75`; `evolution/population.py:223-260`). O `PopulationRunner` sincroniza ticks e coleta decisões antes de publicar mensagens para o próximo tick (`engine/population_runner.py:203-263`); o bus limita capacidade, sequencia, filtra emissor/destinatário/canal e expiração (`cooperation/team.py:36-100`). A avaliação de papéis descreve diferenças sem alegar causalidade (`cooperation/roles.py:47-81`). O currículo preserva cérebro e interface neural ao trocar fase, deriva habilidades de objetivos concluídos e associa retenção a descendentes via genealogia (`curriculum/orchestrator.py:90-112, 208-262`; `curriculum/skills.py:99-142`; `curriculum/assessment.py:99-135, 368-400`). O split de dataset agrupa variantes pela fase-fonte antes de separar treino/avaliação (`curriculum/dataset.py:30-88`). Essas garantias estruturais não comprovam que os agentes aprendam papéis nem generalizem.

**Cobertura e limites:** foram lidos, sem execução, testes de bus/board, runner cooperativo, papéis, orquestração curricular, retenção/transferência e generalização. Não foram executados benchmarks ou experimentos pareados de retenção, transferência, papéis ou mapas inéditos. A configuração efetiva do bus/codecs nos consumidores de ponta a ponta foi tratada como dependência de integração, não como prova universal de cooperação.

**Prioridade sugerida:** representar explicitamente “inconclusivo por falta de amostras/coortes” no resultado do detector e nos consumidores; testar execução só-training, sem evaluation/novel e com amostras insuficientes. Validar depois com seeds pareados e fases externas representativas.

## Fase 12 — Configurações, CLI, exemplos secundários e módulos auxiliares

**Resultado:** não foi identificado desvio sustentado de defaults ou propagação para opções positivas nos exemplos examinados. Foi encontrada conformidade parcial de interface: limites não positivos são rejeitados pelo núcleo, mas os entrypoints `run_reference` e `run_single_goal` deixam a exceção escapar como traceback em vez de erro de uso conciso. Não é evidência de que um limite inválido seja aceito ou de que a configuração válida deixe de ser propagada.

### CLI-12-01 — Limite inválido escapa como traceback nos exemplos individuais

**Classificação:** Parcialmente conforme. **Gravidade:** Baixa.

`examples/run_reference.py:18-21, 28-32` e `examples/run_single_goal.py:23-33` parseiam `--max-steps` como inteiro e o passam à `SimulationConfig`. `core/config.py:22-28` rejeita valores não positivos por `ConfigurationError`; assim, a validação funcional do núcleo permanece ativa. Porém, os dois módulos chamam `main` diretamente (`run_reference.py:46-47`; `run_single_goal.py:74-75`) sem converter essa exceção em erro de argumentos conciso, diferentemente do tratamento de erros esperados no entrypoint geral `__main__.py:147-154`.

Os testes lidos demonstram rejeição de zero (`tests/test_example_run_reference_main.py:120-122`; `tests/test_example_run_single_goal_main.py:135-139`), mas não verificam a experiência do comando subprocess, mensagem legível nem código de saída definido. Portanto, a divergência é de apresentação/UX do CLI; não indica aceitação de configuração inválida nem execução com limite impróprio.

**Outras conformidades observadas:** `pyproject.toml:11-12, 30-33` declara Python ≥3.11, sem dependências runtime e com entrypoints explícitos. `core/config.py:22-36` valida seed, delta temporal, máximo de passos e duração. Os exemplos propagam seeds e limites aos respectivos runners/controladores (`run_reference.py:17-32`; `run_single_goal.py:23-47`). O gerador de exemplos não sobrescreve fases já existentes (`examples/__main__.py:15-48`); o renderizador espacial abre o SQLite em modo somente leitura e valida dimensões (`examples/render_spatial_map.py:15-18, 103-118, 339-369`). Essas leituras estáticas não substituem execução dos comandos.

**Cobertura e limites:** foram lidos `tests/test_cli_main.py`, `tests/test_cli_expected_errors.py`, `tests/test_examples_main.py`, testes dos entrypoints de referência/objetivo individual, renderizador e vetores de paridade. Nenhum teste, CLI, gerador, renderizador, build ou script auxiliar foi executado nesta fase. A inspeção foi estática e não valida comportamento Android ou de todos os módulos auxiliares em execução.

**Prioridade sugerida:** converter `ConfigurationError` em erro de argumentos uniforme nos entrypoints de exemplo e testar execução subprocess para `--max-steps <= 0`, incluindo mensagem e código de retorno; manter teste que comprova rejeição do valor no núcleo.

## Fase 13 — Suíte completa, testes dirigidos e síntese final

**Resultado:** a execução independente mais recente aprovou a suíte completa e a bateria dirigida. Experimentos pontuais reproduziram três achados de maior impacto e confirmaram o comportamento de CLI da Fase 12. Os resultados automatizados demonstram apenas os casos exercitados: não anulam violações fora da cobertura, nem provam aprendizagem, generalização ou confiabilidade em Android/produção.

### Execução automatizada

`pytest` 9.2.0 foi instalado em `/tmp/nlg-audit-phase13`, sem dependências ou alterações no repositório. A suíte completa foi executada com `PYTHONPATH=src`, caches Python em `/tmp` e `-p no:cacheprovider`:

- Suíte completa (`pytest -ra -p no:cacheprovider tests`): **2.198 aprovados, 0 falhas**, em **64,74 s**.
- Bateria dirigida: **198 aprovados, 0 falhas**, em **19,97 s**, nos arquivos `test_core_service.py`, `test_live_run.py`, `test_coordinator_run_generations_and_failure.py`, `test_generalization_evaluation.py`, `test_experiment_repository.py`, `test_example_run_reference_main.py`, `test_example_run_single_goal_main.py`, `test_multi_generation_progression.py`, `test_topology_mutation_edges.py`, `test_penalty_regime.py`, `test_exploration_pressure.py`, `test_example_run_a_to_b_make_life.py`, `test_world_boundary_sensor.py`, `test_objective_conditions.py` e `test_episode_time_limit.py`.

Nenhum teste foi criado ou alterado. A bateria dirigida executa testes existentes relacionados a esses fluxos; a verificação específica dos riscos abaixo foi feita também por sondas isoladas no código de referência, usando diretórios temporários fora do clone.

### Sondas de comportamento e evidências

- **SRV-10-01 — confirmado em execução controlada:** duas vidas foram criadas num experimento temporário com `max_population_steps=5`; `experiments.run_generation` retornou `TimeoutError`, embora os mundos tivessem avançado de `[0, 0]` para `[5, 5]`. A mesma sessão e o mesmo objeto `Population` permaneceram acessíveis em `service._sessions`. Isso reproduz estado parcial preservado no endpoint batch (`service/core_service.py:595-611`), consistente com o limite e o avanço de `engine/population_runner.py:148-174` e o tratamento de falha em `evolution/coordinator.py:219-245`.
- **PER-08-01 — confirmado sob concorrência controlada:** dois escritores sincronizados publicaram os arquivos de geração 0 e 1 no `ExperimentRepository`; ao final, ambos os arquivos existiam, mas o manifesto listava somente `[0]`. Nenhum escritor falhou. A sonda isolou o interleaving leitura-modificação-escrita de `lab/repository.py:71-74, 228-231`; é uma reprodução controlada da perda de atualização, não uma medição de frequência em produção.
- **CUR-11-01 — confirmado para entrada vazia:** `OverfittingDetector().evaluate(())` retornou `overfitting_detected=False`, as três taxas e os gaps como `None`, e contagens `training=0`, `evaluation=0`, `novel=0` (`curriculum/generalization.py:65-97`). O risco é semântico/de consumo: os contadores permitem detectar insuficiência, mas o booleano sozinho não o faz.
- **CLI-12-01 — confirmado em subprocesso:** `python -m neural_link_game.examples.run_reference --max-steps 0` e o equivalente `run_single_goal` encerraram com código 1 e traceback de `ConfigurationError` (“max_steps_per_episode deve ser inteiro positivo”). Portanto, o núcleo rejeita o valor, mas o formato de erro conciso de CLI não é fornecido por esses entrypoints.

### Síntese conclusiva — respostas ao escopo

1. **O motor respeita todas as regras oficiais?** Não é possível concluir conformidade global; há violações comprovadas contra regras explicitadas em `REGRAS_DO_PROJETO.md`. Entre elas estão a não aplicação de penalidades normativas no regime contextual no fluxo padrão (MOV-01/02), vazamento local de B pelos raios no executor individual (SEN-01), divergência entre a entrada neural e a observação persistida (OBS-01), falha no reset de pressão/estagnação após validação tardia (EXP-01/02) e inconsistências na identidade/recompensa de descobertas globais (MEM-01/02). O caminho populacional nominal sanitiza alguns sensores, mas essa proteção não é universal.
2. **Existem contradições entre módulos?** Sim. A auditoria registra conflitos entre regras gerais e regimes documentados/contextuais; validação de descoberta e atualização de pressão/estagnação; deduplicação espacial global e IDs contextualizados; classificação de evidência elegível e autoria do bônus; score-first e avaliação estável; e sinal booleano de overfitting versus amostras externas ausentes. Há ainda divergências documentais históricas sobre sensores, elitismo e defaults. A regra normativa primária prevalece, sem transformar desacordo documental isolado em defeito de código.
3. **Há comportamentos proibidos ainda ativos?** Sim, nos caminhos comprovados: o sensor de raios do executor single-goal pode identificar B; penalidades normativas ficam desligadas no regime contextual do A→B padrão; a promoção validada por fontes distintas pode não reiniciar pressão nem contagem de estagnação; e uma mesma célula em contextos diferentes pode ser tratada como descoberta nova, além de recompensa ser reivindicada por evidência não elegível. O evento `path.wrong`, por outro lado, não foi encontrado com produtor automático no núcleo; não se deve confundi-lo com colisão.
4. **As correções existentes funcionam em todos os fluxos?** Não há evidência para afirmar isso. O filtro de objetivo no executor populacional não corrige o executor individual; a recuperação live/restart não cobre o handler batch, cuja falha parcial foi agora reproduzida; testes de persistência serial não cobrem concorrência no manifesto. A suíte aprovada não substitui verificações para caminhos ausentes.
5. **Exploração, memória, avaliação e evolução são coerentes entre si?** Parcialmente na arquitetura nominal, não comprovadamente no comportamento sistêmico. Há componentes conectados para observação, descobertas, memória coletiva, recompensas, score/ranking, seleção e herança; porém os sinais perdem alinhamento nos limites de validação tardia, deduplicação, recompensa, pressão e seleção. Curiosidade e distância genética são proxies, e retenção estrutural não comprova aprendizagem ou generalização. Não foram feitos benchmarks multi-seed de evolução, mapas inéditos ou transferência.
6. **Problemas comprovados versus riscos:** violações comprovadas incluem MOV-01/02, SEN-01, OBS-01, EXP-01/02, MEM-01/02 e SRV-10-01; a última também foi reproduzida em execução batch nesta fase. CLI-12-01 é conformidade parcial (valor rejeitado, UX inadequada). PER-08-01 e CUR-11-01 são riscos arquiteturais, mas cada um foi reproduzido sob condições controladas (corrida de manifesto; ausência de coortes). Outros riscos permanecem condicionais: sensores configuráveis/snapshots, colisão de IDs de descendentes, uso da API de -30, alinhamento do modo de ranking e eficácia funcional da evolução/memória. “Não verificável” permanece apropriado para aprendizagem, generalização e robustez experimental não demonstradas.
7. **Prioridades recomendadas, em ordem:** (1) uniformizar e impor no núcleo os contratos anti-goal e de penalidades/regimes, cobrindo executor individual e populacional; (2) corrigir o ciclo de descoberta global — identidade espacial, elegibilidade/autoria do bônus, promoção tardia, reset da pressão e atualização da estagnação — com testes integrados de duas fontes; (3) tornar falhas batch transacionais ou invalidar/restaurar a sessão e serializar/atualizar o manifesto concorrente com consistência verificável; (4) preservar a identidade exata da entrada neural em trace/observação/experiência e IDs únicos de descendentes; (5) representar avaliação de generalização insuficiente como estado inconclusivo e corrigir a apresentação dos erros CLI; (6) só então executar benchmarks multi-seed, falhas/restarts, transferência e mapas inéditos para avaliar qualidade de aprendizagem, evolução e retenção. Essa ordem prioriza violações normativas e corrupção/uso de estado antes de métricas exploratórias.

**Limites finais:** a auditoria foi estática e experimentalmente dirigida sobre o commit Python fixado. Não incluiu build Android/Chaquopy, JUnit em aparelho, execução de longa duração, crash real de processo/filesystem, carga concorrente em produção ou benchmark de aprendizagem. Os resultados não certificam caminhos não exercitados e não alteram o commit auditado.

## Registros históricos de validação anteriores à Fase 13

Os números abaixo pertencem ao registro anterior da auditoria e **não** são apresentados como a execução da Fase 13. A validação mais recente e seus resultados estão documentados na seção imediatamente anterior.

- Registro histórico de suíte completa: **2.198 aprovados, 0 reprovados**, em **69,11 s** pelo resumo do pytest (71 s pelo relógio de shell). O sumário `-ra` não reportou testes ignorados nem avisos; não discriminou subtests.
- Registro histórico de testes dirigidos: `test_penalty_regime.py`, `test_exploration_pressure.py`, `test_example_run_a_to_b_make_life.py`, `test_world_boundary_sensor.py`, `test_objective_conditions.py` e `test_episode_time_limit.py`: **72 aprovados e 5 subtests aprovados**, em **2,04 s** pelo pytest (4 s pelo relógio de shell).
- A aprovação da suíte confirma apenas que os testes implementados passaram; não elimina as contradições normativas MOV-01/MOV-02 nem prova que os caminhos não cobertos estão conformes.
- Na Fase 4, a compilação estática `PYTHONPATH=src python -m compileall -q src tests` terminou com código 0. O `pytest` disponível no ambiente atual não foi localizado; não foi atribuído resultado de testes novos a esta fase. A reprodução da promoção por duas fontes da memória coletiva confirmou a perda de `record_green` descrita em EXP-01.
- Na Fase 5, reproduções com a biblioteca padrão confirmaram: a mesma célula espacial em `ctx-a` e `ctx-b` cria duas classificações novas; e um relato inicial não elegível pode receber a reivindicação de +2 após duas confirmações válidas. O `pytest` continua indisponível no ambiente atual; nenhum teste automatizado foi tratado como aprovado nesta fase.
- Na Fase 6, `PYTHONPATH=src python3 -m compileall -q src tests` foi executado no clone de trabalho; a reprodução com Python padrão confirmou os defaults `ScorePolicy=(2, 0, -1, -30, -1)`, `elite_count=1`, `ranking_mode="score"` e `stable_score=-29` para uma sequência bruta de `-37` contendo eventos não estacionários. A reprodução isolada de `apply_repeated_cell_penalty` confirmou `-30` sem evidência contextual; `git grep` no `src` do commit fixado encontrou somente a definição da API e somente a definição de `report_wrong_path`, sem produtores reais. Nenhum teste automatizado novo foi declarado aprovado.
- Na Fase 7, `PYTHONPATH=src python3 -m compileall -q src/neural_link_game/evolution src/neural_link_game/domain/brain.py` terminou com código 0. A reprodução integrada com populações de IDs distintos mas prefixo comum de 28 caracteres confirmou colisão do ID da próxima população e dos IDs de membros, com pais diferentes; nenhum código ou teste foi alterado. `pytest` não está instalado no ambiente atual e não foi executado. Os testes existentes foram lidos, não presumidos aprovados nesta fase.
- Na Fase 8, foram inspecionados estaticamente o repositório de checkpoints, o diário, o serviço e o `ExperimentRepository`. Os testes de persistência foram apenas lidos; `pytest` não foi executado. O risco PER-08-01 decorre do uso de manifesto lido-modificado-gravado com temporário de nome fixo e sem lock, não de uma corrida observada em produção.
- Na Fase 9, foram rastreados estaticamente o executor A→B, a fábrica de vidas, a consolidação e os relatórios/recompensas tardias. Nenhum teste ou experimento foi executado; os testes listados foram apenas lidos. A ausência de achado novo não comprova eficácia ou conformidade universal.
- Na Fase 10, foram rastreados estaticamente os handlers de serviço, o runner batch, o recovery live e o diário. Testes foram lidos, mas nenhum teste ou falha foi executado; SRV-10-01 decorre do fluxo de estado observado no serviço/coordenador.
- Na Fase 11, foram lidos testes cooperativos e curriculares e inspecionado estaticamente o detector de generalização; nenhum teste/benchmark foi executado. CUR-11-01 é risco de interpretação quando faltam amostras externas, não evidência de que um resultado real tenha sido classificado incorretamente.
- Na Fase 12, foram lidos testes de CLI e exemplos; nenhum teste, comando ou script auxiliar foi executado. CLI-12-01 descreve escape de exceção na camada de apresentação, com rejeição pelo núcleo preservada.
- Na publicação da Fase 12, o commit de referência de `main` permaneceu `6dca6f508348ecd5dc6e530e23a003e7b44c3250` e somente este documento de auditoria foi modificado. Não foi feito build Android/JUnit nem benchmark em aparelho.

## Registro de publicações

| Publicação | Fases incluídas | Commit da branch | Estado |
|---:|---|---|---|
| 1 | Fase 1 | `82269c704526d4fdb816d33ee7379e84dff602f9` | Enviada |
| 2 | Fase 2 | `0da93bcbc9484af1b9deca44532713a01637374b` | Enviada |
| 3 | Fase 3 | `cdc619928ddd70052b15690d02d17fc9478a32e8` | Enviada |
| 4 | Fase 4 | `cdc619928ddd70052b15690d02d17fc9478a32e8` | Enviada |
| 5 | Fase 5 | `cdc619928ddd70052b15690d02d17fc9478a32e8` | Enviada |
| 6 | Fase 6 | `cdc619928ddd70052b15690d02d17fc9478a32e8` | Enviada |
| 7 | Fase 7 | `e46e3c2592310af4a61909da72ec9ccdde6b039f` | Enviada |
| 8 | Fase 8 | `b7f864eddb5d4631d185f945d792a56ad6d3104c` | Enviada |
| 9 | Fase 9 | `1e068646d3e3084990ba6a7a795678ef748fd718` | Enviada |
| 10 | Fase 10 | `a21f69de591443a704dc002281bc2363ccef7dfd` | Enviada |
| 11 | Fase 11 | `c5e05644c6f2596d80fb09290a943ae1c243fd99` | Enviada |
| 12 | Fase 12 | `46fcb9b1a92a4c40fd3042a34a9c20472f25b1fe` | Enviada |
| 13 | Fase 13 e síntese conclusiva | Publicação final nesta branch | Concluída e enviada |
