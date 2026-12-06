# Engine

> **Estado vigente:** [STATUS.md](STATUS.md) é a matriz canônica por fase no commit `ad11534`. Este documento preserva arquitetura, contratos e evolução técnica; datas e pendências em seções históricas devem ser interpretadas conforme sua data de origem.

> Documento consolidado. As seções abaixo preservam os documentos que formavam este grupo.


---

## Fonte consolidada: `ARCHITECTURE.md`

# Arquitetura inicial do NeuralLinkGame

**Estado:** arquitetura evoluída além da fundação inicial. Este documento preserva a especificação original e registra implementações posteriores nas seções seguintes. Para o estado de validação mais recente, consulte [o roadmap](PROJECT.md), [os testes automatizados](OPERATIONS.md) e [os resultados](OPERATIONS.md).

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


A configuração central inicial é `ProjectConfig`, composta por `SimulationConfig`. A política de dependências e o registro de licenças estão em `docs/OPERATIONS.md`.


## 9. Engine 2D: primeira implementação

O pacote `engine` contém o registro de entidades, o mundo lógico, o barramento FIFO de eventos, snapshots, relógio de passo fixo, runner e execução headless. `EpisodeRecorder` registra metadados de fase/semente/versão, eventos, observações e ações em envelope JSON versionado.


## 10. Componentes e indivíduo modular

`WorldEntity` possui um `ComponentHost`. O primeiro indivíduo é `ModularIndividual`, com `CircleVisual`, `CircleCollider`, `SensorSuite` e `DirectionalMovement`. O Transform é intrínseco à entidade e sua origem local é o centro. O raio visual e o raio do colisor são independentes. O cérebro permanece opcional e separado; a interface neural recebe apenas observações. A decisão está registrada em `docs/DECISIONS.md`.


## 11. Física inicial

A física é um sistema do motor, não parte do corpo visual. `PhysicsBody` contém propriedades dinâmicas; `CircleCollider` e `RectangleCollider` definem geometria independente. `PhysicsSystem` recebe o mundo e o delta fixo, integra corpos e emite eventos. Zonas circulares emitem eventos de perigo e objetivo. Limitações e cenários reservados estão em `docs/ENGINE.md` e ADR-003.


## 12. Fases e persistência

O modelo `PhaseDocument` define camadas e entidades com IDs estáveis, Transform e propriedades. O schema JSON versionado está em `docs/EDITOR.md`; `FilePhaseRepository` salva atomicamente em `phases/<phase_id>.json`.


## 13. Catálogo e carregamento de fases

O catálogo declarativo e o validador pertencem ao domínio (`domain/elements.py`, `domain/phase_validation.py`). A interface apenas os consome. `PhaseLoader` converte a fase em entidades e componentes de runtime. Estados de itens, portas, teletransportadores, armadilhas e rotas já podem ser representados; comportamentos ativos serão adicionados nos subsistemas de entidades e objetivos.


## 14. Entidades de cenário

`ScenarioEntity` e `ScenarioSystem` são distintos de `ModularIndividual`. Comportamentos e regras estão em `engine/scenario.py` e `engine/scenario_rules.py`; componentes de estado e objetivos estão no domínio. O carregador de fase injeta os comportamentos declarados. Documentação e limitações: `docs/EDITOR.md`.


## 15. Objetivos e lógica de fase

`ObjectiveGraph` faz parte do documento de fase; `ObjectiveSystem` avalia progresso, dependências e eventos. A lógica é independente da população neural e pode ser conduzida por `ManualPhaseSession` ou `ManualPhaseTester`. O reinício restaura o snapshot do mundo, a física e os estados dos objetivos.


## 16. Episódios e ambiente de referência

`EpisodeRunner` conecta carregador, indivíduo sem cérebro, física, entidades de cenário, objetivos e gravador. Controladores implementam um contrato simples de decisão; o controlador aleatório é reproduzível. A observação inicial não expõe a chegada. Mapas e execução estão documentados em `docs/ENGINE.md`.


## 17. Percepção

Sensores vivem no domínio e implementam um contrato de saída fixa. `SensorSuite` expõe descriptors e tamanho total de entrada; o cérebro consome apenas o vetor, sem depender dos sensores concretos. A suite padrão do círculo gera 26 valores. Documentação: `docs/ENGINE.md`.


## 18. Cérebro neural

`NeuralNetwork` implementa MLP feedforward sem dependência numérica externa. O cérebro recebe apenas vetores e retorna ações; SensorSuite e corpo permanecem desacoplados. A primeira estratégia de aprendizado é evolução dos pesos, separada da inferência e prevista para a Fase 14. Persistência e inspeção são subsistemas próprios.


## 19. Estado e aprendizado individual

O episódio integra percepção, inferência neural, ação, eventos e consequências. `ScoreTracker` separa score de métricas; colisões não implicam erro semântico. `ExperienceBuffer` registra transições. Snapshots inicial/final e repositório versionado permitem inspecionar e restaurar o estado individual. Ver `docs/ENGINE.md`.


## População

`PopulationFactory` cria indivíduos com mundos e cérebros isolados, IDs e seeds determinísticas. `PopulationRunner` avança episódios em lockstep, em lote headless ou com pool de threads opcional. Detalhes em `docs/ENGINE.md`.


## 20. População e execução

A população contém membros com mundos e cérebros independentes, seeds controladas, identidade/linhagem/histórico e estados de execução separados. O runner suporta lockstep, lote headless e pool de threads limitado. Ver `docs/ENGINE.md`.


## 21. Evolução entre gerações

`EvolutionCoordinator` conecta execução headless, avaliação, diversidade genética, estagnação, seleção, relatório, genealogia, reprodução e checkpoint. A rede MLP continua sendo inferência autoral; a evolução modifica seus parâmetros por mutação determinística. O cruzamento permanece desligado na primeira versão. Os parâmetros de seleção, mutação e estagnação são armazenados nos metadados da população para retomada.

`FileGenerationCheckpointRepository` salva apenas na fronteira de geração, com escrita temporária e substituição atômica. O carregamento confere fase/revisão, IDs, metadados e topologia dos cérebros. Checkpoints existentes não são sobrescritos por um novo salvamento com o mesmo identificador. Avaliação, seleção, diversidade, genealogia, estagnação e histórico acompanham o checkpoint.

## 22. Memória individual e coletiva

`EpisodeMemoryRepository` armazena episódios completos e transições de experiência em SQLite. `CollectiveMemory` mantém descobertas, evidências e histórico de validação em outro banco SQLite. A deduplicação coletiva é contextual por fase, revisão, contexto e ID semântico; evidências preservam autor, geração, episódio e tick.

O `EvolutionCoordinator` conecta a memória coletiva ao `EpisodeRunner`, persiste cada episódio no instante de conclusão e grava automaticamente uma descoberta contextual quando a fase é vencida. Os produtores de descoberta continuam explícitos: o motor não presume que uma colisão ou movimento qualquer seja conhecimento válido. `EpisodeRunner` expõe consultas separadas para histórico episódico individual e fatos coletivos validados no contexto atual. `MemoryReplayPolicy` pode reutilizar uma ação coletiva validada quando o vetor sensorial coincide no contexto; `EpisodicReplayPolicy` pode reutilizar transições não negativas de episódios bem-sucedidos do próprio indivíduo. Conflitos mantêm a saída neural como fallback. O replay não altera pesos ou topologia. Generalização para estados próximos permanece pendente.


## Decisão de velocidade de simulação e execução headless

A estratégia de aceleração, desacoplamento da renderização e preservação do passo fixo está definida em [ADR-013](DECISIONS.md). O próximo passo é auditar e validar a integração dos mecanismos já existentes, não presumir que sua presença no código garante comportamento completo.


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

Decisão completa: [ADR-016](DECISIONS.md).

---

## Fonte consolidada: `REFERENCE_ENVIRONMENT.md`

# Primeiro ambiente de treinamento

## Mapas de referência

`examples/reference_maps.py` fornece dois mapas:
- `reference-simple-route`: percurso introdutório com início, chegada e obstáculos.
- `reference-alternative-route`: percurso com barreira girada e zona de perigo.
- `reference-exploration-return`: coleta um item distante e exige retornar ao ponto inicial.
- `reference-compound-interaction`: combina chave/porta, neutralização de guarda, transporte de caixa e chegada.

A fase conhece a posição da chegada para avaliar o objetivo. A observação entregue ao controlador contém somente estado próprio normalizado (posição e velocidade), sem coordenadas da chegada ou rota.

## Ações e observações iniciais

A ação contínua contém dois valores direcionais em [-1, 1]. (0, 0) funciona como freio. A observação inicial contém posição normalizada e velocidade do indivíduo. Sensores ambientais serão ampliados na Fase 10.

## Limites do episódio

`SimulationConfig` define passo fixo, semente, limite máximo de passos e, opcionalmente, limite máximo de duração simulada. O episódio termina por conclusão dos objetivos, falha do agente/objetivo, limite temporal ou limite de passos. Os dois limites de timeout são registrados separadamente no motivo e no evento `episode.timeout`. O resultado inclui trajetória em memória e no registro JSON, além de eventos, observações, ações, traces e estados inicial/final. A trajetória registra a posição inicial no tick 0 e uma posição por tick simulado.

## Execução

```bash
python -m pip install -e .
python -m neural_link_game.examples.run_reference --map simple --seed 42 --max-steps 10000 --output data/episodes/reference.json
```

O controlador aleatório usa uma semente própria e reproduzível. Ele é uma referência de exploração, não uma solução esperada para os mapas.

## Testes

Os mapas e comandos estão implementados. A validação de execução e comparação de resultados permanece reservada para a etapa final do roadmap.


## Desafios compostos da Fase 17

`examples/reference_maps.py` também fornece `create_exploration_return_phase()` e `create_compound_interaction_phase()`. Esses mapas são referências declarativas para explorar retorno e combinação de interações. Eles foram adicionados ao código, mas não executados; a validade operacional e o equilíbrio permanecem reservados para a etapa final de validação.


## Adendo de validação — 2026-12-03

A suíte Python completa foi executada no CI #270 (491 aprovados, 2 ignorados, 1 aviso e 9 subtests aprovados; [execução](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47005266940)). Isso atualiza o estado de execução dos testes automatizados do repositório, mas não significa que todos os mapas de referência tenham sido executados como episódios completos nem que agentes tenham aprendido a resolvê-los. A regressão multi-geração específica está documentada em [AUDIT_MULTI_GENERATION_REGRESSION_2026-12-03.md](AUDITS.md).

---

## Fonte consolidada: `PHYSICS.md`

# Física 2D: modelo inicial

## Modelo implementado

- Integração semi-implícita: velocidade recebe aceleração e a posição recebe a velocidade atualizada.
- `PhysicsBody` mantém massa, velocidade, aceleração, restituição, atrito e estado estático.
- Contatos simultâneos com duas ou mais faces dos limites do mundo são resolvidos no mesmo subpasso, evitando que corpos permaneçam parcialmente fora ao atingir um canto.
- `CircleCollider` é independente do visual e acompanha o Transform.
- `RectangleCollider` usa coordenadas locais e suporta rotação do Transform para testes círculo-retângulo.
- Colisões implementadas: círculo-círculo, círculo-retângulo, retângulo-retângulo e limites do mundo para ambos os corpos. O contato círculo-retângulo calcula a menor distância nos segmentos das arestas em coordenadas do mundo, preservando a penetração com rotação e escala não uniforme.
- Resolução por correção posicional e impulso normal; colisão círculo-círculo também aplica impulso tangencial de atrito.
- Broad phase sweep-and-prune por AABB reduz os pares candidatos antes da narrow phase; `last_candidate_pairs` e `last_possible_pairs` expõem a redução para diagnóstico.
- Zonas circulares emitem `zone.enter`, `entity.died` (perigo) e `goal.reached` (objetivo).
- `PhysicsSystem.reset_entity` restaura Transform, velocidade, aceleração, direção e contatos de zona do indivíduo.

## Limites conhecidos

- A detecção é discreta com subpassos limitados a 0,2 unidade de deslocamento estimado; isso reduz tunneling, mas não equivale a CCD analítica e ainda requer validação em velocidades extremas.
- Não há malha poligonal arbitrária nem solver de empilhamento complexo.
- O solver faz uma passagem por pares por passo; empilhamentos complexos ainda não são objetivo desta versão.
- As zonas são circulares. Zonas retangulares e objetivos compostos pertencem às fases de entidades/objetivos.
- O estado de morte é comunicado por evento; o sistema de objetivos será responsável por definir o ciclo de vida completo da tentativa.

## Cenários reservados para validação final

As fábricas em `engine/physics_scenarios.py` preparam cenários de círculo-círculo, círculo-parede, limites do mundo e zona de perigo. Não foram executadas nesta etapa porque a instrução do projeto reserva testes e validações para o final do roadmap.


## Adendo de validação — 2026-12-03

As frases anteriores que diziam que os testes automatizados estavam “reservados para a validação final” descrevem o estado da documentação na data original e estão superadas quanto à execução da suíte Python. O CI #270 executou o conjunto completo de testes do repositório: 491 aprovados, 2 ignorados, 1 aviso e 9 subtests aprovados ([execução](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47005266940)).

