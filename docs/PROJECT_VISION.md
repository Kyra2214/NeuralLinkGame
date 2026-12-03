# NeuralLinkGame: visão do projeto

## 1. Objetivo

> **Regra central do projeto:** o usuário fornece o objetivo; o agente deve descobrir por conta própria como alcançá-lo. O ambiente pode expor regras, observações e consequências, mas não deve entregar ao cérebro uma sequência de movimentos, uma rota pronta ou uma estratégia específica para fazê-lo passar.

## Direção atual — motor agnóstico de jogos

O NeuralLinkGame está sendo construído como o cérebro e o motor de execução de agentes para jogos, não como um bot específico de um único título. A arquitetura deve separar a inteligência da interface e do jogo hospedeiro, permitindo que o agente perceba o estado, escolha ações, receba feedback, aprenda e persista conhecimento.

O ambiente simples de grade e objetivo A→B é um laboratório de desenvolvimento e observabilidade. Ele não define os limites da inteligência nem a interface final do produto. O primeiro jogo externo considerado para um benchmark futuro é Pokémon FireRed; isso é uma meta de validação futura, não uma capacidade atualmente concluída.

A prioridade de implementação é o motor, os contratos de percepção/ação e o comportamento emergente. Editor, animações e aparência são ferramentas auxiliares para construir e observar experiências, não substitutos da validação do cérebro.


Construir um laboratório de agentes artificiais que aprendem a resolver jogos e desafios por experiência, evolução e compartilhamento de descobertas.

O projeto não começa com uma IA generativa nem com um modelo pré-treinado. O foco inicial é compreender e implementar mecanismos fundamentais de redes neurais, aprendizado e evolução.

Pergunta orientadora:

> Uma população de agentes inicialmente sem conhecimento consegue desenvolver, acumular e reutilizar habilidades para resolver desafios cada vez mais difíceis?

## 2. Os três pilares

### 2.1 Agente individual

Cada indivíduo terá seu próprio estado interno e mecanismo de decisão. Ele observa o ambiente, escolhe ações, recebe consequências e ajusta seu comportamento.

A implementação de neurônios, conexões, pesos e mecanismo de aprendizado será autoral. A arquitetura exata ainda será definida.

O cérebro será independente da representação física do indivíduo. Ele receberá observações por uma interface e enviará decisões por uma interface de ações, sem precisar conhecer os detalhes internos do corpo ou do colisor.

### 2.2 População e gerações

Vários indivíduos enfrentam o mesmo desafio. A população é avaliada e, ao final de um ciclo, indivíduos podem ser selecionados para reprodução, mutação e formação da próxima geração.

O tamanho inicial sugerido é de 10 indivíduos, apenas como parâmetro do primeiro experimento. O tamanho deverá ser configurável.

A evolução não deve ser confundida com o aprendizado individual: são mecanismos complementares, mas distintos.

### 2.3 Memória coletiva permanente

O conhecimento descoberto pertence ao projeto, não ao indivíduo que o descobriu.

Exemplo: um agente comete centenas de erros, encontra uma passagem segura e termina com pontuação negativa. Mesmo que seja eliminado, a descoberta válida deve continuar armazenada e poderá ser consultada por outros indivíduos.

A memória coletiva será independente da sobrevivência, da pontuação e da linhagem genética dos agentes.

## 3. Indivíduo modular: corpo, colisor e cérebro

O indivíduo será composto por partes independentes, inspirado conceitualmente na composição de nós e componentes de motores de jogos. O NeuralLinkGame implementará seu próprio sistema, sem depender do Godot.

Estrutura conceitual:

- **Transform:** posição e orientação no mundo. A origem local do indivíduo será o ponto (0, 0).
- **Body/Visual:** aparência e geometria visual.
- **Collider:** forma física usada para detectar colisões, independente da aparência.
- **Sensors:** percepção do ambiente.
- **Movement/Actions:** capacidades de movimento e execução de ações.
- **NeuralNetwork:** rede neural exclusiva do indivíduo.
- **Memory:** memória individual, separada da memória coletiva.

### Primeiro corpo

A primeira versão utilizará somente um círculo. O centro do círculo será a origem local (0, 0), e o colisor circular ficará ao redor desse centro, com raio configurável.

A posição do indivíduo no mundo será controlada pelo Transform. O colisor acompanha a transformação, mas sua geometria permanece definida em coordenadas locais.

### Expansão futura

No futuro, o corpo poderá ser substituído ou ampliado para representar robôs, personagens humanoides, animais ou outras formas. Essa troca não deverá exigir reconstruir a rede neural, a população, o sistema de gerações ou a memória coletiva.

O primeiro protótipo não precisa implementar esses corpos adicionais. A arquitetura apenas deve evitar acoplamentos que impeçam essa evolução.

**Princípio:** o cérebro não depende do corpo; o corpo não contém o cérebro. Ambos se comunicam por interfaces estáveis.

## 4. Editor visual de fases

O NeuralLinkGame terá um editor visual próprio para construir fases em uma área de edição baseada em grade, operada por toque no Android.

O usuário poderá posicionar, configurar, girar e organizar elementos, como em um editor de mapas de jogos 2D.

### Elementos planejados

- caminhos, pisos e plataformas;
- paredes e obstáculos;
- armadilhas;
- portas e passagens;
- teletransportadores;
- itens e objetos manipuláveis;
- inimigos e outras entidades;
- pontos de início e chegada.

Cada elemento poderá possuir propriedades e regras próprias. As entidades poderão receber objetivos e comportamentos configuráveis, conforme o tipo.

### Entidades do ambiente e indivíduos neurais

