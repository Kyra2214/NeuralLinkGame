# NeuralLinkGame: notas de arquitetura e decisões

Este documento registra decisões confirmadas, propostas e perguntas em aberto. O objetivo é evitar que uma hipótese seja confundida com requisito aprovado.

## Decisões confirmadas

### D-001: implementação autoral

O código central será escrito para o NeuralLinkGame. Projetos externos podem ser estudados como referências conceituais, mas não serão copiados, adaptados ou incorporados como implementação-base.

### D-002: linguagem inicial

Python será a linguagem principal do primeiro ciclo de desenvolvimento.

### D-003: primeiro ambiente

O primeiro desafio será uma bola que precisa encontrar uma linha de chegada em um percurso desconhecido.

### D-004: população inicial de referência

O experimento populacional começará considerando 10 indivíduos. Esse número é um parâmetro inicial, não um limite fixo.

### D-005: pontuação inicial

- Descoberta nova e válida: +2.
- Uso de descoberta conhecida: 0.
- Erro de caminho: -1.
- Morte: -1.

A regra deverá preservar a distinção entre pontuação, conclusão do objetivo e eficiência.

### D-006: memória coletiva independente

Toda descoberta válida deve ser preservada independentemente do desempenho, pontuação, sobrevivência ou eliminação do indivíduo que a encontrou.

Exemplo: um agente pode cometer 500 erros e encontrar uma passagem correta. Mesmo que seu saldo seja negativo e ele seja eliminado, a descoberta permanece no acervo coletivo.

### D-007: indivíduo modular e independente do cérebro

O indivíduo será construído por componentes independentes, seguindo a ideia de composição de objetos encontrada em motores de jogos como Godot, mas com implementação própria.

A estrutura conceitual inclui:

- **Transform:** posição e orientação no mundo, usando uma origem local.
- **Body/Visual:** representação visual e formato do corpo.
- **Collider:** forma física usada para colisões, separada da aparência.
- **Sensors:** informações que o indivíduo consegue perceber.
- **Movement/Actions:** capacidades e execução de ações.
- **NeuralNetwork:** cérebro exclusivo daquele indivíduo.
- **Memory:** memória individual, quando aplicável.

O centro do indivíduo será sua origem local (0, 0). No primeiro protótipo, o corpo será um círculo e o colisor circular ficará ao redor dessa origem, com raio configurável.

**Regra arquitetural:** o cérebro não depende diretamente do formato do corpo, e o corpo não contém a implementação do cérebro. A comunicação acontece por interfaces definidas. Assim, será possível trocar o círculo por outros formatos ou tipos de corpo no futuro sem reconstruir o sistema neural, a população, as gerações ou a memória coletiva.

A primeira versão terá somente o círculo. Outros corpos são expansão futura, não requisito do protótipo inicial.

### D-008: editor visual de fases

O projeto terá um editor visual próprio, baseado em uma área de construção em grade, no qual o usuário poderá posicionar, configurar, girar e organizar elementos para criar fases.

Elementos previstos incluem caminhos, obstáculos, armadilhas, paredes, portas, teletransportadores, itens, pontos de início e chegada e inimigos.

As entidades do cenário terão propriedades, regras e objetivos próprios configuráveis. Elas pertencem ao ambiente do jogo e não são, por padrão, indivíduos da população neural. Por exemplo, inimigos podem seguir comportamentos definidos no editor, enquanto a bola é o indivíduo controlado por sua própria rede neural.

O editor deverá permitir configurar condições e objetivos de fase, sem acoplar essas regras ao cérebro do indivíduo.

## Propostas técnicas ainda não aprovadas

### P-001: separar aprendizado individual e evolução populacional

O aprendizado individual ajusta o comportamento de um agente durante sua experiência. A evolução populacional seleciona indivíduos e produz novas gerações. A memória coletiva armazena fatos e experiências validadas.

Esses mecanismos devem ser modelados separadamente.

### P-002: descoberta contextual

Uma descoberta candidata pode ser representada por:

- contexto do ambiente;
- estado ou observação relevante;
- ação executada;
- consequência observada;
- condições em que o resultado se mostrou válido;
- origem e episódio;
- nível de confiança e histórico de validação.

A representação final depende do modelo de observação e ação.

### P-003: preservar histórico de conhecimento

Em vez de apagar uma descoberta que depois se mostre inválida, considerar manter seu histórico e atualizar seu status, registrando o contexto da refutação.

### P-004: avaliar mais de uma dimensão

Além da pontuação definida, acompanhar separadamente conclusão do objetivo, tempo, ações, mortes e generalização. Isso permitirá observar se a população está aprendendo a resolver o desafio, e não apenas acumulando pontos de exploração.

### P-005: simulação acelerada e visualização

Separar a lógica do ambiente da renderização pode permitir executar muitos episódios rapidamente e visualizar execuções selecionadas.

## Perguntas em aberto

1. A memória coletiva será compartilhada imediatamente durante uma geração ou somente entre gerações?
2. O conhecimento será compartilhado como fatos, rotas e experiências, ou também haverá compartilhamento de parâmetros neurais?
3. Como validar que uma descoberta é realmente nova, útil e reproduzível?
4. Como reconhecer que duas descobertas são equivalentes em contextos diferentes?
5. Qual mecanismo de aprendizado individual será implementado primeiro?
6. A evolução começará com topologia fixa ou poderá adicionar neurônios e conexões?
7. Como selecionar indivíduos sem eliminar diversidade cedo demais?
8. Qual será a representação geral de observações e ações para permitir desafios futuros?
9. Qual será o formato de arquivo das fases e como versionar elementos e regras do editor?
10. Como o editor representará objetivos compostos e dependências entre entidades?