O log não apresenta uma contagem individual por subsistema, portanto este resultado não deve ser interpretado como prova de que cada requisito descrito neste documento está coberto por um teste específico. O workflow não executa JUnit/Kotlin, testes instrumentados ou validação em aparelho. Experimentos empíricos, benchmarks e cenários físicos mais amplos continuam pendentes quando não houver evidência específica registrada.

---

## Fonte consolidada: `SENSORS.md`

# Sensores e observações

## Contrato

Cada sensor declara um `SensorDescriptor` com nome, dimensão de saída e descrição. `SensorSuite` concatena os vetores em ordem estável, verifica dimensão e rejeita valores não finitos. O tamanho total é consultável por `input_size`.

## Suite inicial do círculo

| Sensor | Saídas | Conteúdo |
|---|---:|---|
| SelfStateSensor | 4 | Velocidade normalizada e seno/cosseno da orientação |
| RaySensor (8 raios) | 16 | Distância normalizada e categoria do primeiro colisor/zona |
| ContactSensor | 1 | Contato ou morte no passo anterior |
| GoalVectorSensor | 3 | Direção relativa e distância até a chegada dentro do alcance |
| ProximitySensor | 2 | Distância e categoria do inimigo/chave/porta/armadilha mais próximo |

Dimensão total inicial: **26 valores**.

## Percepção sem rota pronta

A fase e o editor conhecem o destino. O indivíduo não recebe uma sequência de posições nem o caminho pronto. O GoalVectorSensor só fornece um vetor relativo quando a chegada está dentro do alcance configurado. Os raios detectam colisores e zonas circulares, não o mapa completo.

## Sensor opcional de limites do mundo

WorldBoundarySensor pode ser habilitado na metadata agent_sensors com a configuração {type: world_bounds, max_distance: 8.0}. O carregador injeta automaticamente os limites reais da fase. O sensor retorna quatro distâncias normalizadas e limitadas a [0, 1], na ordem esquerda, superior, direita e inferior. Ele é opcional para preservar a dimensão de 26 entradas dos agentes existentes.

## Extensão

Novos sensores implementam o protocolo `Sensor`, definem um descriptor de dimensão fixa e retornam uma tupla numérica. A suite pode combinar sensores diferentes sem acoplar o cérebro ao tipo de corpo.

## Limites

- O vetor de chegada inicial não considera oclusão por paredes.
- Os raios usam colisores/zona circular; não há visão por pixels nem semântica rica de imagem.
- O sensor de proximidade retorna apenas o alvo mais próximo da lista de tipos.
- A validação empírica dos valores e a conferência visual do overlay estão reservadas para as etapas de laboratório/testes finais.
- A depuração de sensores mostra os valores brutos dos sensores da suite; máscaras experimentais de observação (`ObservationMask`) e codificação cooperativa são aplicadas depois e não aparecem no overlay.

## Configuração e registro

Sensores podem ser ativados ou desativados omitindo-os ou incluindo-os na lista agent_sensors do metadata da fase. A ordem da lista define a ordem das entradas. ObservationMask e o codec cooperativo são aplicados depois da leitura dos sensores; o registro do episódio armazena o vetor efetivamente usado na decisão.

## Depuração visual

A geometria dos raios vem de `RaySensor.trace` (fonte única de `RaySensor.read`), e `GoalVectorSensor`/`ProximitySensor` expõem `nearest_target`. A visualização de depuração será implementada na interface Android (Fase 24) sobre essa geometria, para que raios, alvos e alcances nunca divirjam do que foi entregue ao cérebro.

---

## Fonte consolidada: `NEURAL_NETWORK.md`

# Cérebro neural inicial

## Arquitetura

A primeira rede é uma MLP feedforward totalmente autoral, escrita com Python padrão:
- entradas: dimensão declarada pela SensorSuite (26 na configuração padrão do círculo);
- camadas ocultas: 16 e 12 neurônios;
- saídas: 2 valores direcionais;
- ativação inicial: tanh nas camadas ocultas e na saída;
- inicialização: Xavier/Glorot uniforme com semente controlada.

A rede valida dimensões e valores finitos, oferece propagação direta e traço de pré-ativações/ativações, cópia, vetor plano de parâmetros e serialização versionada.

## Aprendizado inicial escolhido

A primeira estratégia de aprendizado será evolução populacional dos pesos. Não haverá backpropagation ou gradiente descendente no primeiro ciclo. A rede individual apenas observa e decide; seleção, cruzamento e mutação serão implementados nas fases de população/evolução.

A rede inicial não tem estado recorrente. Memória temporal será avaliada depois, quando os desafios exigirem histórico.

## Conexão ao indivíduo

`ModularIndividual.attach_brain` exige que o tamanho de entrada corresponda ao SensorSuite e que a rede tenha duas saídas. `EpisodeRunner.run_brain` executa um episódio usando o cérebro conectado.

## Persistência e inspeção

`FileBrainRepository` salva JSON versionado em `brains/<brain_id>.json` por escrita atômica. `NetworkInspector` expõe tamanhos de camadas, pesos, biases, pré-ativações e ativações.

## Cobertura de ciclo de vida

Os contratos de inicialização determinística, clone independente, serialização/restauração, persistência atômica e inspeção de ativações possuem testes dedicados em tests/test_neural_network_lifecycle.py. Os cálculos numéricos e a referência independente permanecem em tests/test_neural_reference_calculations.py. Ambos ficam reservados à validação final desta execução.

## Limites

- Não existe aprendizado online ou backpropagation nesta primeira arquitetura.
- Não existe memória recorrente.
- Os experimentos numéricos e a comparação com referência independente estão escritos em `tests/test_neural_reference_calculations.py`, mas ainda não foram executados; a execução fica reservada à validação final.


## Adendo de validação — 2026-12-03

As frases anteriores que diziam que os testes automatizados estavam “reservados para a validação final” descrevem o estado da documentação na data original e estão superadas quanto à execução da suíte Python. O CI #270 executou o conjunto completo de testes do repositório: 491 aprovados, 2 ignorados, 1 aviso e 9 subtests aprovados ([execução](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47005266940)).

O log não apresenta uma contagem individual por subsistema, portanto este resultado não deve ser interpretado como prova de que cada requisito descrito neste documento está coberto por um teste específico. O workflow não executa JUnit/Kotlin, testes instrumentados ou validação em aparelho. Experimentos empíricos, benchmarks e cenários físicos mais amplos continuam pendentes quando não houver evidência específica registrada.

---

## Fonte consolidada: `INDIVIDUAL_LEARNING.md`

# Aprendizado individual e estado

## Ciclo

O `EpisodeRunner` executa um indivíduo por episódio. Em cada passo:
1. coleta a observação da SensorSuite;
2. envia o vetor ao cérebro conectado;
3. converte as duas saídas em ação direcional;
4. atualiza cenário, física e objetivos;
5. registra observação, ação e eventos;
6. calcula consequência incremental e armazena uma transição de experiência;
7. atualiza métricas e verifica encerramento.

O método `run_brain()` executa esse ciclo sem controlador externo. `run(controller)` continua disponível para controladores de referência.

## Pontuação e métricas

A política padrão mantém os valores definidos no projeto:
- descoberta nova: +2;
- descoberta conhecida: 0;
- caminho explicitamente marcado como errado: -1;
- morte: -1.

Colisões são contadas como métrica separada e **não** são automaticamente tratadas como erro de caminho. Um contato com parede, isoladamente, não prova que o indivíduo escolheu uma rota errada. O motor ou sistema de conhecimento deve emitir `path.wrong` quando houver evidência semântica de erro.

O ScoreTracker consome `discovery.new`, `discovery.known`, `path.wrong` e `entity.died`. O EpisodeRunner já produz automaticamente descobertas para nova célula, item coletado, porta aberta, entidade ativada, objetivo concluído e solução da fase. A novidade é classificada pela memória coletiva quando conectada; sem classificador, o produtor deve informar explicitamente `is_new`. `report_wrong_path()` publica erro semântico explícito, mas ainda não possui chamadores identificados no código. Colisão não é erro de caminho.

Métricas independentes: passos, tempo simulado, distância percorrida, colisões, erros explícitos, mortes e conclusão.

## Experiência e comparação

Cada passo gera uma transição com observação, ação, recompensa incremental, próxima observação e flag terminal. O buffer valida dimensões, finitude dos valores e ordem crescente dos ticks.

`EpisodeComparison` compara score, conclusão, passos e distância entre dois resultados. O fluxo de laboratório ainda precisará oferecer a interface para selecionar e comparar execuções. O núcleo de episódio expõe `report_discovery(...)` e `report_wrong_path(...)`. Os produtores automáticos cobrem interações e objetivos listados acima; outros eventos exigem regra semântica explícita. A validação de novidade/contexto continua pertencendo à memória coletiva.

## Estado individual

`IndividualStateCodec` captura e restaura:
- ID do indivíduo;
- posição, rotação e escala;
- velocidade máxima e direção de movimento;
- massa, velocidade, aceleração, restituição, atrito e estado estático;
- configuração e parâmetros do cérebro neural.

`IndividualSnapshot` e `FileIndividualRepository` já existentes gravam JSON versionado com substituição atômica, incluindo sensores, corpo, física, movimento, geração, score e referência opcional ao cérebro. Os parâmetros do cérebro são persistidos separadamente por `FileBrainRepository`. O registro do episódio contém snapshots inicial e final, com a referência `brain_id` quando fornecida.

A restauração exige um indivíduo já criado com os mesmos componentes-base e o mesmo ID. Sensores, visual/collider e identidade de fase não são reconstruídos por esse snapshot.

## Comparação antes/depois

`EpisodeComparison.from_results()` compara score, conclusão, passos e distância de dois resultados. Ainda não existe fluxo integrado no laboratório para selecionar execuções e apresentar essa comparação. A visualização de uma execução individual permanece na Fase 24.

## Reprodutibilidade

O runner mantém a fase e a configuração/semente do episódio. `reset()` recria o episódio com a mesma fase e configuração. A equivalência efetiva dos resultados ainda precisa de validação na etapa final.

## Limites conhecidos

- A cobertura automática de descobertas não é universal: eventos sem produtor semântico continuam exigindo chamada explícita. A memória coletiva faz classificação contextual e validação independente.
- O evento `path.wrong` possui API de publicação, mas nenhum chamador foi localizado na auditoria CP-100; colisões não o substituem.
- Comparação está disponível como estrutura de domínio, mas ainda não tem visualização.
- O visualizador de episódio será implementado na interface Kotlin/Compose (Fase 24).
- Testes e validação foram reservados para a etapa final, conforme a instrução de execução.


## Adendo de status — 2026-12-03

O código Android foi compilado nos CI #267–#270, mas não houve teste instrumentado nem validação do visualizador de episódio em aparelho. O ciclo de aprendizado e as métricas devem ser avaliados separadamente: a regressão multi-geração atual comprova execução e deslocamento dos descendentes, não melhora de desempenho ou aprendizagem do objetivo.

---

## Fonte consolidada: `POPULATION.md`

# População e execução de indivíduos

## Modelo

`Population` reúne `PopulationMember` independentes. Cada membro possui:
- identidade estável;
- brain_id próprio e rede neural independente;
- EpisodeRunner e World próprios;
- geração, lista de progenitores e histórico de episódios;
- estado de eliminação reservado ao ciclo de seleção.

A fábrica rejeita IDs de população inválidos e dimensões neurais incompatíveis com os sensores. O padrão é dez indivíduos, conforme a referência inicial do projeto. O executor A→B (`run_a_to_b_population`) também usa dez indivíduos ativos por padrão; o tamanho pode ser substituído explicitamente na linha de comando. Cada membro também registra geração, progenitores, histórico de episódios e flag de eliminação.

## Seeds e condições comparáveis

Todos os membros recebem a mesma fase, revisão, configuração temporal e seed de simulação. A inicialização dos cérebros usa seeds distintas e determinísticas: `population_seed + índice`. Assim, o cenário parte de condições comparáveis, enquanto cada cérebro começa com parâmetros independentes.

## Execução

`PopulationRunner.step_all()` avança um passo de cada episódio ativo, em ordem estável. Cada indivíduo tem seu próprio mundo, eventos, objetivos, física, score e buffer de experiência.

`run_batch()` executa até todos os episódios terminarem ou atingir o limite opcional de passos da população. Pode usar execução sequencial ou um pool de threads reutilizado e encerrado com segurança. O número padrão de workers é limitado a quatro e nunca excede o tamanho da população; o limite por episódio e o teto opcional de passos da população restringem o trabalho. Cada episódio também respeita `max_steps_per_episode`.

A execução paralela por threads é opcional. A simulação lockstep sequencial é o caminho determinístico de referência; threads não compartilham o estado dos mundos.

## Estados

Os estados ativo, concluído, falhou, morto, timeout e eliminado são distinguidos no modelo/contadores. O visualizador de população será implementado na interface Kotlin/Compose (Fase 24).

## Uso