É importante separar as entidades que compõem o cenário dos indivíduos controlados pela população neural.

Por exemplo, em uma fase:

- a bola é o indivíduo e possui sua própria rede neural;
- um inimigo pode patrulhar uma região ou perseguir a bola seguindo regras configuradas;
- uma chave pode ser um objeto que precisa ser encontrado e transportado;
- uma porta pode abrir somente quando determinada condição for satisfeita.

Assim, a rede neural do indivíduo não será confundida com a lógica de todas as entidades do jogo.

### Objetivos e condições

O editor deverá evoluir para permitir configurar objetivos simples e compostos. Uma fase poderá exigir uma sequência de condições, como encontrar uma chave, evitar um inimigo, transportar um objeto e alcançar a saída.

O formato de dados das fases, o sistema de eventos e a linguagem de regras ainda serão detalhados antes da implementação.

## 5. Primeiro experimento: encontrar a chegada

Criar um percurso simples, visto de cima, no qual uma bola controlada por um agente precisa alcançar uma linha de chegada.

- O agente não recebe a rota correta.
- Precisa explorar e aprender por tentativa e consequência.
- O ambiente registra movimentos, colisões, erros, mortes e chegada.
- O experimento deve permitir repetir o mesmo mapa e também gerar variações.
- O desempenho deve considerar conclusão, tempo e ações utilizadas.

O primeiro ambiente deve ser pequeno o bastante para facilitar a depuração, mas completo o suficiente para demonstrar observação, decisão, ação, consequência e aprendizado.

## 6. Progressão de desafios

A progressão abaixo é uma proposta inicial. A ordem e a granularidade poderão mudar.

1. Encontrar uma linha de chegada em percurso simples.
2. Encontrar a chegada em posições diferentes.
3. Reconhecer e evitar armadilhas.
4. Contornar obstáculos.
5. Identificar e lidar com inimigos.
6. Reconhecer caminhos que retornam ao início.
7. Investigar teletransportes, incluindo destinos perigosos.
8. Resolver enigmas simples.
9. Resolver enigmas mais complexos.
10. Eliminar inimigos quando essa for a condição do desafio.
11. Encontrar e arrastar um objeto para liberar uma passagem.
12. Derrotar um inimigo, transportar o corpo até um local específico e então liberar uma porta.
13. Explorar uma área extensa para encontrar um objeto necessário muito distante.
14. Combinar habilidades anteriores em tarefas com múltiplas etapas e objetivos de longo prazo.

A progressão deve testar transferência de conhecimento, e não apenas memorização de um mapa específico.

## 7. Pontuação inicial proposta pelo usuário

| Evento | Pontos |
|---|---:|
| Descoberta nova e válida | +2 |
| Utilizar uma descoberta já conhecida | 0 |
| Errar o caminho | -1 |
| Morrer | -1 |

A descoberta precisa representar conhecimento útil e contextual, não simplesmente um movimento diferente.

Uma descoberta deve ser preservada mesmo quando o indivíduo que a encontrou termina com saldo negativo ou é eliminado.

A definição operacional de descoberta, sua validação e a identificação de duplicatas ainda serão detalhadas. A pontuação de exploração também deverá ser analisada separadamente das métricas de conclusão e eficiência, sem alterar as regras acima sem decisão explícita.

## 8. O que significa aprender

O sistema deverá distinguir:

- experiência individual de um agente;
- parâmetros internos do agente, como pesos e conexões;
- conhecimento factual compartilhado, registrado na memória coletiva;
- desempenho em uma tarefa específica;
- capacidade de reutilizar conhecimento em mapas e tarefas diferentes.

Compartilhar uma descoberta não significa automaticamente copiar os pesos de um indivíduo para todos os demais. A política de compartilhamento e herança será definida na arquitetura.

## 9. Visualização e observabilidade

O laboratório deverá permitir acompanhar:

- indivíduos ativos e eliminados;
- geração atual;
- tentativas e tempo de execução;
- descobertas novas e reutilizadas;
- erros, colisões e mortes;
- agentes que concluíram o objetivo;
- evolução das métricas ao longo das gerações;
- conteúdo e contexto das descobertas coletivas.

A visualização é uma ferramenta de observação científica, não apenas um enfeite.

## 10. Critérios de sucesso

1. Um agente aprende a resolver o ambiente inicial.
2. A população melhora ao longo das gerações.
3. Descobertas permanecem disponíveis após a eliminação de seus autores.
4. Outros indivíduos conseguem aproveitar conhecimento compartilhado.
5. Habilidades anteriores não desaparecem quando novos desafios são introduzidos.
6. O sistema lida com variações de mapas, evitando depender de uma única rota decorada.
7. O editor permite criar e salvar fases sem alterar o código do motor ou do cérebro.
8. É possível trocar a composição física do indivíduo sem reescrever os sistemas de população e memória.

## 11. Limites e decisões em aberto

Ainda não foram fechados:

- arquitetura da rede neural;
- algoritmo de aprendizado individual;
- método de seleção e reprodução;
- mutação e eventual cruzamento de redes;
- momento em que descobertas se tornam visíveis para os demais agentes;
- formato de observação e espaço de ações;
- critérios formais de validação de uma descoberta;
- armazenamento e versionamento da memória;
- política de diversidade e prevenção de convergência prematura;
- formato de arquivo das fases;
- sistema de componentes e ciclo de vida das entidades;
- modelo de eventos e regras configuráveis no editor;
- interface e fluxo de trabalho do editor visual.

Essas decisões devem ser discutidas e registradas antes de serem tratadas como requisitos definitivos.
