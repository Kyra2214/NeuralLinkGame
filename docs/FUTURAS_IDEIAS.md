# Futuras ideias

> **Status: ideia registrada, não aprovada para implementação.**
>
> A prioridade atual continua sendo validar o comportamento do cérebro e dos agentes existentes. Estas propostas não devem desviar o foco dos testes, da auditoria e das correções do sistema atual.

Este documento reúne possibilidades para versões futuras do NeuralLinkGame. São hipóteses de arquitetura para estudar depois que o estado atual estiver suficientemente testado e compreendido. Não representam funcionalidades existentes nem decisões técnicas definitivas.

## 1. Perfis de agentes especializados

Estudar a possibilidade de oferecer diferentes perfis de agentes, mantendo uma base cognitiva comum. Os perfis seriam tendências ou especializações de agentes autônomos, e não classes rígidas com comportamentos inteiramente programados.

Exemplos de perfis que podem ser investigados:

- **Curioso:** tende a investigar incertezas e buscar informações úteis.
- **Explorador:** tende a procurar regiões, estados e situações ainda desconhecidos.
- **Analista:** tende a comparar experiências e identificar padrões ou relações.
- **Especialista:** tende a aprofundar e aplicar conhecimento em determinados tipos de situação.
- **Estrategista:** tende a considerar consequências futuras e sequências de decisões.
- **Adaptável:** tende a rever sua abordagem quando as condições mudam.
- **Colaborativo:** tende a procurar, compartilhar e aproveitar conhecimento de outros agentes.

Os exemplos são ilustrativos e não formam uma lista fechada. Também não se deve presumir que todo agente precise pertencer a um único perfil. Combinações e perfis emergentes podem ser mais adequados.

### Princípios para os perfis

1. O perfil pertence ao agente autônomo, não deve ser confundido com uma geração, população ou indivíduo usado como unidade de seleção.
2. O perfil deve representar tendências observáveis, não uma sequência fixa de ações.
3. Evitar programar diretamente que um agente explore, analise ou siga uma estratégia. O sistema deve permitir que tendências se desenvolvam e sejam revistas a partir da experiência.
4. Perfis podem mudar ao longo do tempo, combinar tendências ou surgir de comportamentos não previstos.
5. Um perfil não deve limitar o agente a uma única especialidade nem impedir que aprenda outras capacidades.
6. A avaliação deve considerar evidências de comportamento e resultados em contextos variados, não apenas um rótulo ou uma pontuação autodeclarada.

## 2. Competências cognitivas e possível camada integradora

Estudar uma camada cognitiva leve que organize e disponibilize capacidades já existentes ou futuras, sem duplicar os sistemas atuais.

Competências candidatas:

- curiosidade e identificação de incertezas relevantes;
- exploração e descoberta de fatos, padrões e relações;
- formação, atualização e validação de conhecimento;
- memória e retenção de experiências úteis;
- recuperação e reutilização de conhecimento em novos contextos;
- adaptação a mudanças de ambiente ou missão;
- formulação e teste de hipóteses.

A camada, se vier a existir, não deve ser outro cérebro independente nem um conjunto de especialistas disputando o controle. O agente continua responsável por perceber, decidir e agir. A camada pode oferecer informações, capacidades e sinais que participem desse processo.

### Reaproveitamento antes de criar

Antes de qualquer implementação, auditar como os mecanismos existentes realmente funcionam e se influenciam o ciclo percepção → decisão → ação → consequência → atualização. Entre os componentes a investigar estão:

- `CuriosityArchive`;
- `ExplorationPressure`;
- `WorldKnowledgeMemory`;
- memória episódica;
- `EpisodeRunner`;
- avaliação, fitness e evolução.

Não criar um novo componente apenas para renomear ou duplicar uma responsabilidade que já esteja atendida.

## 3. Desempenho e custo computacional

A preocupação com velocidade é um requisito central desta ideia. Perfis e competências não devem multiplicar o custo de decisão de cada agente sem benefício comprovado.

Diretrizes para uma eventual implementação:

- preferir um cérebro compartilhado com parâmetros leves de perfil;
- evitar manter um cérebro completo separado para cada especialidade;
- executar análises mais caras somente quando forem relevantes;
- evitar reprocessar todo o histórico a cada passo;
- atualizar avaliações e perfis em intervalos adequados, quando isso não prejudicar a resposta do agente;
- medir custo de CPU, memória, latência por decisão e capacidade de simular populações maiores;
- comparar o sistema com a implementação de referência, usando as mesmas condições e sementes.

A arquitetura compartilhada com capacidades sob demanda é apenas uma hipótese inicial, não uma decisão fechada.

## 4. Critérios para reconsiderar estas ideias

Estas propostas só devem avançar depois que os testes do sistema atual permitirem estabelecer uma linha de base confiável.

Antes de implementar, será necessário:

1. concluir a auditoria do comportamento atual dos agentes, incluindo gerações posteriores;
2. confirmar quais mecanismos de curiosidade, memória e conhecimento realmente participam das decisões;
3. identificar uma lacuna observável que os perfis ou a camada cognitiva resolveriam;
4. definir experimentos comparativos e métricas comportamentais;
5. medir o custo computacional antes e depois;
6. adicionar testes de regressão que garantam que a nova capacidade não prejudique o comportamento existente.

A avaliação de aprendizagem deve separar exploração, descoberta, retenção, reutilização, adaptação e resultado da missão. Não premiar apenas quantidade de movimento, novidade bruta ou pontuações internas.

## 5. Regra de prioridade

**Primeiro validar o cérebro atual. Depois decidir se estas ideias resolvem um problema real.**

Este documento é um estacionamento de ideias para consulta futura por colaboradores humanos ou agentes de IA. Sua presença no repositório não autoriza iniciar a implementação nem alterar o roadmap atual.