`--parallel`/`parallel` avança episódios em threads.

Execução headless por código:

```python
population = PopulationFactory().create(
    phase,
    population_size=10,
    seed=0,
)
summary = PopulationRunner(population).run_batch(parallel=True)
```

## Evolução e checkpoints

A Fase 14 adiciona `EvolutionCoordinator`, que executa a população até o encerramento dos episódios, calcula avaliação e diversidade, atualiza estagnação, seleciona progenitores, registra genealogia e cria a geração seguinte por elitismo configurável e mutação determinística. A diversidade genética é medida e também preservada na formação do conjunto de progenitores: após a seleção por aptidão, o método farthest-first escolhe até quatro genomas, iniciando pelo melhor rankeado e acrescentando o mais distante do conjunto escolhido. O tamanho do conjunto é configurável e restaurado pelo checkpoint.

O padrão mantém metade da população como progenitora, com mínimo de dois quando o tamanho permite. Elitismo é configurável e vem desativado por padrão. Cruzamento está desativado na primeira versão; os parâmetros e a decisão são registrados nos metadados.

`FileGenerationCheckpointRepository` grava a população atual antes da execução da geração e grava a próxima população na fronteira seguinte, junto com os dados da geração que acabou de ser avaliada. Assim, uma interrupção durante uma geração permite retomar do início daquela geração, sem fingir que o estado parcial de seus episódios foi salvo. A restauração recupera IDs, cérebros, linhagem, histórico, estado de estagnação, configurações de seleção/mutação e todos os limites de `SimulationConfig`, incluindo `max_duration_seconds`. Checkpoints são append-only por identificador: um arquivo existente não pode ser substituído silenciosamente.

Exemplo de coordenação:

```python
from neural_link_game.evolution.coordinator import EvolutionCoordinator
from neural_link_game.persistence.generation_checkpoint_repository import (
    FileGenerationCheckpointRepository,
)

coordinator = EvolutionCoordinator(
    checkpoint_repository=FileGenerationCheckpointRepository("."),
)
next_population, cycles = coordinator.run_generations(
    initial_population,
    generation_count=10,
    seed=100,
)
```

## Generalização

`PopulationEvaluator.evaluate_generalization()` agrega todas as execuções de cada indivíduo por fase. Repetições da mesma fase (por exemplo, seeds diferentes) não são sobrescritas: o relatório expõe quantidade de execuções e sucessos por fase, média de score por fase e taxa de sucesso por execução. Uma fase só conta como concluída quando todas as repetições registradas nela terminam com sucesso.

## Limites e pendências

- A seleção farthest-first preserva diversidade entre progenitores sobreviventes, mas não consegue recuperar diversidade que já desapareceu da população.
- A seleção usa score como critério primário; conclusão, sobrevivência, erros, passos e novidade genética entram como desempates.
- O cruzamento está desativado até existir uma estratégia compatível com a arquitetura e evidência experimental.
- A memória episódica e coletiva está descrita em [MEMORY.md](ENGINE.md); o coordenador pode persistir episódios e conectar a classificação de descobertas.
- Integração completa, UI/threads e restauração continuam sem validação. Testes e builds estão reservados à etapa final.


## Adendo de status — 2026-12-03

O APK debug foi compilado nos CI #267–#270 e a suíte Python passou no CI #270 (491 aprovados, 2 ignorados, 1 aviso e 9 subtests). O visualizador de população e sua experiência em aparelho não foram validados por testes instrumentados ou físicos.

---

## Fonte consolidada: `TOPOLOGY_EVOLUTION.md`

# Evolução experimental de topologias neurais

## Implementação

`neural_link_game.evolution.topology` adiciona `TopologyMutationConfig` e `EvolvableTopologyMutator`. Cada mutação é determinística por seed e pode:

- adicionar um neurônio a uma camada oculta (ou criar a primeira camada oculta);
- remover um neurônio sem esvaziar a camada;
- podar uma conexão colocando seu peso em zero;
- reativar uma conexão zerada com peso inicial Xavier.

A poda/remoção é recusada quando desconectaria qualquer neurônio de saída de todos os caminhos de entrada. Pesos e biases não afetados são preservados.

`PopulationBreeder` aceita `topology_mutation_config` opcional. A mutação topológica ocorre após a mutação paramétrica nos descendentes não-elite. Elites preservam arquitetura e parâmetros. O seed da operação é derivado deterministicamente do seed de reprodução.

## Topologias heterogêneas

A população pode conter redes com diferentes quantidades de neurônios/camadas. Avaliação e preservação de diversidade usam `genetic_distance`, que combina diferença dos vetores serializados com penalidade de arquitetura. É uma heurística de pesquisa, não uma distância funcional entre redes. Checkpoints salvam a configuração de cada cérebro individualmente e reconstroem cada topologia sem exigir igualdade entre membros.

## Ativação

```python
from neural_link_game.evolution.topology import TopologyMutationConfig
from neural_link_game.evolution.coordinator import EvolutionCoordinator

coordinator = EvolutionCoordinator(
    topology_mutation_config=TopologyMutationConfig(
        add_neuron_probability=0.08,
        remove_neuron_probability=0.04,
        prune_connection_probability=0.04,
        regrow_connection_probability=0.04,
        maximum_neurons_per_layer=64,
    )
)
```

Sem configuração, o breeder mantém o comportamento anterior e não altera topologias.

## Limitações e validação pendente

- A métrica de distância é aproximada e pode comparar posições de parâmetros que mudaram de significado após alteração estrutural.
- A mutação preserva conectividade de entrada para todas as saídas, mas não garante melhoria de fitness.
- Não existe especiação, nichos, compatibilidade histórica ou crossover topológico.
- Os testes foram escritos, não executados. Nenhum experimento comparativo foi executado; a pesquisa deve comparar baseline fixo, mutação paramétrica e mutação topológica com seeds e fases idênticas.

---

## Fonte consolidada: `CURRICULUM.md`

# Curriculum e generalização

## Variações determinísticas de fases

O módulo `neural_link_game.curriculum` fornece `PhaseVariationGenerator`, que cria uma cópia independente de uma fase-fonte com:

- posição da chegada variada dentro dos limites do mapa;
- geometria de paredes, obstáculos, plataformas, portas e obstáculos móveis escalada conforme a dificuldade;
- identidade de fase própria para impedir que memória contextual da fase-fonte seja aplicada cegamente;
- metadados de proveniência com fase/revisão de origem, semente, índice da variação e dificuldade;
- IDs de entidades e objetivos preservados para manter as referências lógicas da fase;
- metadados curriculares existentes (habilidades, coorte e origem de transferência) preservados junto da nova proveniência.

A geração é determinística para a mesma fase, semente, índice e configuração. A dificuldade aceita valores de 0 a 1 e controla a amplitude das alterações. Em dificuldade zero, a posição da chegada permanece exatamente igual à fase-fonte; dificuldades maiores deslocam a chegada em torno da posição original, limitada aos contornos do mapa. A fase original não é modificada.

## Corredores alternativos

`AlternativeRouteGenerator` cria uma variante com corredor alternativo deslocando obstáculos reposicionáveis na direção perpendicular ao eixo início-chegada. A semente controla uma pequena variação determinística do deslocamento, e a variante registra estratégia, lado e afastamento nos metadados. O gerador exige início, chegada e ao menos um elemento `obstacle`; paredes estruturais não são movidas. O deslocamento é limitado aos contornos do mapa.

Essa operação altera a geometria do cenário, mas não prova por si só que existe uma rota fisicamente alcançável em todas as combinações. A validação de navegabilidade permanece reservada à etapa final.

## Mapas inéditos para avaliação

`NovelPhaseGenerator` cria uma fase com identidade própria a partir de uma fase-fonte, reorganizando deterministicamente os obstáculos dentro do mapa. O posicionamento mantém uma faixa livre em torno do segmento início-chegada e separação entre obstáculos, para preservar ao menos um corredor direto na geometria inicial. A fase recebe metadados `novel_evaluation_map` e a versão do gerador. Se não houver espaço suficiente para posicionar os obstáculos sem invadir o corredor, o gerador falha explicitamente em vez de produzir silenciosamente um mapa inválido.

Esse gerador produz layouts inéditos a partir de uma estrutura-base; não cria ainda novas mecânicas ou topologias arbitrárias. A navegabilidade com colisores e dimensões reais ainda precisa ser confirmada na validação final.

## Separação entre treino e avaliação

`PhaseDatasetSplitter` divide fases em conjuntos de treino e avaliação agrupando cada variante pela sua fase-fonte. Assim, uma fase original não fica no treino enquanto uma variante dela aparece na avaliação. A separação é determinística por semente, exige pelo menos duas fases-fonte distintas, rejeita identidades de fase duplicadas/inconsistentes e garante ao menos uma fonte em cada conjunto. A proporção de avaliação é configurável entre 0 e 1, sem incluir os extremos.

A separação não cria sozinha fases inéditas: ela impede vazamento entre as fases fornecidas. A geração e curadoria de um conjunto suficientemente diverso continua sendo responsabilidade do pipeline de curriculum.

## Progressão gradual de dificuldade

`DifficultyScheduler` acompanha uma janela configurável de resultados booleanos. Quando a taxa de sucesso atinge o limiar superior, aumenta a dificuldade em um passo limitado; quando cai abaixo do limiar inferior, reduz em um passo. A faixa mínima/máxima, tamanho da janela, limiares e tamanho do passo são configuráveis. O estado, incluindo resultados recentes ainda não suficientes para uma decisão, pode ser serializado e restaurado.

A política não executa episódios nem decide sozinha quais mapas devem ser apresentados: ela fornece o nível de dificuldade atual para o orquestrador de curriculum.

## Orquestração de treino entre fases

`CurriculumTrainingOrchestrator` conecta o scheduler ao `EvolutionCoordinator`. Em cada geração, usa a taxa de conclusão da população executada para produzir uma observação agregada (a geração é considerada bem-sucedida quando a taxa atinge `generation_success_threshold`). A janela do scheduler, portanto, representa gerações, e não indivíduos.

Após cada geração, o provedor de fases recebe `(dificuldade, próxima_geração, seed)` e retorna uma nova `PhaseDocument`. O orquestrador recria os episódios da próxima geração nessa fase, preservando IDs, linhagem e uma cópia integral dos pesos/biases de cada cérebro. A conexão dos sensores valida a compatibilidade da interface antes de substituir os episódios. Se a construção de qualquer episódio falhar, a troca não é aplicada parcialmente.

O estado serializável do scheduler, ledger de habilidades, observações de retenção/transferência e resultados por coorte é mantido nos metadados da população. Quando há repositório de checkpoints, o orquestrador grava checkpoints adicionais nas fronteiras de troca de fase e também no encerramento, para preservar o estado curricular final. A restauração desses dados ocorre automaticamente ao iniciar com uma população que contenha os metadados.

Uso básico:

```python
from neural_link_game.curriculum import CurriculumTrainingOrchestrator

trainer = CurriculumTrainingOrchestrator(
    coordinator,
    phase_provider=lambda difficulty, generation, seed: variation_generator.generate(
        source_phase,
        seed=seed,
        variation_index=generation,
        difficulty=difficulty,
    ).variant,
)
result = trainer.run(
    population,
    generation_count=100,
    seed=123,
    parallel=True,
)
```

O provedor é responsável por escolher a fase-fonte, aplicar as variações desejadas e manter a dimensão/semântica dos sensores compatível. O limiar de sucesso por geração e a política de dificuldade são configuráveis.

## Registro explícito de habilidades

Uma fase pode declarar habilidades em `phase.metadata["curriculum"]["skills"]`. Cada entrada contém `skill_id`, `objective_ids` e uma descrição opcional. Exemplo:

```python
phase.metadata.setdefault("curriculum", {})["skills"] = [
    {
        "skill_id": "coletar-chave",
        "description": "Coletar a chave antes de alcançar a saída",
        "objective_ids": ["collect-key"],
    }
]
```

`SkillLedger` registra, por indivíduo, fase, revisão, geração e episódio, quais objetivos exigidos foram efetivamente concluídos. Uma habilidade só é marcada como demonstrada quando todos os IDs declarados aparecem com estado `completed`; score, sobrevivência ou conclusão genérica da fase não são usados como substitutos. Evidências negativas/incompletas também ficam registradas, permitindo comparar tentativas posteriores. O ledger é serializado nos metadados da população e acompanha os checkpoints.

## Retenção e reintrodução de fases

`RetentionTracker` agenda uma nova avaliação após um intervalo configurável de gerações, usando somente habilidades que já possuem demonstração explícita. Como a evolução substitui os membros a cada geração, a avaliação é atribuída aos descendentes atuais do demonstrador usando o grafo de genealogia; cada resultado preserva o ID do membro que originou a habilidade. `PhaseReintroductionScheduler` recebe um arquivo de fases-fonte e seleciona deterministicamente, por seed, até o limite configurado de fases vencidas por geração. O `CurriculumTrainingOrchestrator` pode receber esse scheduler; quando há uma avaliação vencida, a fase arquivada é reapresentada antes de pedir uma nova variação ao provedor. A fase é copiada antes de receber os metadados específicos de cada descendente.

