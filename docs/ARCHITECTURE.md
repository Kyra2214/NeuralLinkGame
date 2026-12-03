# Arquitetura inicial do NeuralLinkGame

**Estado:** arquitetura evoluída além da fundação inicial. Este documento preserva a especificação original e registra implementações posteriores nas seções seguintes. Para o estado de validação mais recente, consulte [o roadmap](ROADMAP.md), [os testes automatizados](AUTOMATED_TESTS.md) e [os resultados](TEST_RESULTS.md).

## 1. Princípios

- Domínio e simulação não dependem de interface.
- O editor (Kotlin, no app Android) descreve fases; engine executa fases.
- Entidades do cenário e indivíduos neurais são categorias distintas.
- O cérebro recebe observações e devolve ações por interfaces, sem acessar corpo ou colisor diretamente.
- Aprendizado individual, evolução populacional e memória coletiva são subsistemas separados.
- Persistência usa documentos com tipo e versão explícitos.
- Dependências de terceiros não substituem a implementação autoral de redes neurais, aprendizado ou evolução.

## 2. Estrutura de pacotes

```text
src/neural_link_game/
├── core/          # configuração, coordenadas, erros, aleatoriedade e logging
├── domain/        # modelos e regras puras do domínio
├── engine/        # mundo, ciclo de vida, tempo e física
├── neural/        # cérebro neural autoral
├── evolution/     # população, avaliação e evolução
├── memory/        # memória coletiva e consulta contextual
├── persistence/   # formatos versionados e armazenamento
├── service/       # fachada JSON para a interface Kotlin
└── contracts.py   # contratos entre subsistemas
```

A interface (Kotlin/Compose) vive em `android/`, fora do pacote Python.

A estrutura define fronteiras, não declara que os módulos vazios já tenham comportamento implementado.

## 3. Contratos atuais

- `WorldPort`: acesso mínimo a transformações e eventos do mundo.
- `ObservationSource`: fornece observações explicitamente expostas ao indivíduo.
- `ActionReceiver`: recebe ações abstratas e um delta temporal.
- `BrainPort`: converte observações em ações; não recebe referências ao corpo.
- `ScenarioBehavior`: executa regras próprias de entidades do cenário.
- `PhaseRepository`: fronteira de carregamento e salvamento de fases.

Os contratos serão refinados quando os módulos concretos forem implementados. Alterações incompatíveis exigem ADR.

## 4. Coordenadas, unidades e tempo

- Mundo 2D cartesiano, com X positivo para a direita e Y positivo para baixo na convenção inicial de tela.
- Coordenadas do domínio são números em unidades abstratas do mundo, nunca pixels.
- Conversão mundo/tela pertence ao adaptador de renderização/câmera.
- Origem local de entidades é (0, 0); o indivíduo circular inicial usa o centro.
- Ângulos internos são radianos.
- Tempo de simulação usa segundos e passo fixo configurável, inicialmente 1/60 s.
- Escala é adimensional e não pode ser zero.

A convenção de Y para baixo é uma decisão de integração visual; cálculos vetoriais permanecem consistentes com essa convenção.

## 5. Determinismo

`SimulationConfig.seed` define a semente raiz. `RandomStreamFactory` deriva fluxos nomeados usando BLAKE2, para que a criação de um fluxo não dependa da ordem em que outros fluxos foram solicitados nem do hash aleatório do processo Python.

O determinismo completo também depende de ordem estável de atualização, ausência de concorrência não controlada e registro de versões. Essas garantias serão implementadas no motor e nos experimentos, não apenas pela existência do gerador aleatório.

## 6. Configuração e persistência

`encode_document` e `decode_document` implementam um envelope JSON UTF-8 com `kind`, `schema_version` e `payload`. A camada específica de fase definirá seu schema antes da implementação do salvamento.

JSON é o formato portátil de fases e configurações. SQLite permanece a opção prevista para histórico relacional de experimentos e memória coletiva, a ser introduzida nas fases próprias.

## 7. Dependências

- Runtime: somente biblioteca padrão do Python nesta fundação.
- Build: setuptools como backend de empacotamento.
- Nenhuma biblioteca gráfica, matemática ou neural externa foi adicionada.
- A interface usa Kotlin/Compose (módulo `android/`), com licenças e dependências documentadas.

## 8. Limitações atuais

