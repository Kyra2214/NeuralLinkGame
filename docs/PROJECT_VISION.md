# NeuralLinkGame: visão do projeto

## 1. Objetivo

Construir um laboratório de agentes artificiais que aprendem a resolver jogos e desafios por experiência, evolução e compartilhamento de descobertas.

O projeto não começa com uma IA generativa nem com um modelo pré-treinado. O foco inicial é compreender e implementar mecanismos fundamentais de redes neurais, aprendizado e evolução.

Pergunta orientadora:

> Uma população de agentes inicialmente sem conhecimento consegue desenvolver, acumular e reutilizar habilidades para resolver desafios cada vez mais difíceis?

## 2. Os três pilares

### 2.1 Agente individual

Cada indivíduo terá seu próprio estado interno e mecanismo de decisão. Ele observa o ambiente, escolhe ações, recebe consequências e ajusta seu comportamento.

A implementação de neurônios, conexões, pesos e mecanismo de aprendizado será autoral. A arquitetura exata ainda será definida.

### 2.2 População e gerações

Vários indivíduos enfrentam o mesmo desafio. A população é avaliada e, ao final de um ciclo, indivíduos podem ser selecionados para reprodução, mutação e formação da próxima geração.

O tamanho inicial sugerido é de 10 indivíduos, apenas como parâmetro do primeiro experimento. O tamanho deverá ser configurável.

A evolução não deve ser confundida com o aprendizado individual: são mecanismos complementares, mas distintos.

### 2.3 Memória coletiva permanente

O conhecimento descoberto pertence ao projeto, não ao indivíduo que o descobriu.

Exemplo: um agente comete centenas de erros, encontra uma passagem segura e termina com pontuação negativa. Mesmo que seja eliminado, a descoberta válida deve continuar armazenada e poderá ser consultada por outros indivíduos.

A memória coletiva será independente da sobrevivência, da pontuação e da linhagem genética dos agentes.

## 3. Primeiro experimento: encontrar a chegada

Criar um percurso simples, visto de cima, no qual uma bola controlada por um agente precisa alcançar uma linha de chegada.

- O agente não recebe a rota correta.
- Precisa explorar e aprender por tentativa e consequência.
- O ambiente registra movimentos, colisões, erros, mortes e chegada.
- O experimento deve permitir repetir o mesmo mapa e também gerar variações.
- O desempenho deve considerar conclusão, tempo e ações utilizadas.

O primeiro ambiente deve ser pequeno o bastante para facilitar a depuração, mas completo o suficiente para demonstrar observação, decisão, ação, consequência e aprendizado.

## 4. Progressão de desafios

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

## 5. Pontuação inicial proposta pelo usuário

| Evento | Pontos |
|---|---:|
| Descoberta nova e válida | +2 |
| Utilizar uma descoberta já conhecida | 0 |
| Errar o caminho | -1 |
| Morrer | -1 |

A descoberta precisa representar conhecimento útil e contextual, não simplesmente um movimento diferente.

Uma descoberta deve ser preservada mesmo quando o indivíduo que a encontrou termina com saldo negativo ou é eliminado.

A definição operacional de descoberta, sua validação e a identificação de duplicatas ainda serão detalhadas. A pontuação de exploração também deverá ser analisada separadamente das métricas de conclusão e eficiência, sem alterar as regras acima sem decisão explícita.

## 6. O que significa aprender

O sistema deverá distinguir:

- experiência individual de um agente;
- parâmetros internos do agente, como pesos e conexões;
- conhecimento factual compartilhado, registrado na memória coletiva;
- desempenho em uma tarefa específica;
- capacidade de reutilizar conhecimento em mapas e tarefas diferentes.

Compartilhar uma descoberta não significa automaticamente copiar os pesos de um indivíduo para todos os demais. A política de compartilhamento e herança será definida na arquitetura.

## 7. Visualização e observabilidade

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

## 8. Critérios de sucesso

1. Um agente aprende a resolver o ambiente inicial.
2. A população melhora ao longo das gerações.
3. Descobertas permanecem disponíveis após a eliminação de seus autores.
4. Outros indivíduos conseguem aproveitar conhecimento compartilhado.
5. Habilidades anteriores não desaparecem quando novos desafios são introduzidos.
6. O sistema lida com variações de mapas, evitando depender de uma única rota decorada.

## 9. Limites e decisões em aberto

Ainda não foram fechados:

- arquitetura da rede neural;
- algoritmo de aprendizado individual;
- método de seleção e reprodução;
- mutação e eventual cruzamento de redes;
- momento em que descobertas se tornam visíveis para os demais agentes;
- formato de observação e espaço de ações;
- critérios formais de validação de uma descoberta;
- armazenamento e versionamento da memória;
- política de diversidade e prevenção de convergência prematura.

Essas decisões devem ser discutidas e registradas antes de serem tratadas como requisitos definitivos.