Na reintrodução, os objetivos que compõem cada habilidade são verificados novamente. O resultado é registrado por indivíduo, habilidade, fase-fonte e geração original, com o intervalo transcorrido. A taxa de retenção considera apenas avaliações efetivamente realizadas. Para habilitar o fluxo, forneça `reintroduction_scheduler=PhaseReintroductionScheduler(phase_archive={...})` e mantenha as definições de habilidades na metadata da fase arquivada.

## Transferência entre fases

Uma fase-alvo pode declarar `phase.metadata["curriculum"]["transfer_from_phase_id"]` e repetir as definições explícitas de habilidades/objetivos relevantes. O orquestrador compara a conclusão dos objetivos na fase-alvo com evidência anterior da mesma habilidade na fase-fonte, aceitando também os IDs dos progenitores diretos do indivíduo. `TransferTracker` mantém tentativas elegíveis e taxa de transferência; uma execução sem evidência na origem não é contada como transferência positiva.

## Detecção de dependência de mapas decorados

`OverfittingDetector` compara taxas de sucesso de coortes explicitamente rotuladas como `training`, `evaluation` e `novel`. O orquestrador registra os resultados por episódio e classifica mapas com metadata `novel_evaluation_map` como `novel`; outras fases são `training` por padrão. Para fases do conjunto de avaliação, defina `phase.metadata["curriculum"]["cohort"] = "evaluation"`. O relatório calcula as diferenças treino-avaliação e treino-mapa-inédito e sinaliza dependência excessiva quando alguma diferença positiva ultrapassa o limite configurado. Amostras ausentes são reportadas como `None`, não como zero.

## Limites atuais

A implementação atual cobre variações, corredores alternativos, mapas inéditos baseados em fase-fonte, separação sem vazamento, progressão, habilidades explícitas, retenção por linhagem, transferência e comparação entre coortes. Ainda não gera topologias arbitrárias nem novas mecânicas; a navegabilidade física real dos mapas e a eficácia empírica do curriculum permanecem pendentes de validação final.

## Uso

```python
from neural_link_game.curriculum import (
    AlternativeRouteGenerator,
    PhaseDatasetSplitter,
    PhaseVariationGenerator,
)

generator = PhaseVariationGenerator()
variation = generator.generate(
    phase,
    seed=42,
    variation_index=0,
    difficulty=0.25,
)
variant_phase = variation.variant

route_variant = AlternativeRouteGenerator().generate(
    phase, seed=42, variation_index=1, side=-1
).variant
```

## Validação

Não foram executados testes ou builds durante a implementação do roadmap. A integração e os casos-limite do gerador estão reservados à etapa final de validação.

---

## Fonte consolidada: `ADVANCED_CHALLENGES.md`

# Desafios avançados e interações

Este documento descreve os comportamentos adicionados para a Fase 17. A configuração de cada desafio continua declarativa no documento de fase; o motor executa as regras sem acoplar a lógica ao cérebro.

## Armadilhas e saúde

Elementos `trap` e `damage_zone` aceitam `damage`, `trigger`, `trigger_range` e `delay_seconds`. Os modos disponíveis são:

- `contact`: aplica dano ao tocar na zona;
- `proximity`: aplica dano ao entrar no alcance configurado;
- `timed`: acumula tempo enquanto o agente permanece na zona e aplica dano ao atingir o atraso.

Indivíduos possuem `Health` com vida inicial 3. O dano é aplicado uma vez por ativação; armadilhas de contato/proximidade rearmam depois que o agente sai do alcance. Armadilhas temporizadas são de disparo único nesta versão. O estado de saúde e o inventário fazem parte dos snapshots do indivíduo.

## Rotas cíclicas, inimigos e teletransporte

Obstáculos móveis e inimigos em patrulha aceitam `loop: true` para percorrer os pontos da rota em ciclo, retornando ao primeiro ponto; sem essa opção, mantêm o comportamento de ida e volta. Inimigos também mantêm os comportamentos `patrol`, `pursue` e `guard`, com estados de cenário.

Teletransportadores devem apontar para outro teletransportador existente. O destino pode declarar `dangerous: true`; ao chegar nele, o agente recebe evento de teletransporte e é derrotado. `cooldown_steps` e rearmamento após sair das zonas evitam teletransporte repetido enquanto o agente permanece sobre os pads.

## Inventário e portas condicionais

Coletar uma chave adiciona seu `key_id` ao inventário do indivíduo. Uma porta com `key_id` não abre sem a chave correspondente. A fase deve conter uma entidade `key` com o mesmo identificador. Regras podem usar a condição `has_item` para abrir a porta quando a chave já estiver no inventário.

Exemplo de regra em uma porta:

```json
{
  "condition": {"type": "has_item", "item_id": "blue-key"},
  "actions": [{"type": "open_door", "door_entity_id": "door-blue"}],
  "once": true
}
```

## Pegar, carregar, soltar e empurrar

O elemento `crate` é um objeto físico móvel, com suporte a `auto_pickup` e `maximum_impulse`. `CarrySystem` oferece operações de pegar, soltar e empurrar, sempre com limite de proximidade. Objetos carregados acompanham o indivíduo com offset configurável pelo componente.

As regras de cenário expõem ações `pickup`, `drop_carried` e `push`. A ação `neutralize` desativa um inimigo/entidade e registra sua derrota. Um objetivo `transport` pode exigir que uma caixa seja levada até uma entidade de destino; ao completar, o objeto carregado é solto automaticamente.

Exemplo de regra em uma caixa:

```json
{
  "condition": {"type": "proximity", "target_entity_id": "$agent", "radius": 1.0},
  "actions": [{"type": "pickup"}],
  "once": true
}
```

Exemplo de empurrão:

```json
{
  "condition": {"type": "proximity", "target_entity_id": "$agent", "radius": 1.0},
  "actions": [{"type": "push", "target_entity_id": "crate-01", "impulse": 2.0}],
  "once": true
}
```

## Enigmas simples e compostos

Enigmas simples podem combinar coleta de chave, condição de inventário e abertura de porta. Enigmas compostos usam `ObjectiveGraph` com pré-requisitos, grupos `all/any`, condições e objetivos de coleta, ativação, sobrevivência, eliminação, evitar e transporte. Isso permite sequências como explorar uma sala, coletar uma chave, neutralizar um guarda, carregar uma caixa até um mecanismo e retornar à saída.

## Limites ainda abertos

- A interação neural ainda não possui uma saída dedicada para comandos manuais de pegar/soltar/empurrar. Nesta etapa, as ações são acionadas por regras de fase ou coleta automática configurada.
- A neutralização é uma ação de regra; não há sistema de combate com armas, munição ou animação.
- O transporte exige que a fase declare explicitamente o objetivo e as entidades envolvidas.
- A combinação de habilidades antigas em mapas compostos e a navegabilidade física permanecem pendentes de validação final.
- Não foram executados testes ou builds nesta etapa.


## Adendo de validação — 2026-12-03

A suíte Python passou no CI #270 (491 aprovados, 2 ignorados, 1 aviso e 9 subtests aprovados). Isso não comprova que a combinação de habilidades antigas, a navegabilidade física de todos os mapas compostos ou a resolução autônoma dos desafios tenha sido demonstrada em experimentos. Essas métricas permanecem pendentes.

---

## Fonte consolidada: `BODY_PROFILES.md`

# Perfis corporais e interfaces sensório-motoras

## Objetivo

A Fase 20 demonstra que o corpo de um indivíduo pode mudar sem alterar a responsabilidade do cérebro, da população, da evolução ou da memória. O contrato entre corpo e cérebro é um vetor de observações de dimensão declarada e um vetor de ações com semântica identificada.

## Perfis implementados

| Perfil | Geometria | Ação | Observação padrão |
|---|---|---|---:|
| circle_v1 | CircleVisual + CircleCollider | direction_xy_v1, 2 saídas | 26 valores |
| rectangle_differential_v1 | RectangleVisual + RectangleCollider | differential_drive_v1, 2 saídas | 28 valores |

BodyProfile descreve IDs de corpo, visual, colisor, schema de ação, quantidade de saídas e schema ordenado dos sensores. A assinatura é consultável por ModularIndividual.body_profile e gravada nos metadados da população.

## Corpo retangular experimental

O corpo retangular usa origem local central e dimensões configuráveis. Seu colisor é independente do visual e pode ter largura/altura próprias. DifferentialDriveMovement interpreta as duas saídas como comando da roda esquerda e direita, normalizadas em [-1, 1]. A média determina velocidade linear e a diferença determina velocidade angular.

A ação é aplicada ao transform e ao PhysicsBody; o motor continua responsável por integrar a posição e resolver colisões. O motor suporta contatos retângulo-retângulo, retângulo-círculo e limites do mundo. Zonas circulares usam uma aproximação por raio envolvente para o corpo retangular, portanto a precisão de contato em cantos ainda deve ser avaliada na validação final.

## Sensores

A suite retangular mantém estado próprio, raios, contato, vetor da chegada e proximidade, adicionando BodyDimensionsSensor. Esse sensor fornece largura e altura normalizadas pelo limite configurado. O cérebro não consulta componentes diretamente: recebe apenas o vetor final produzido por SensorSuite.

O usuário pode substituir a suite padrão via metadata agent_sensors. O corpo pode ser escolhido em agent_body, por exemplo:

```json
{
  "agent_body": {
    "type": "rectangle",
    "width": 0.9,
    "height": 0.55,
    "collider_width": 0.9,
    "collider_height": 0.55,
    "max_wheel_speed": 1.0,
    "wheel_base": 0.72
  }
}
```

Sem agent_body, o círculo permanece como padrão. Sem agent_sensors, cada corpo recebe sua suite padrão.

## Compatibilidade neural e populacional

A MLP é criada usando SensorSuite.input_size e ModularIndividual.action_size. O contrato também valida action_schema. Assim, a população pode ser construída com corpos que declaram dimensões diferentes sem hardcode de 26 entradas. O perfil é armazenado nos metadados da população/checkpoint.

O corpo circular padrão permanece com 26 entradas e duas saídas direcionais. O corpo retangular padrão tem 28 entradas e duas saídas diferenciais. As duas MLPs têm topologias de entrada distintas; não se presume que seus pesos sejam diretamente intercambiáveis.

## Persistência

Snapshots de indivíduo passam ao schema 2 e guardam tipo de corpo, dimensões visuais/físicas, base entre rodas, comandos, sensores e estado físico. O leitor continua aceitando schema 1 como corpo circular, preservando compatibilidade retroativa. A validação de round-trip está coberta por testes escritos, ainda não executados.

## Limites e pendências

- A transferência de habilidades entre os dois corpos ainda não está definida nem demonstrada.
- Não há registry público de plugins de corpos; a extensão ainda passa pelas factories do indivíduo e carregador de fase.
- Zonas circulares usam raio envolvente para o corpo retangular.
- A física retangular não inclui CCD, polígonos arbitrários nem solver de empilhamento.
- Robôs articulados, humanoides e animais ficam adiados até os fundamentos serem validados.
- Nenhum teste, build ou experimento foi executado durante esta etapa, conforme a regra do projeto.


## Registro de transferência de habilidades

O SkillLedger registra, junto à evidência, o body_id, action_schema e schema ordenado dos sensores do indivíduo que demonstrou a habilidade. SkillTransferRegistry compara o perfil de origem com o perfil de destino usando regras explícitas. As regras iniciais cobrem navegação até objetivo, prevenção de perigos e aproximação de itens, desde que os dois perfis exponham os sensores e schemas de ação exigidos.

A avaliação registra elegibilidade semântica, não uma transferência automática de pesos. Como o círculo tem 26 entradas e o retângulo 28, os parâmetros da MLP não são copiados diretamente. Um mecanismo de adaptação de política/representação entre topologias permanece pesquisa futura.


## Adendo de validação — 2026-12-03

As frases anteriores que diziam que os testes automatizados estavam “reservados para a validação final” descrevem o estado da documentação na data original e estão superadas quanto à execução da suíte Python. O CI #270 executou o conjunto completo de testes do repositório: 491 aprovados, 2 ignorados, 1 aviso e 9 subtests aprovados ([execução](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47005266940)).

O log não apresenta uma contagem individual por subsistema, portanto este resultado não deve ser interpretado como prova de que cada requisito descrito neste documento está coberto por um teste específico. O workflow não executa JUnit/Kotlin, testes instrumentados ou validação em aparelho. Experimentos empíricos, benchmarks e cenários físicos mais amplos continuam pendentes quando não houver evidência específica registrada.

---

## Fonte consolidada: `CONTEXTUAL_PLANNING.md`

# Planejamento contextual em ciclos de 10 turnos

## Estado

`evolution/planning.py` e `evolution/repetition.py` são módulos puros. O pacote 6 os liga ao
`EpisodeRunner` por `engine/individual_planning.py`, de forma opt-in
(`EpisodeRunner.contextual_planning_enabled`, padrão desligado; executor: `--contextual-planning`).
Escrito e coberto por `tests/test_individual_planning.py`; nenhum experimento foi executado.