**Nota histórica da fundação:** a frase original desta seção descrevia o estado antes da implementação do motor. Ela foi superada pelas seções 9 em diante: o repositório agora contém mundo/loop, entidades e componentes, física, episódios, sensores, rede neural, população/evolução, memória e persistência. A existência desses subsistemas não significa que todos estejam validados em aparelho ou que a aprendizagem do objetivo tenha sido comprovada. Consulte o roadmap e os relatórios de teste para distinguir implementação de evidência.


A configuração central inicial é `ProjectConfig`, composta por `SimulationConfig`. A política de dependências e o registro de licenças estão em `docs/DEPENDENCIES.md`.


## 9. Engine 2D: primeira implementação

O pacote `engine` contém o registro de entidades, o mundo lógico, o barramento FIFO de eventos, snapshots, relógio de passo fixo, runner e execução headless. `EpisodeRecorder` registra metadados de fase/semente/versão, eventos, observações e ações em envelope JSON versionado.


## 10. Componentes e indivíduo modular

`WorldEntity` possui um `ComponentHost`. O primeiro indivíduo é `ModularIndividual`, com `CircleVisual`, `CircleCollider`, `SensorSuite` e `DirectionalMovement`. O Transform é intrínseco à entidade e sua origem local é o centro. O raio visual e o raio do colisor são independentes. O cérebro permanece opcional e separado; a interface neural recebe apenas observações. A decisão está registrada em `docs/decisions/ADR-002-component-entity-model.md`.


## 11. Física inicial

A física é um sistema do motor, não parte do corpo visual. `PhysicsBody` contém propriedades dinâmicas; `CircleCollider` e `RectangleCollider` definem geometria independente. `PhysicsSystem` recebe o mundo e o delta fixo, integra corpos e emite eventos. Zonas circulares emitem eventos de perigo e objetivo. Limitações e cenários reservados estão em `docs/PHYSICS.md` e ADR-003.


## 12. Fases e persistência

O modelo `PhaseDocument` define camadas e entidades com IDs estáveis, Transform e propriedades. O schema JSON versionado está em `docs/PHASE_FORMAT.md`; `FilePhaseRepository` salva atomicamente em `phases/<phase_id>.json`.


## 13. Catálogo e carregamento de fases

O catálogo declarativo e o validador pertencem ao domínio (`domain/elements.py`, `domain/phase_validation.py`). A interface apenas os consome. `PhaseLoader` converte a fase em entidades e componentes de runtime. Estados de itens, portas, teletransportadores, armadilhas e rotas já podem ser representados; comportamentos ativos serão adicionados nos subsistemas de entidades e objetivos.


## 14. Entidades de cenário

`ScenarioEntity` e `ScenarioSystem` são distintos de `ModularIndividual`. Comportamentos e regras estão em `engine/scenario.py` e `engine/scenario_rules.py`; componentes de estado e objetivos estão no domínio. O carregador de fase injeta os comportamentos declarados. Documentação e limitações: `docs/SCENARIO_ENTITIES.md`.


## 15. Objetivos e lógica de fase

`ObjectiveGraph` faz parte do documento de fase; `ObjectiveSystem` avalia progresso, dependências e eventos. A lógica é independente da população neural e pode ser conduzida por `ManualPhaseSession` ou `ManualPhaseTester`. O reinício restaura o snapshot do mundo, a física e os estados dos objetivos.


## 16. Episódios e ambiente de referência

`EpisodeRunner` conecta carregador, indivíduo sem cérebro, física, entidades de cenário, objetivos e gravador. Controladores implementam um contrato simples de decisão; o controlador aleatório é reproduzível. A observação inicial não expõe a chegada. Mapas e execução estão documentados em `docs/REFERENCE_ENVIRONMENT.md`.


## 17. Percepção

Sensores vivem no domínio e implementam um contrato de saída fixa. `SensorSuite` expõe descriptors e tamanho total de entrada; o cérebro consome apenas o vetor, sem depender dos sensores concretos. A suite padrão do círculo gera 26 valores. Documentação: `docs/SENSORS.md`.


## 18. Cérebro neural

`NeuralNetwork` implementa MLP feedforward sem dependência numérica externa. O cérebro recebe apenas vetores e retorna ações; SensorSuite e corpo permanecem desacoplados. A primeira estratégia de aprendizado é evolução dos pesos, separada da inferência e prevista para a Fase 14. Persistência e inspeção são subsistemas próprios.