## Registro de alterações

- 2026-11-28: documento inicial criado com princípios confirmados, propostas e perguntas em aberto.
- 2026-11-28: definida a composição modular do indivíduo, a origem local (0, 0), o círculo e seu colisor como configuração inicial, e o editor visual de fases com entidades configuráveis.


## Processo de decisões arquiteturais

Decisões técnicas relevantes serão registradas como ADRs em `docs/decisions/ADR-NNN-titulo.md`, com contexto, estado, alternativas, decisão, consequências, riscos e impactos em dados persistidos. Estados possíveis: proposta, aceita, substituída ou rejeitada. Uma proposta não é tratada como decisão aprovada. A especificação de perfis, vocabulário, critérios de aceite e persistência está em `docs/FOUNDATION_SPEC.md`.


## Implementação modular do indivíduo

A composição inicial foi registrada em ADR-002. `WorldEntity` possui `ComponentHost`; `ModularIndividual` combina corpo visual, colisor, sensores, movimento e cérebro por interfaces independentes. O cérebro recebe somente observações e não acessa a geometria do corpo.


## Física inicial

A primeira física usa passo fixo e integração semi-implícita, corpos físicos separados dos colisores e colisões círculo-círculo, círculo-retângulo orientado e limites do mundo. Zonas circulares emitem eventos de perigo e chegada. ADR-003 registra o modelo e suas limitações.


## Formato de fase

O schema JSON inicial e o repositório atômico foram definidos em ADR-004 e documentados em `docs/PHASE_FORMAT.md`. O modelo de edição é independente da UI e mantém histórico de undo/redo por snapshots.


## Catálogo de elementos e carregamento

O catálogo declarativo e a validação foram movidos para o domínio para impedir dependência da engine em relação ao editor. ADR-005 define que a UI consulta o catálogo e `PhaseLoader` converte fases validadas em entidades/componentes do mundo. Comportamentos ativos de entidades continuam nas fases seguintes.


## Entidades e comportamentos do cenário

Entidades de cenário usam `ScenarioEntity`, estado/objetivos próprios e `ScenarioSystem`; indivíduos neurais continuam em `ModularIndividual`. Comportamentos iniciais incluem patrulha, perseguição e guarda. Regras declarativas usam condições de proximidade/evento e ações de estado, evento, porta e ativação. Limites estão em docs/SCENARIO_ENTITIES.md.


## Grafo de objetivos

Objetivos são definidos em `ObjectiveGraph`, persistidos na fase e avaliados por `ObjectiveSystem`. Grupos all/any, dependências, condições e eventos de fase são documentados em ADR-006 e `docs/OBJECTIVES.md`. A sessão manual permite avaliar a lógica sem população neural.


## Primeiro ambiente de treinamento

Os mapas de referência e o `EpisodeRunner` permitem executar episódios headless antes de conectar o cérebro. A observação inicial contém apenas estado próprio, sem revelar a posição da chegada. Controlador aleatório e controle manual são referências; o registro captura trajetória, observações, ações e eventos.


## Sensores e observação

O indivíduo recebe uma suite de sensores com dimensões fixas e descriptors. A suite padrão do círculo produz 26 valores e não entrega rota; fornece apenas estado próprio, raios, contato, proximidade e vetor relativo da chegada dentro do alcance. Detalhes em `docs/SENSORS.md`.


## Cérebro neural inicial

A primeira rede é MLP feedforward autoral em Python padrão, com entradas dimensionadas pela SensorSuite, camadas 16/12, duas saídas tanh e inicialização Xavier. O aprendizado escolhido é evolução populacional dos pesos; mutação/cruzamento serão implementados na Fase 14. ADR-007 documenta a decisão.


## Aprendizado individual

O `EpisodeRunner` conecta SensorSuite, BrainPort, ações, eventos, pontuação e experiência. A pontuação de erro de caminho depende de evento explícito; colisões permanecem métricas separadas. Estados inicial/final são registrados e o estado do indivíduo pode ser persistido em JSON versionado. Detalhes em `docs/INDIVIDUAL_LEARNING.md`.


## Evolução inicial

A política inicial de seleção, elitismo, mutação, cruzamento desativado, diversidade e retomada está registrada em [ADR-008](decisions/ADR-008-evolution-v1.md). O score é primário; métricas complementares e novidade genética são desempates. A diversidade é medida, mas sua preservação ativa ainda está em aberto.

## Memória individual e coletiva

A memória episódica preserva transições e registros completos por indivíduo/episódio. A memória coletiva compartilha descobertas factuais validadas por fase, revisão e contexto, com proveniência e histórico de refutação. A consulta é disponível dentro da geração para consumidores do episódio. Parâmetros neurais não são compartilhados pela memória coletiva. A validação semântica permanece responsabilidade explícita do produtor/revisor; o sistema não infere que uma passagem é segura apenas por uma colisão ou movimento.


## Memória contextual

A separação entre memória episódica individual e memória coletiva contextual, os critérios mínimos de evidência, a deduplicação por fase/revisão/contexto e o compartilhamento imediato de fatos validados estão registrados em [ADR-009](decisions/ADR-009-contextual-memory.md). O replay coletivo exato e o replay de transições bem-sucedidas da memória episódica estão integrados; generalização para estados próximos e recompensa retroativa para validações tardias continuam pendentes.