## Integração ao episódio (pacote 6)

- **Saída `plan_mode`:** uma saída neural extra, depois da decisão do chat espacial quando esta existe
  (`extra_output_size`). Faixas da saída `tanh`: [-1, -1/3) explorar; [-1/3, 1/3] livre; (1/3, 1] seguir
  caminho conhecido/verificar. Ligar o recurso muda o tamanho da rede.
- **Alvo:** célula a 3 passos na direção da ação do cérebro (sem comando de movimento, não há alvo).
  O estado do alvo (conhecido/desconhecido) vem só do mapa individual da vida. Evidência de destino
  conhecido só existe no modo `seguir caminho conhecido` com alvo conhecido.
- **Janela e replanejamento:** plano de 10 passos; novo plano quando a janela acaba, o modo muda ou o alvo
  é alcançado. Trocar de plano é livre e não zera a sequência improdutiva.
- **Avaliação por passo:** `RepetitionTracker` (D9) + `ContextualPlanning`, com o conhecimento do momento.
  A novidade da célula é medida antes de a visita entrar no mapa. Eventos de interação do próprio indivíduo
  reconhecidos como informação/ação relevante: item coletado, pego, solto ou empurrado; porta aberta;
  entidade ativada ou derrotada.
- **Penalidade D9:** `-1` após 10 repetições consecutivas explicitamente confirmadas pelo contexto,
  aplicada como `aimless_repetition`. O sinal de confirmação chega por
  `EpisodeRunner.step(..., confirmed_unproductive_repetition=True)`; a ausência desse sinal não é
  substituída por inferência baseada apenas em retorno, imobilidade ou falta de descoberta.
- **Penalidade -30:** a terceira entrada só é elegível quando o mesmo passo traz confirmação contextual
  D9. Contagem isolada nunca aplica a penalidade. O alerta coletivo só é publicado depois da aplicação.
- **Inatividade -50:** após 10 passos consecutivos sem deslocamento e sem evento de ação relevante
  (item coletado, pego, solto ou empurrado; porta aberta; entidade ativada ou derrotada; objetivo concluído).
  O chamador também pode marcar
  uma espera/ação contextual necessária com `action_relevant=True` em `EpisodeRunner.step()`. Aplica-se
  nos dois regimes; comando de movimento bloqueado não conta como deslocamento nem como ação relevante.
- **Pressão global:** `-10` por intervalo sem descoberta global nova e válida, nos dois regimes.
  Qualquer descoberta global nova (espacial ou semântica, como item coletado, porta aberta ou
  entidade ativada) reinicia o relógio. Somente descoberta espacial atualiza a referência geométrica
  usada para estimar o intervalo; descoberta sem posição não inventa célula nem distância.
- **Registro de fim de vida:** `planning_summary` (planos por modo, replanejamentos, motivos das avaliações,
  penalidades e ticks) vai para o metadata `contextual_planning` do registro do episódio e para os
  registros `life_ended`/`recent_lives` do executor.
- **Limitações:** `served_known_need` e `responded_to_observed_threat` ainda não são produzidos (ficam
  falsos); a ação executada pode diferir da neural quando uma memória reproduz outra ação, mas o plano
  usa a direção da decisão neural.

## Princípios

- O indivíduo escolhe livremente seus objetivos intermediários.
- Ele declara uma intenção para até 10 turnos.
- Pode substituir o plano a qualquer momento, sem punição por mudar de ideia.
- Ao terminar a janela, precisa declarar uma nova intenção antes da próxima ação.
- O plano é uma previsão/intenção, não uma ordem rígida. O indivíduo pode reagir a acontecimentos inesperados.
- Não é obrigatório investigar portas, objetos, criaturas, recursos ou qualquer descoberta.
- O motor não pode usar a posição de B, distância até B, direção de B ou qualquer dado oculto para avaliar planos.
- A avaliação usa somente observações, consequências e referências de conhecimento disponíveis ao próprio indivíduo.

## Critério contextual

Uma ação é considerada justificada quando, conforme a evidência fornecida pelo ambiente/controlador:

- segue um plano cujo destino ainda é desconhecido para aquele indivíduo, considerando apenas as mensagens e evidências que ele já recebeu;
- segue um plano para destino conhecido sustentado por referências de conhecimento acessíveis ao indivíduo;
- explora uma área desconhecida ou produz informação nova;
- atende uma necessidade conhecida;
- responde a uma ameaça observada.

Assim, atravessar células conhecidas/vermelhas para alcançar uma região desconhecida não é punido. Ir a uma região conhecida pode ser válido se houver uma razão aprendida, como fugir de um perigo ou atender uma necessidade. A cor/estado de descoberta não é, por si só, uma medida de perigo.

## Penalidade por andar a esmo

A penalidade exige evidência explícita de repetição de comportamento conhecido e improdutivo. Ausência de descoberta, ausência de recompensa ou uma ação isolada sem progresso não bastam.

A implementação inicial aplica `-1` após dez ações consecutivas marcadas como repetição conhecida sem propósito. O valor é configurável pelo experimento. Uma ação contextualizada interrompe a sequência. A penalidade não é aplicada por simples mudança de plano.

### Repetição comprovada (decisão D9)

`evolution/repetition.py` não presume improdutividade a partir de uma reentrada recente, de uma ação obstruída, de imobilidade isolada ou da falta de descoberta. Esses fatos são sinais diagnósticos, não prova de ausência de propósito. O chamador deve fornecer `confirmed_unproductive_repetition=True` somente quando uma avaliação contextual independente confirmar comportamento sem finalidade. O `EpisodeRunner` encaminha esse sinal ao `IndividualPlanner`; sem ele, a sequência D9 não cresce.

Ações que sempre prevalecem sobre a confirmação: célula inédita para o indivíduo, informação nova ou coerência com plano conhecido. Imobilidade sem comando é tratada pelo contador de inatividade; comando bloqueado é neutro para D9. Isso impede duplicar o -50 com um -1 pelo mesmo período parado.

Ação neutra, reentrada ou obstruída zera a sequência. São necessárias 10 confirmações consecutivas para aplicar `-1`. Uma terceira entrada na mesma célula só aplica `-30` quando o passo também contém essa confirmação contextual explícita. O objetivo oculto e sua localização nunca participam da avaliação.

## Contrato de integração

O controlador/ambiente deve fornecer `PlanIntent` e `ActionAssessment`. O estado do destino pode ser atualizado no meio da janela quando o indivíduo recebe uma mensagem coletiva; uma área só deixa de ser desconhecida para ele depois que essa informação chega ao seu conhecimento:

- `PlanIntent.purpose`: descrição genérica da intenção, sem lista fechada de objetivos.
- `target_ref` e `target_knowledge`: destino e estado conhecido/desconhecido segundo o conhecimento do indivíduo.
- `evidence_refs`: referências de conhecimento que justificam um destino conhecido.
- `ActionAssessment`: coerência com o plano, exploração de desconhecido, informação nova, necessidade atendida, ameaça observada, repetição improdutiva e, quando necessário, estado atualizado do destino.

A memória coletiva central não pode ser consultada como se o indivíduo soubesse tudo que está armazenado nela. Mensagens não recebidas não podem justificar punição.

O avaliador não recebe coordenadas do objetivo oculto nem pode inferir intenção a partir delas. Os campos de avaliação precisam ser produzidos a partir do contexto perceptível ao indivíduo, não de uma análise privilegiada do pesquisador.

## Pontuação de descoberta

Este componente não altera a pontuação global de descoberta. A regra existente permanece: `+2` somente na primeira descoberta global de cada bloco; blocos já anunciados não geram nova recompensa. A avaliação contextual é uma dimensão separada.

## Próxima etapa de integração

Antes de ativar em um experimento:
1. Ligar a declaração de intenção à interface de decisão do indivíduo, sem depender de LLM ou linguagem natural.
2. Ligar as evidências de contexto ao conhecimento individual/coletivo que foi efetivamente entregue ao indivíduo.
3. Garantir que o avaliador nunca receba estado privilegiado do ambiente.
4. Integrar a penalidade ao `ScoreTracker` por evento auditável.
5. Manter o recurso opt-in e testar em um experimento novo, com banco e memória zerados.

## Mapa parcial disponível ao planejador

O planejador deve consultar somente `EpisodeRunner.spatial_map_knowledge`. Esse mapa combina o legado espacial dos ancestrais, as células alcançadas pelo próprio indivíduo e as mensagens de descoberta que ele decidiu aceitar. Mensagens `area-discovery` recebidas ficam pendentes até uma decisão explícita por `accept_collective_map_message(message_id)` ou `ignore_collective_map_message(message_id)`.

O mapa global do observatório nunca pode ser usado como entrada do planejador individual. Uma informação recebida e ainda não aceita não pode justificar um destino conhecido nem alterar a avaliação contextual.


## Estado no executor A→B (2026-12-03)

Embora `EpisodeRunner` mantenha o recurso experimental desligado por padrão em usos genéricos, o executor de população A→B agora o ativa sempre. Não existe mais argumento CLI para ligar/desligar planejamento contextual no experimento A→B. O modo de penalidade permanece uma configuração separada; a ativação do planejador não altera por si só o regime de penalidades legado.

---

## Fonte consolidada: `MEMORY.md`

# Memória individual e coletiva

## Separação de responsabilidades

O projeto mantém dois acervos distintos:

- **Memória episódica individual:** guarda o que um indivíduo observou, fez e recebeu como consequência em cada execução. Ela preserva a trajetória e as transições, mesmo depois que o indivíduo morre ou deixa a população.
- **Memória coletiva:** guarda descobertas contextualizadas que podem ser consultadas por outros indivíduos. Ela não é uma cópia de pesos neurais nem substitui a experiência episódica.

Uma descoberta coletiva não transfere automaticamente o cérebro, os parâmetros ou a política de ação de seu autor.

## Memória episódica

`EpisodeMemoryRepository` usa SQLite da biblioteca padrão e armazena:
- identidade única do episódio, indivíduo e geração;
- fase e revisão exatas;
- resultado, pontuação e tick final;
- métricas e transições de experiência;
- registro serializado do episódio;
- snapshots inicial e final.

Os registros são append-only. Um ID de episódio já existente não é sobrescrito.

Exemplo de configuração:

```python
from neural_link_game.persistence.experience_repository import EpisodeMemoryRepository

episodes = EpisodeMemoryRepository(".neural_link_game/memory/episodes.sqlite3")
```

O `EvolutionCoordinator` pode receber esse repositório por `episode_memory_repository`. Cada episódio é persistido no instante em que termina, sem esperar o restante da população e independentemente de pontuação ou seleção.

## Memória coletiva

`CollectiveMemory` usa SQLite e separa descoberta, evidências e histórico de validação.

Cada registro inclui:
- ID semântico informado pelo produtor;
- fase, revisão e contexto explícitos;
- estado observado, ação, consequência e metadados;
- status `candidate`, `validated`, `refuted` ou `disputed`;
- confiança, primeira/última ocorrência e contagem de observações;
- evidências com indivíduo, geração, episódio e tick de origem.

A chave de deduplicação combina fase, revisão, contexto e ID da descoberta. O contexto é obrigatório na classificação coletiva para impedir que um fato local seja tratado como universal. A mesma descoberta em outra fase/revisão/contexto forma outro registro. Uma descoberta reportada como validada precisa conter evidências não vazias de estado, ação e consequência; a validação posterior também rejeita registros sem esses três elementos. Esses dados completos são preservados no acervo de auditoria do pesquisador. A interface de consulta dos agentes filtra estados/observações brutas, ações, vetores e dados espaciais antes de disponibilizar os resultados.

A classificação e a inserção da evidência são transacionais. A primeira ocorrência contextual retorna `True`, mas permanece como candidata e não é disponibilizada ao cérebro. A promoção para `validated` exige evidências elegíveis de pelo menos dois indivíduos distintos; repetição do mesmo indivíduo não conta como segunda fonte. A consulta do agente só expõe o registro depois da promoção. A recompensa +2 é criada uma única vez e atribuída à primeira evidência, não ao segundo confirmador. A memória não consulta score, status de vida ou flag de eliminação do autor.

Exemplo:

```python
from neural_link_game.memory.collective_memory import CollectiveMemory

memory = CollectiveMemory(".neural_link_game/memory/collective.sqlite3")

is_new = memory.classify_and_record(
    "corredor-seguro-norte",
    phase_id="fase-labirinto",
    phase_revision=3,
    context_id="setor-norte-com-porta-aberta",
    individual_id="agent-001",
    generation=4,
    episode_id="episode-uuid",
    tick=128,
    metadata={
        "state": {"x": 12, "y": 8},
        "action": {"move": "north"},
        "consequence": {"event": "safe_passage"},
    },
    validated=True,
)
```