## 19. Estado e aprendizado individual

O episódio integra percepção, inferência neural, ação, eventos e consequências. `ScoreTracker` separa score de métricas; colisões não implicam erro semântico. `ExperienceBuffer` registra transições. Snapshots inicial/final e repositório versionado permitem inspecionar e restaurar o estado individual. Ver `docs/INDIVIDUAL_LEARNING.md`.


## População

`PopulationFactory` cria indivíduos com mundos e cérebros isolados, IDs e seeds determinísticas. `PopulationRunner` avança episódios em lockstep, em lote headless ou com pool de threads opcional. Detalhes em `docs/POPULATION.md`.


## 20. População e execução

A população contém membros com mundos e cérebros independentes, seeds controladas, identidade/linhagem/histórico e estados de execução separados. O runner suporta lockstep, lote headless e pool de threads limitado. Ver `docs/POPULATION.md`.


## 21. Evolução entre gerações

`EvolutionCoordinator` conecta execução headless, avaliação, diversidade genética, estagnação, seleção, relatório, genealogia, reprodução e checkpoint. A rede MLP continua sendo inferência autoral; a evolução modifica seus parâmetros por mutação determinística. O cruzamento permanece desligado na primeira versão. Os parâmetros de seleção, mutação e estagnação são armazenados nos metadados da população para retomada.

`FileGenerationCheckpointRepository` salva apenas na fronteira de geração, com escrita temporária e substituição atômica. O carregamento confere fase/revisão, IDs, metadados e topologia dos cérebros. Checkpoints existentes não são sobrescritos por um novo salvamento com o mesmo identificador. Avaliação, seleção, diversidade, genealogia, estagnação e histórico acompanham o checkpoint.

## 22. Memória individual e coletiva

`EpisodeMemoryRepository` armazena episódios completos e transições de experiência em SQLite. `CollectiveMemory` mantém descobertas, evidências e histórico de validação em outro banco SQLite. A deduplicação coletiva é contextual por fase, revisão, contexto e ID semântico; evidências preservam autor, geração, episódio e tick.

O `EvolutionCoordinator` conecta a memória coletiva ao `EpisodeRunner`, persiste cada episódio no instante de conclusão e grava automaticamente uma descoberta contextual quando a fase é vencida. Os produtores de descoberta continuam explícitos: o motor não presume que uma colisão ou movimento qualquer seja conhecimento válido. `EpisodeRunner` expõe consultas separadas para histórico episódico individual e fatos coletivos validados no contexto atual. `MemoryReplayPolicy` pode reutilizar uma ação coletiva validada quando o vetor sensorial coincide no contexto; `EpisodicReplayPolicy` pode reutilizar transições não negativas de episódios bem-sucedidos do próprio indivíduo. Conflitos mantêm a saída neural como fallback. O replay não altera pesos ou topologia. Generalização para estados próximos permanece pendente.


## Decisão de velocidade de simulação e execução headless

A estratégia de aceleração, desacoplamento da renderização e preservação do passo fixo está definida em [ADR-013](decisions/ADR-013-simulation-speed-and-headless-execution.md). O próximo passo é auditar e validar a integração dos mecanismos já existentes, não presumir que sua presença no código garante comportamento completo.


## 23. Memória coletiva do mundo

`WorldKnowledgeMemory` mantém um mapa de conhecimento espacial em SQLite, separado da memória episódica e da memória de descobertas. Cada observação registra mapa/revisão, camada, coordenadas da célula, atributos observados, autor, geração, episódio, tick e confiança. Os registros são append-only: quando duas vidas relatam cores diferentes para a mesma célula, ambas as evidências permanecem; a consulta apresenta a observação mais recente por atributo e também pode retornar o histórico completo.

`EpisodeRunner.record_world_observation` permite que um adaptador de ambiente registre fatos observados. `EpisodeRunner.query_world_cell_knowledge` permite que qualquer vida consulte os fatos herdados, incluindo sua proveniência. A memória é compartilhada entre as cinco vidas do experimento A-B e persiste em `world-knowledge.sqlite3`.

**Limite desta etapa:** o A-B atual não possui terreno colorido nem um sensor que descubra cores automaticamente. A camada de persistência e consulta está conectada, mas a captura de atributos depende do adaptador/sensor do ambiente, e a tradução de fatos simbólicos para entradas do cérebro ainda será implementada. Portanto, esta entrega prova que uma vida herdeira consegue consultar um fato registrado pela anterior, não que a rede neural já use esse fato para escolher ações.