O `EpisodeRunner.report_discovery()` aceita o classificador conectado pelo `EvolutionCoordinator`. Quando a memória coletiva está configurada no coordenador, a novidade é decidida pelo repositório, não pelo booleano fornecido pelo chamador. O método de episódio registra uma confirmação observacional elegível, mas não valida sozinho a descoberta: a memória exige duas fontes individuais distintas no mesmo contexto. O método direto também permite registrar evidências não elegíveis com `validated=False`. Com memória conectada, o EpisodeRunner produz descobertas automaticamente para célula nova, item coletado, porta aberta, entidade ativada, objetivo concluído e solução da fase. A solução permanece candidata até uma segunda confirmação independente. Outras interações sem produtor automático continuam exigindo chamadas explícitas das regras.

Validação posterior:

```python
memory.set_validation(
    record_id="record-id-retornado-na-busca",
    status="disputed",
    confidence=0.5,
    reviewer="manual-review",
    reason="Há evidência conflitante em outra tentativa.",
)
```

Cada alteração de validação acrescenta uma linha no histórico. Refutar ou disputar uma descoberta não apaga evidências anteriores.

## Uso na decisão

A memória episódica é privada: `EpisodeRunner.query_episodic_memory()` consulta somente episódios cujo `individual_id` corresponde à própria vida. A flag histórica `shared_episodic_memory` é mantida apenas para compatibilidade de checkpoints antigos e não amplia o escopo da consulta.

A memória coletiva não escolhe ações nem reproduz comandos de outros indivíduos. `query_for_agent()` entrega fatos validados no contexto exato, filtrando observações brutas, estados sensoriais, ações, vetores, coordenadas, posições, direções e rotas. O cérebro continua produzindo a própria ação. O replay coletivo por `MemoryReplayPolicy` foi desativado no coordenador; `memory_replay_enabled` controla somente o replay episódico privado.

A `EpisodicReplayPolicy`, quando habilitada, pode reutilizar transições do próprio indivíduo, somente de episódios concluídos com sucesso, recompensa da transição não negativa e contexto pré-ação idêntico. Tentativas malsucedidas permanecem armazenadas para inspeção, mas não são reproduzidas como ações. A memória coletiva mantém resultados e evidências para consulta contextual, auditoria e pesquisa, sem transferir o vetor de ação do autor.

## Consulta e intercâmbio

- `query_for_agent()` devolve somente descobertas validadas na mesma fase, revisão e contexto. `EpisodeRunner.query_collective_memory()` disponibiliza essa consulta aos consumidores do episódio quando o coordenador conecta a memória.
- `search()` permite inspeção e filtros por fase, revisão, contexto e status, retornando evidências e histórico de validação.
- `export_json()` gera um documento versionado.
- `import_json()` importa de forma idempotente, sem duplicar IDs de registros ou evidências. A importação exige duas fontes individuais distintas e evidências próprias completas para aceitar status `validated`; ao juntar candidatos de bancos diferentes, recalcula a validação e cria a reivindicação única de +2 para a primeira evidência.
- A memória episódica oferece busca por indivíduo, geração ou fase e exportação/importação JSON. `EpisodeRunner.query_episodic_memory()` disponibiliza o histórico persistido do próprio indivíduo quando o repositório está conectado.

## Recompensas de validação tardia

Candidatos podem ser promovidos a `validated` por `set_validation()` ou quando uma nova evidência validada promove um candidato existente. A memória coletiva cria uma reivindicação única de recompensa, atribuída ao indivíduo/episódio da primeira evidência. `EvolutionCoordinator.apply_pending_discovery_rewards()` aplica essas reivindicações depois do lote e antes da avaliação/seleção da geração: atualiza o `ScoreTracker`, o histórico do membro e o registro episódico persistido. A reivindicação é idempotente e acompanha a exportação da memória coletiva.

Se a validação ocorrer depois da seleção da geração, o registro histórico do autor ainda pode receber o ajuste, mas a seleção já concluída não é refeita. Se o autor não estiver mais na população atual, é necessário ter o repositório episódico conectado para atualizar seu registro; sem ele, a reivindicação permanece pendente para processamento posterior.

## Limites desta versão

- A produção automática não cobre todas as semânticas possíveis do mundo: os produtores existentes cobrem célula nova, item, porta, entidade, objetivo e solução da fase. Outras regras devem chamar explicitamente `report_discovery()` com contexto e evidências.
- A validação semântica é responsabilidade do produtor/revisor; o repositório preserva estados e proveniência, mas não inventa que uma rota é segura. A recompensa +2 é aplicada quando o episódio reporta uma descoberta já validada; uma promoção manual posterior de candidato não reescreve retroativamente o score de um episódio encerrado.
- O cérebro ainda não consulta automaticamente a memória coletiva para escolher ações. A consulta contextual está disponível como API e será integrada no fluxo de decisão em uma etapa posterior.
- Os dados SQLite são locais ao caminho configurado. Backup, migração, recuperação e validação de integridade fazem parte das fases posteriores.
- Nenhum teste ou build foi executado durante a implementação; validação permanece reservada para a etapa final.


## Política de retenção não destrutiva

`MemoryRetentionPolicy` controla quais registros são considerados durante o replay, sem apagar ou alterar a memória coletiva/episódica persistida. Pode limitar idade em gerações, quantidade de registros recuperados por contexto e confiança mínima; para replay episódico, considera apenas episódios bem-sucedidos por padrão. A política é aplicada no caminho de consulta do EpisodeRunner e pode ser configurada pelo EvolutionCoordinator ou por cada variante do ResearchMatrixRunner.

Essa política não implementa compactação nem esquecimento físico. Ela separa retenção para consulta de preservação histórica: evidências antigas continuam disponíveis para auditoria, exportação e políticas futuras.

## Memória de aprendizagem consolidada no experimento A/B

O executor `run_a_to_b_population` não persiste mais episódios completos, replay integral, snapshots ou relatórios periódicos de posição. O histórico de execução bruto não é a memória de aprendizado.

`LearningMemoryRepository` mantém uma biblioteca compacta de padrões contexto-ação:
- registra somente transições com recompensa ou consequência relevante;
- não registra deslocamentos comuns sem resultado informativo;
- uma falha isolada não cria um registro permanente;
- uma falha só atualiza um padrão que já possua evidência positiva;
- um padrão precisa de pelo menos três evidências positivas para ser validado;
- padrões repetidamente refutados deixam de ser oferecidos como habilidades;
- a consulta devolve apenas padrões validados no contexto sensorial atual.

`LearnedSkillSensor` apresenta à rede neural três sinais: confiança da habilidade e os dois componentes da ação associada. Esses valores são contexto de entrada, não comandos. A rede de cada indivíduo continua escolhendo sua própria ação; nenhuma ação é copiada ou executada automaticamente.

O banco `learned-skills.sqlite3` guarda estatísticas agregadas e proveniência dos indivíduos que contribuíram. A memória semântica também deixou de registrar transições com recompensa zero. O conhecimento coletivo de descobertas e do mundo permanece separado da biblioteca de habilidades.

A memória episódica completa continua disponível como infraestrutura para outros experimentos que realmente precisem de replay ou auditoria, mas não é conectada ao executor A/B. O resumo de execução mantém métricas agregadas e eventos de linhagem, sem arquivo integral de movimentos.

## Chat coletivo estruturado

O EpisodeRunner oferece um canal de mensagens coletivo persistido em WorldKnowledgeMemory. Mensagens são append-only, identificadas por autor, geração, episódio, tick e destinatário. recipient_id=None transmite para toda a população; mensagens direcionadas só aparecem para o destinatário. Novas vidas consultam o mesmo histórico, portanto a morte do remetente não apaga suas descobertas.

A API send_collective_chat() aceita mensagens estruturadas dos tipos:

- area-discovery: área descoberta e classificação, como verde ou vermelha;
- interaction-result: objeto/ferramenta, alvo, resultado e consequência;
- object-property: propriedade descoberta de um objeto;
- npc-dialogue: diálogo, pergunta ou resposta de NPC;
- experience-note: experiência parcial, sucesso ou fracasso.

A API collective_chat_history() consulta o histórico e collective_chat_knowledge expõe as mensagens recebidas pela vida atual. O executor A/B já publica automaticamente descobertas de novas células como mensagens area-discovery; eventos observados de coleta, abertura de portas e ativação de entidades são publicados como interaction-result.

O chat compartilha fatos e evidências, não comandos de movimento nem ações para copiar. A ingestão mantém a proveniência e não descarta experiências por morte do autor. Tipos como object-property e npc-dialogue já fazem parte do protocolo para expansão do ambiente; dependem de produtores de eventos/interações próprios para serem gerados automaticamente.

**Interpretação semântica estruturada**

O módulo `SemanticKnowledgeMemory` recebe as mensagens coletivas e as converte em relações normalizadas com proveniência: sujeito, relação, alvo, resultado, contexto, consequências, autor, geração, episódio e tick. A tabela é append-only e deduplica pelo ID da mensagem, mantendo evidências de sucesso, fracasso e resultado parcial mesmo após a morte do autor.

Exemplos de consulta contextual:
- chave + porta 83 = tentativa de abrir a porta; isso não é generalizado para “chave funciona em madeira”;
- graveto + porta 83 = falha registrada, sem virar habilidade bem-sucedida;
- machado + destruição + material madeira = hipótese específica de que o machado pode destruir madeira;
- machado + monstro = evidência separada, com dano parcial e morte preservados.

`query_relation()` permite recuperar as evidências e `hypothesize_tool_material()` apresenta uma hipótese limitada ao material observado, com confiança, sucessos, falhas, parciais e proveniência. A ausência de evidência para pedra não herda automaticamente a conclusão sobre madeira.

O novo `CollectiveSemanticSensor` acrescenta quatro entradas à rede neural: presença de conhecimento, proporção de sucessos, proporção de falhas e confiança média das evidências. O cérebro recebe esses sinais antes de escolher sua ação; o sistema não reproduz a ação do indivíduo que descobriu o fato. O snapshot serializa a dimensão do sensor sem copiar o banco semântico.

**Limites desta etapa:** esses quatro sinais ainda são um resumo global da memória coletiva. A rede ainda não associa automaticamente cada entidade/material percebido no ambiente à consulta semântica correspondente, nem interpreta texto livre. A generalização contextual está disponível pela API, mas o elo entre percepção de objetos e recuperação contextual será uma próxima etapa. O protocolo aceita classificação verde/vermelha, mas o produtor automático atual ainda publica apenas novas células verdes. `npc-dialogue` é um tipo de mensagem disponível, não uma interação de NPC já ativa. Não se deve afirmar que o cérebro compreende linguagem ou que já resolve sozinho os exemplos completos da porta e do monstro.

---

## Fonte consolidada: `POPULATION_MEMORY_2_PLUS_X.md`

# Arquitetura de memória populacional 2+X

## Estado da implementação

A arquitetura 2+X é a arquitetura usada pelo executor A→B. O executor inicia com dez indivíduos ativos por padrão; o tamanho pode ser alterado explicitamente. O gerenciador mantém dois bancos centrais (herança e chat) mais X bancos individuais. O executor também mantém um banco auxiliar isolado por experimento, `collective.sqlite3`, para classificação de descobertas e depósito durável de mensagens; esse arquivo não é compartilhado entre experimentos nem contado por `PopulationMemoryManager.database_count`.

A regra é:
- um banco compartilhado de herança: `heritage.sqlite3`;
- um banco compartilhado de chat: `chat.sqlite3`;
- um banco SQLite por slot individual: `individuals/individual-NNNN.sqlite3`.

Com dez indivíduos ativos, o gerenciador cria doze arquivos SQLite: dois centrais e dez slots individuais. O executor A→B acrescenta um arquivo auxiliar do experimento (`collective.sqlite3`), totalizando treze arquivos SQLite nesse perfil. A quantidade de slots acompanha o pico de população simultânea e slots limpos são reutilizados.

## Bancos compartilhados

### `heritage.sqlite3`

Contém a memória canônica de herança e o conhecimento espacial persistente:
- `knowledge_records`: identidade canônica e payload consolidado;
- `knowledge_evidence`: evidências append-only com origem, geração, episódio, tick, resultado e detalhes;
- `individual_knowledge_refs`: referências dos indivíduos para registros canônicos;
- `consolidation_batches`: protocolo idempotente de consolidação e recuperação;
- tabelas de observação espacial do `WorldKnowledgeMemory`.

### `chat.sqlite3`

Contém as mensagens do `WorldKnowledgeMemory`. O canal transmite resultados e evidências estruturadas, sem vetores de ação, coordenadas, posições, direções ou rotas. Descobertas espaciais são publicadas como `experience-note` (resultado factual, sem localização); mensagens antigas do tipo `area-discovery` permanecem no banco para auditoria, mas não são ingeridas nem distribuídas aos cérebros. Os indivíduos leem continuamente com cursor crescente. O executor fecha uma rodada global depois de todos os passos e nascimentos; o TTL de duas rodadas envia mensagens expiradas ao depósito durável no banco auxiliar do experimento antes de apagá-las do chat.

Um recém-nascido começa no maior ID de mensagem existente no instante do nascimento. Portanto, não recebe retroativamente mensagens publicadas antes de existir. Mensagens endereçadas a outro indivíduo não são entregues. Não há fila de pendências.

### Banco auxiliar do experimento: `collective.sqlite3`

O executor A→B mantém neste arquivo as tabelas da `CollectiveMemory` (descobertas, evidências, histórico de validação e reivindicações de recompensa) e da `CollectiveExperienceDeposit` (`archive_cursor`, `context_aggregates` e `discrete_events`). A classificação global de descoberta continua sendo uma operação do ambiente para atribuir corretamente os +2 da primeira descoberta; isso não fornece ao cérebro coordenadas, direção ou distância até B. A separação evita que as gravações concorrentes do classificador disputem a transação por rodada da memória de herança/chat. O arquivo é exclusivo do experimento; o depósito é idempotente por cursor e arquiva antes da expiração das mensagens.

## Bancos individuais

Cada arquivo individual reúne, no mesmo SQLite:
- `inherited_refs`: IDs dos conhecimentos herdados e sua origem;
- `local_knowledge` e `local_evidence`: aprendizados próprios e descobertas;
- `semantic_contexts` e `semantic_evidence`: resultados associados aos contextos sensoriais;
- `learned_skills`: habilidades contextuais;
- `interpreted_semantic_evidence`: interpretação de mensagens recebidas;
- `individual_metadata`: versão do schema e identidade do slot.

Os três módulos semânticos usam tabelas separadas no mesmo arquivo individual. Assim não são criados três bancos por indivíduo.

## Herança por referência

No nascimento, `load_inheritance()` consulta uma vez as referências consolidadas do pai, cria as referências do descendente e devolve um snapshot em memória do processo. Os payloads ancestrais não são copiados para o banco individual.

O snapshot é conectado a:
- `SemanticMemory`, para recuperar estatísticas de contextos sensoriais herdados;
- `LearningMemoryRepository`, para consultar habilidades herdadas;
- `SemanticKnowledgeMemory`, para fornecer relações interpretadas herdadas.

Descobertas e outras evidências genéricas também são preservadas nas referências e ficam disponíveis no snapshot do episódio. Ainda não existe um sensor neural específico para consultar cada tipo de descoberta genérica por contexto espacial.

Durante a vida, as consultas contextuais dos sensores usam os dados locais e o snapshot herdado em memória. O cérebro não consulta continuamente o banco central de herança.

## Ciclo de vida conectado

1. **Nascimento:** o executor reserva um slot individual, carrega uma vez as referências ancestrais e inicializa os módulos de memória no mesmo arquivo SQLite.
2. **Vida:** o indivíduo grava seus resultados, habilidades, descobertas e mensagens interpretadas no próprio banco. O chat é consultado para novos resultados e evidências. A aceitação de conhecimento espacial por coordenada foi descontinuada: cada cérebro decide com base em sua própria percepção e nos fatos recebidos, sem receber uma posição para seguir.
3. **Ciclo de comunicação:** todos os indivíduos ativos consultam continuamente o chat. Ao fim de cada rodada global, o TTL avança; mensagens ficam disponíveis durante a rodada de publicação e as duas rodadas seguintes. Antes da expiração, o depósito arquiva os resultados no banco auxiliar do experimento; o cursor idempotente permite repetir o arquivamento se a exclusão do chat falhar.
4. **Morte:** o executor consolida as tabelas genéricas, contextuais, de habilidades e semânticas na herança, preservando evidências e procedência.
5. **Limpeza:** após o commit da herança, as tabelas de dados do banco individual são limpas e o slot pode ser reutilizado.
6. **Vitória:** a memória do vencedor também é consolidada. Vidas ainda ativas no encerramento por limite de rodadas ou interrupção mantêm seus bancos individuais intactos.

## Identidade da evidência semântica recebida

Uma mensagem publicada possui uma única identidade de origem no banco de chat do experimento. Quando vários indivíduos a recebem e a interpretam, cada banco individual pode manter sua interpretação local, mas a consolidação deve preservar a identidade da mensagem original:

- a evidência canônica usa remetente, episódio de origem e `message_id`;
- o receptor não integra a identidade da evidência nem é contado como novo autor;
- a primeira consolidação registra a evidência; consolidações posteriores da mesma mensagem não aumentam contagens;
- mensagens diferentes do mesmo remetente continuam sendo evidências distintas.

Receber, retransmitir ou herdar uma mensagem não equivale a produzir uma observação independente. A identidade canônica não substitui os critérios futuros de validação por fontes independentes.

## Segurança e recuperação

- `knowledge_key` identifica o fato; `evidence_hash` identifica cada evidência.
- Evidências independentes são preservadas mesmo quando compartilham a mesma identidade de conhecimento.
- `consolidation_id` é determinístico por indivíduo e episódio.
- Se o processo cair depois do commit central e antes da limpeza individual, o próximo `PopulationMemoryManager` executa `recover_committed_consolidations()`.
- Slots sem consolidação confirmada não são reutilizados automaticamente. Eles ficam identificados em `orphaned_slots`.
- A limpeza usa `DELETE` nas tabelas de dados e preserva o schema. Não executa `VACUUM` a cada morte.
- Mensagens de chat não recebidas são descartadas no limite do ciclo, sem reentrega posterior.

## Como iniciar o modo 2+X

O executor A→B já usa 2+X por padrão. Para iniciar uma execução nova e separada:

```bash
PYTHONPATH=src python -u -m neural_link_game.examples.run_a_to_b_population
```

Os caminhos padrão desse modo são:
- resultado: `artifacts/a-to-b-2plusx/result.json`;
- memória: `artifacts/a-to-b-2plusx/memory/`.

O tamanho da população pode ser definido com `--population-size X`. A execução continua usando vidas de 400 passos, limite de pontuação -30 e até 5.000 rodadas globais por padrão. O destino continua oculto dos sensores e das decisões.

## Validação pendente

A integração foi conectada no código, mas ainda precisa passar pela validação automatizada e por uma execução experimental isolada. Não iniciar sobre diretórios de artefatos existentes. A primeira validação deve usar um diretório de artefatos vazio e conferir:
1. criação de exatamente dois bancos centrais (`heritage.sqlite3` e `chat.sqlite3`), X bancos individuais e um banco auxiliar do experimento (`collective.sqlite3`);
2. leitura de herança no nascimento e ausência de leituras do banco de herança pelos sensores durante a vida;
3. persistência local de descobertas, resultados, habilidades e mensagens interpretadas;
4. consulta contínua do chat, expiração TTL após duas rodadas e arquivamento transacional antes da limpeza;
5. consolidação idempotente e reutilização segura dos bancos individuais;
6. preservação dos bancos das vidas ainda ativas se a execução for interrompida.

---

## Fonte consolidada: `COOPERATION.md`

# Cooperação multi-indivíduo (Fase 22)

## Estado do protótipo

O pacote `neural_link_game.cooperation` contém primitivas opcionais, mantendo o modo independente como padrão:

- `TeamCommunicationBus`: mensagens numéricas com remetente, destinatário opcional (broadcast), canal, tick, TTL, sequência determinística, capacidade limitada, métricas e snapshot/restauração.
- `SharedObjectiveBoard`: objetivos comuns com reivindicação temporária (lease), conclusão partilhada e liberação explícita. ObjectiveSystem pode receber o mesmo quadro em vários episódios: só um membro mantém o claim ativo, e a conclusão de um episódio sincroniza o estado nos demais.
- `CooperativeTeam` / `TeamRole`: composição de equipe e capacidades declarativas por membro. PopulationFactory também aceita um vocabulário de papéis e uma atribuição fixa por membro; o codec adiciona o vetor one-hot do papel à observação.
- `CooperativeDecisionCodec`: converte observações locais + mensagens recebidas em vetor de dimensão fixa, acrescenta one-hot de papel e separa saídas neurais entre ação física e payload de mensagem.

## Integração ao treinamento evolutivo

A população pode ser criada com dimensões cooperativas:

```python
from neural_link_game.cooperation import TeamCommunicationBus
from neural_link_game.evolution.population import PopulationFactory
from neural_link_game.evolution.coordinator import EvolutionCoordinator

payload_size = 2
message_slots = 4
bus = TeamCommunicationBus(capacity=4096, default_ttl_ticks=1)
population = PopulationFactory().create(
    phase,
    population_size=10,
    seed=7,
    cooperative_message_payload_size=payload_size,
    cooperative_max_messages=message_slots,
)
coordinator = EvolutionCoordinator(
    cooperative_bus=bus,
    cooperative_message_payload_size=payload_size,
    cooperative_max_messages=message_slots,
)
cycle = coordinator.run_generation(population, seed=7)
```

PopulationFactory aumenta as entradas da MLP por `message_slots * (1 + payload_size) + role_count` e as saídas por `payload_size`. Para papéis sem mensagens, use payload_size=0 e role_vocabulary/role_ids. PopulationBreeder preserva essas dimensões nas gerações seguintes. EvolutionCoordinator cria codecs para cada membro e PopulationRunner executa o tick cooperativo em duas fases: captura/decisão de todas as observações, publicação das mensagens e avanço dos episódios. A observação codificada é usada também no ExperienceBuffer e nos estados de replay. Assim nenhum indivíduo recebe mensagem recém-publicada no mesmo tick; o resultado não depende da ordem de iteração nem da opção de paralelismo.

O bus é limpo no início de cada geração para impedir que TTLs de ticks anteriores atravessem o reset dos episódios. Um reinício recupera o checkpoint da fronteira e recomeça com mailbox vazia, preservando reprodutibilidade. Mensagens ainda não são persistidas dentro do checkpoint.

## Limites atuais

- SharedObjectiveBoard altera o ciclo de objetivos por claims e conclusão compartilhada. TeamRole é representado como one-hot para a MLP; a especialização ainda não foi demonstrada e precisa de métricas/experimentos.
- A MLP pode emitir mensagens numéricas, mas não há vocabulário simbólico, seleção aprendida de destinatário/canal ou protocolo semântico. Os papéis são entradas fixas atribuídas por slot da população, não papéis auto-organizados.
- A configuração cooperativa precisa ser fornecida ao PopulationFactory e ao EvolutionCoordinator de forma correspondente.
- A execução cooperativa é síncrona mesmo quando `parallel=True`, por desenho, para preservar causalidade determinística.
- Não foram executados testes nem produzidos resultados experimentais. Os testes escritos permanecem reservados à validação final.


## Adendo de validação — 2026-12-03

As frases anteriores que diziam que os testes automatizados estavam “reservados para a validação final” descrevem o estado da documentação na data original e estão superadas quanto à execução da suíte Python. O CI #270 executou o conjunto completo de testes do repositório: 491 aprovados, 2 ignorados, 1 aviso e 9 subtests aprovados ([execução](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47005266940)).

O log não apresenta uma contagem individual por subsistema, portanto este resultado não deve ser interpretado como prova de que cada requisito descrito neste documento está coberto por um teste específico. O workflow não executa JUnit/Kotlin, testes instrumentados ou validação em aparelho. Experimentos empíricos, benchmarks e cenários físicos mais amplos continuam pendentes quando não houver evidência específica registrada.

---

## Fonte consolidada: `RESEARCH_PROTOCOLS.md`

# Protocolos de pesquisa controlada (Fase 22)

`neural_link_game.lab.research` fornece uma matriz explícita de variantes para comparar experimentos sem alterar o modo padrão do laboratório.

## Controles mantidos equivalentes

- mesma fase e revisão;
- mesmos seeds em todas as variantes;
- mesmo tamanho de população;
- mesma quantidade de gerações;
- mesma configuração inicial de camadas ocultas;
- execução sequencial determinística (a matriz rejeita `parallel=True`).

Cada variante pode ativar mutação topológica, comunicação neural cooperativa, papéis fixos one-hot, ObservationMask e replay de memória episódica privada. A memória coletiva pode registrar e fornecer fatos/evidências contextualizados, mas não reproduz ações nem transmite vetores, coordenadas, posições ou rotas aos agentes. A política de retenção configurável limita idade em gerações, quantidade recuperada por contexto e confiança mínima. A filtragem ocorre apenas na consulta: registros persistidos não são apagados nem compactados. Factories de memória devem criar bancos isolados por variante/seed. A matriz inclui métricas descritivas por papel e máscara aplicada. O resultado contém métricas por geração, taxa de sucesso final, score médio/melhor, diversidade, assinaturas topológicas, diferenças contra baseline e indicação explícita de resultado negativo. Para cada variante, os seeds pareados com o baseline recebem intervalo bootstrap percentil de 95% e teste bilateral de permutação por inversão de sinais (exato até 16 pares; Monte Carlo acima disso). Amostras insuficientes são marcadas explicitamente. Limitações declaradas acompanham cada registro. A configuração de retenção usada por cada variante também é gravada por geração, incluindo a declaração de que não há exclusão de dados persistidos.

## Exemplo