### Resultado das experiências em cada célula

A memória espacial também registra o resultado da exploração (delta, como +2 por descoberta ou -2 por não descoberta), direção de entrada e nota contextual. O registro pertence à experiência da vida que o produziu. Consultar um resultado herdado não altera a pontuação do indivíduo atual. O agente usa o histórico como evidência e continua livre para escolher outro caminho ou repetir o teste em condições diferentes.


## 24. Comunicação e herança pelo mesmo canal coletivo

A conversa entre vidas ativas e o conhecimento herdado por novas gerações usam a mesma instância compartilhada de WorldKnowledgeMemory. O repositório mantém tanto o histórico espacial por célula quanto mensagens coletivas append-only. EpisodeRunner.publish_collective_message publica relatos para toda a população ou para um destinatário; read_collective_messages consulta mensagens endereçadas ao indivíduo e mensagens públicas. O cursor de mensagem permite acompanhar novidades sem perder o histórico.

A morte não exige copiar ou transferir a memória: a nova vida acessa o mesmo banco e consulta os registros já existentes. Mensagens e experiências são evidências, não comandos; consultar uma experiência de +2 ou -2 não credita pontos automaticamente nem força uma rota. A integração oferece o canal de comunicação e consulta, mas a decisão neural de quando publicar, quais mensagens priorizar e como ponderá-las ainda depende de integração futura com percepção e política de decisão.


## 25. Comunicação coletiva ativa no ciclo de decisão

`EpisodeRunner.collective_communication_enabled` ativa o ciclo de publicação, recepção e uso de experiências. Após cada ação, o indivíduo publica `action-experience` contendo célula de origem, ação, recompensa do passo, célula seguinte e pontuação. Antes da próxima decisão, ingere mensagens posteriores ao seu cursor e agrega recompensa por célula e ação. Uma ação com média positiva pode ser reutilizada quando o indivíduo estiver na mesma célula; sem evidência positiva, o cérebro neural decide normalmente. Mensagens negativas também são preservadas e entram na média, sem impor proibição de rota. O experimento A-B habilita o recurso por padrão. O loop de população é sequencial, portanto a comunicação ocorre durante o mesmo ciclo de simulação, mas não em paralelo. Isso implementa comunicação comportamental básica, não treinamento de pesos neurais ou herança genética.

## Regra inviolável: código e documentação não se misturam

Experimentos existem apenas em documentos (`docs/`, `README.md`, `CHANGELOG.md`, `RESUME_SESSION.md`). Nada de experimento entra no código: sem identificadores numerados, perfis, configurações, IDs ou diretórios fixos de experimento em `src/`, `tests/`, `scripts/` ou `android/`. Um experimento novo é iniciado pelo usuário, informando o que for preciso por argumentos genéricos (por exemplo `--experiment-id`), e herda nada de outro. A regra é verificada por `scripts/check_code_docs_separation.py` (estático) e por `tests/test_code_docs_separation.py`. Nenhuma alteração pode contorná-la ou relaxá-la sem pedido explícito do usuário.


## 26. Autonomia cognitiva dentro da missão autorizada

O fluxo de uso previsto é preparar/selecionar o mapa, definir o objetivo e pressionar **GO**. A partir daí, o Neural toma as decisões cognitivas necessárias para tentar cumprir a missão: observar, explorar, investigar, aprender, lembrar, reutilizar conhecimento, adaptar-se e escolher ações. O usuário não fornece rotas, estratégias ou sequências de ações.

Todas as capacidades cognitivas disponíveis permanecem ativas. Não devem existir interruptores, flags ou modos para desligar curiosidade, memória, exploração, descoberta ou aprendizagem como condição de experimento. A avaliação deve variar ambientes, objetivos e seeds, registrando o comportamento do cérebro completo.

A autonomia é delimitada pelo escopo autorizado: o Neural não inicia missões por conta própria, não altera o mapa, o objetivo ou a configuração do ambiente e não ultrapassa permissões concedidas pelo usuário. O usuário controla a autorização e o objetivo; o Neural controla como tentar alcançá-lo.

Decisão completa: [ADR-016](decisions/ADR-016-autonomia-dentro-da-missao.md).