```python
from neural_link_game.lab.research import (
    ResearchMatrixRunner, ResearchProtocol, ResearchVariant,
)
from neural_link_game.evolution.topology import TopologyMutationConfig

protocol = ResearchProtocol(
    protocol_id="topology-vs-baseline-v1",
    seeds=(11, 22, 33),
    population_size=20,
    generation_count=30,
    baseline_variant_id="baseline",
    variants=(
        ResearchVariant("baseline", "MLP fixa"),
        ResearchVariant(
            "topology", "Mutação topológica",
            topology_mutation=TopologyMutationConfig(),
            limitations=("distância genética entre topologias é heurística",),
        ),
    ),
)
result = ResearchMatrixRunner().run(phase, protocol)
result.write_json("HISTORY.mdresearch/topology-vs-baseline-v1.json")
```

A execução acima é apenas um exemplo de uso. Nenhum protocolo foi executado durante a implementação. O arquivo de saída não sobrescreve resultados existentes.

## Transferência entre famílias

`SkillTransferMatrixEvaluator` recebe um SkillLedger, o mapeamento fase→família e os perfis sensório-motores de destino. Registra compatibilidade e razões de bloqueio por par origem/destino. Isso avalia elegibilidade de transferência, não transferência efetiva de pesos, política ou desempenho.

## Limitações

- As variantes ainda não cobrem especialização, observação parcial ou aprendizado contínuo.
- A análise estatística é exploratória: não aplica correção para comparações múltiplas, não substitui análise de variância/modelos hierárquicos e não prova causalidade. Significância só pode ser interpretada após executar protocolos com quantidade adequada de seeds.
- A matriz não afirma causalidade apenas por usar seeds iguais; diferenças estruturais e estocásticas devem ser registradas.
- Benchmarks e testes permanecem reservados à validação final.


## Adendo de validação — 2026-12-03

As frases anteriores que diziam que os testes automatizados estavam “reservados para a validação final” descrevem o estado da documentação na data original e estão superadas quanto à execução da suíte Python. O CI #270 executou o conjunto completo de testes do repositório: 491 aprovados, 2 ignorados, 1 aviso e 9 subtests aprovados ([execução](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47005266940)).

O log não apresenta uma contagem individual por subsistema, portanto este resultado não deve ser interpretado como prova de que cada requisito descrito neste documento está coberto por um teste específico. O workflow não executa JUnit/Kotlin, testes instrumentados ou validação em aparelho. Experimentos empíricos, benchmarks e cenários físicos mais amplos continuam pendentes quando não houver evidência específica registrada.

---

## Fonte consolidada: `INDIVIDUAL_MAP_SENSOR.md`

# Sensor de mapa individual e decisão enriquecida sobre ofertas espaciais

Módulo: `neural_link_game/engine/individual_map.py`. Integração: `EpisodeRunner` (`individual_map_sensor_enabled`) e `examples/run_a_to_b_population.py`, que configura o sensor internamente para o executor A→B. A opção CLI histórica `--individual-map-sensor` não existe mais; o executor atual mantém esse recurso ativo.

## Fonte dos dados
O mapa contém só o que esta vida conhece: células herdadas da linhagem, células que o próprio indivíduo alcançou e descobertas do chat que ele aceitou. O mapa global da população nunca é consultado. O cache é incremental (sem SQL por passo): é semeado uma vez, na primeira observação, a partir de `spatial_map_knowledge`, e depois atualizado em `_record_spatial_visit` (visita própria) e `accept_collective_map_message` (chat aceito). Células herdadas ou aceitas não contam como visita.

## Entradas (20, todas em [0, 1])
1. Posição própria normalizada (x, y): 2 valores.
2. Extensão conhecida e contígua em 8 direções (E, NE, N, NO, O, SO, S, SE), limitada a 16 células: 8 valores.
3. Densidade de células conhecidas em 8 setores angulares num raio de 5 células: 8 valores.
4. Visitas próprias à célula atual (saturam em 10): 1 valor.
5. Tamanho do mapa conhecido sobre o total de células do mundo: 1 valor.

## Compatibilidade
Ordem da observação: sensores, decisão do chat (3), mapa individual (20). Novas entradas ficam ao final, de modo que `_expand_brain_inputs` (pesos novos zerados) preserva o significado das entradas antigas. Com o sensor ligado a rede ganha 20 entradas; sem ele nada muda. `EpisodeRunner.extra_input_size` e `extra_output_size` parametrizam o contrato do cérebro. O mapa e a flag são preservados por `reset()`.

## Limites
Não executado; testes em `tests/test_individual_map.py` reservados à validação final. O custo por passo (até ~128 consultas de extensão e ~100 de densidade em conjunto) deve ser medido em smoke curto antes de qualquer experimento.

## Decisão enriquecida sobre ofertas espaciais (D7)
Ativada por `EpisodeRunner.spatial_chat_enriched_enabled` (exige `spatial_chat_decision_enabled`) ou `--enriched-chat-decision` no executor (somente memória 2+X; padrão desligado). Acrescenta 5 entradas no fim da observação, na ordem: sensores, decisão do chat (3: presença, dx, dy), mapa individual (20), contexto da oferta (5).

Contexto da oferta (todas em [0, 1]): distância até a célula oferecida (normalizada pela diagonal do mundo); se a célula já é conhecida; fração dos 8 vizinhos desconhecidos; idade da oferta (ticks desde o envio, saturando em 400); quantidade de ofertas pendentes (satura em 5). Tudo vem do mapa individual; o mapa global não é consultado.

A saída de aceitar/ignorar passa a valer para a oferta que estava em vista quando a rede decidiu (`_viewed_offer_id`). Se ela já não estiver pendente, nada é resolvido. Sem o modo enriquecido o comportamento anterior (primeira oferta pendente na hora da decisão) é preservado. Testes em `tests/test_individual_map.py`, não executados.


## Adendo de validação — 2026-12-03

As frases anteriores que diziam que os testes automatizados estavam “reservados para a validação final” descrevem o estado da documentação na data original e estão superadas quanto à execução da suíte Python. O CI #270 executou o conjunto completo de testes do repositório: 491 aprovados, 2 ignorados, 1 aviso e 9 subtests aprovados ([execução](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47005266940)).

O log não apresenta uma contagem individual por subsistema, portanto este resultado não deve ser interpretado como prova de que cada requisito descrito neste documento está coberto por um teste específico. O workflow não executa JUnit/Kotlin, testes instrumentados ou validação em aparelho. Experimentos empíricos, benchmarks e cenários físicos mais amplos continuam pendentes quando não houver evidência específica registrada.

---

## Fonte consolidada: `LINEAGE_SPATIAL_MAP.md`

# Mapa espacial por linhagem e adoção voluntária pelo chat

## Estado

Implementação inicial, opt-in.

## Mapa emergente

- Não existe mapa pré-carregado nem grade desenhada para os indivíduos.
- O mapa do observatório é reconstruído a partir de células realmente alcançadas.
- Cada entrada registra coordenadas/bloco, origem, indivíduo, geração, episódio, turno e célula anterior.
- O ponto de nascimento A é registrado como conhecimento inicial do próprio indivíduo, sem recompensa de descoberta.
- A regra de pontuação permanece independente: +2 somente na primeira descoberta global de cada bloco.

## Herança espacial

No nascimento, `PopulationMemoryManager.load_inheritance()` já carrega os registros consolidados referenciados pelo pai e o snapshot do pai vivo. Registros do tipo `spatial-cell` passam a compor `EpisodeRunner.spatial_map_knowledge`.

Assim, o herdeiro recebe o mapa espacial acumulado pela linhagem, incluindo:
- células alcançadas pelos ancestrais;
- coordenadas e IDs dos blocos;
- proveniência dos registros;
- evidências append-only de cada travessia, incluindo célula anterior, geração, episódio e turno, para reconstrução dos caminhos;
- informações de outras linhagens que algum ancestral decidiu aceitar pelo chat.

As evidências espaciais consolidadas são carregadas junto às referências de herança para que os descendentes não recebam apenas o último predecessor conhecido de cada célula.

A herança é automática. O descendente pode usar o mapa, explorá-lo de outra forma ou ignorar qualquer parte dele. Não herda obrigação de repetir rotas.

## Chat espacial: decisão individual

Mensagens `area-discovery` recebidas não são incorporadas automaticamente ao mapa pessoal. Elas entram em uma fila de mensagens pendentes.

No modo 2+X, a rede neural recebe três sinais adicionais referentes à primeira mensagem pendente:
- existência de mensagem;
- deslocamento relativo em X;
- deslocamento relativo em Y.

Uma saída neural adicional decide a ação:
- valor maior que zero: aceitar;
- valor menor ou igual a zero: ignorar.

As duas primeiras saídas continuam controlando exclusivamente o movimento. A decisão é registrada como evento e evidência individual. Mensagens ignoradas não entram no mapa; mensagens aceitas passam a fazer parte da memória individual e podem ser herdadas.

A escolha é autônoma, não obrigatória. A rede não recebe o mapa global do observatório nem informação sobre B.

## Limite de informação

- O indivíduo consulta apenas seu mapa herdado, suas próprias células e as mensagens que aceitou.
- `query_world_cell_knowledge()` foi restringido ao mapa conhecido pelo próprio indivíduo.
- A memória espacial global continua disponível ao observatório/pesquisador, não como mapa completo para os cérebros.
- Mensagens não recebidas não viram conhecimento.
- O objetivo B, sua posição, distância, direção e o tamanho total do mapa não são adicionados ao mapa individual.

## Próximas integrações

1. Conectar o mapa parcial ao planejador de 10 turnos, permitindo que intenções usem apenas destinos e caminhos conhecidos pelo indivíduo.
2. Criar visualização do mapa global do pesquisador separada da visão parcial de cada indivíduo.
3. Validar o fluxo em um experimento novo, com memória vazia e isolamento total. Não reutilizar dados de execuções anteriores.

---

## Fonte consolidada: `SPATIAL_MAP_OBSERVATORY.md`

# Observatório do mapa espacial

O observatório gera um HTML local, independente de bibliotecas externas, usando o banco global `heritage.sqlite3` da arquitetura 2+X. Opcionalmente, também lê o SQLite da memória episódica (`individual_episodes`) para exibir o histórico integral das vidas. Ambos os bancos são abertos em modo somente leitura.

## O que é exibido

- Cada célula com observação espacial registrada no banco global.
- Quantidade de passagens registradas por célula.
- Indivíduos e gerações associados a cada célula.
- Trajetória registrada por indivíduo e episódio.
- Última posição registrada de cada vida.
- Filtro por indivíduo e opções para ligar/desligar trajetórias, posições e grade.
- Histórico integral de cada vida, quando informado o banco episódico: geração, indivíduo, episódio, fase, resultado, pontuação, métricas, observações, ações, eventos, traces neurais e estados inicial/final.
- Filtros independentes do histórico por indivíduo, geração e episódio, com linha do tempo ordenada por tick.

O mapa é uma ferramenta do pesquisador. O arquivo HTML é produzido a partir da memória global e **não é conectado aos sensores nem às decisões dos indivíduos**. O gerador abre o SQLite em modo somente leitura e não altera bancos, heranças, mensagens ou resultados.

A célula de nascimento também pode aparecer como observada: o registro do ponto inicial não concede os +2 pontos de descoberta. A pontuação continua sendo controlada pelo classificador global do experimento, não pelo observatório.

## Gerar o mapa

Na raiz do repositório:

```bash
PYTHONPATH=src python -m neural_link_game.examples.render_spatial_map \
  --database artifacts/<experiment-id>/memory/heritage.sqlite3 \
  --output artifacts/<experiment-id>/spatial-map.html \
  --width 400 \
  --height 400 \
  --episodes-database artifacts/<experiment-id>/memory/episodes.sqlite3
```

O argumento `--episodes-database` é opcional. Aponte para o banco que contém a tabela `individual_episodes` criado pelo `EpisodeMemoryRepository`. O registro serializado já preserva observações, ações, eventos, traces neurais e estado individual completo quando a vida termina; o Observatório lê esse registro sem alterar ou fornecer esses dados aos agentes. Se o banco episódico não for informado, o mapa espacial continua funcionando como antes e a seção de histórico ficará vazia.

Se o banco tiver mais de um `map_id`, o programa informa os IDs e exige que seja escolhido explicitamente com `--map-id`.

Para abrir o arquivo no Android/Termux, use o navegador do aparelho com o caminho absoluto mostrado no terminal. O HTML é autocontido e pode ser copiado para uma pasta acessível ao navegador.

## Atualizar a visualização

O HTML é uma fotografia do banco no momento em que foi gerado. Para atualizar durante ou depois da simulação, execute novamente o mesmo comando. A leitura é somente leitura e não encerra nem reinicia o experimento.

## Limites atuais

- A visualização global mostra células observadas pela população, não revela o mapa global aos indivíduos.
- Trajetórias espaciais são reconstruídas a partir das observações persistidas por indivíduo e episódio.
- O histórico completo depende de fornecer o SQLite episódico correto; o mapa global e o banco episódico são fontes separadas.
- O HTML inclui os registros de pesquisa para inspeção, mas não os injeta no cérebro, no mapa individual nem na memória coletiva dos agentes.
- A visualização não desenha A nem B e não fornece posição, distância ou direção do objetivo aos agentes.
- O mapa hereditário individual e o mapa incorporado voluntariamente via chat continuam sendo estruturas de conhecimento separadas; esta página não os injeta nem os altera.
