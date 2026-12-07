# Project

> Documento consolidado. As seções abaixo preservam os documentos que formavam este grupo.

## Estado de manutenção — 2026-12-05

**Fonte canônica do estado por fase:** [STATUS.md](STATUS.md), fotografia do commit `ad11534`. A matriz separa código presente, cobertura automatizada, CI, validação Android e resultados experimentais. Os checklists e notas CP abaixo são histórico de desenvolvimento e podem conter estados anteriores; não prevalecem sobre STATUS.md.

A documentação foi reduzida a sete arquivos canônicos mais este índice: `PROJECT.md`, `EDITOR.md`, `ENGINE.md`, `OPERATIONS.md`, `HISTORY.md`, `DECISIONS.md` e `AUDITS.md`. O conteúdo dos documentos anteriores foi preservado nas seções `Fonte consolidada`, e os caminhos de navegação foram atualizados para os novos arquivos.

As branches removidas nesta rodada foram somente branches comprovadamente absorvidas pela `main`, por ancestralidade Git ou por PR já mesclada com base `main`. Branches de experimentos ou de trabalho sem integração completa foram mantidas.

## Trilha de evolução F1 — estado verificado em 2026-12-05

- **F1.A.1 — contrato de fitness estável: concluído e integrado na `main`.** O score bruto continua preservado; o modo estável evita que recompensas dependentes do estado global alterem a chave de seleção.
- **F1.A.3 — métrica reavaliável: concluído e integrado na `main`.** `ranking_mode="stable"` usa evidências locais do episódio; `ranking_mode="score"` continua como padrão histórico.
- **F1.A.4 — elitismo alinhado ao ranking: concluído e coberto por regressão.** O seletor recebe os indivíduos em ordem de `fitness_key`, e o breeder copia as elites sem mutação. O teste dedicado também prova o caso em que o score bruto favorece outro indivíduo.

O registro detalhado de cada submódulo está em [F1.A.1](F1A1_STABLE_FITNESS.md), [F1.A.3](F1A3_REEVALUABLE_SELECTION.md) e [F1.A.4](F1A4_STABLE_ELITISM.md). O próximo submódulo depois de F1.A.4 não está definido neste índice canônico; não iniciar F1.B/F1.C sem escolher o escopo e os critérios de aceite.

**Nota de manutenção:** os checklists detalhados abaixo preservam a sequência histórica de requisitos e CPs. Para o estado atual consolidado, use [STATUS.md](STATUS.md); para evidência de CI/build, use [OPERATIONS.md](OPERATIONS.md).


---

## Fonte consolidada: `PROJECT_VISION.md`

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

---

## Fonte consolidada: `FOUNDATION_SPEC.md`

# NeuralLinkGame: especificação funcional e técnica inicial

**Status:** especificação de fundação. Não substitui as decisões experimentais ainda abertas em `DESIGN_NOTES.md`.

## 1. Perfis de uso

O projeto começa como ferramenta local, voltada a uma pessoa que cria desafios e conduz experimentos. Não há requisito de conta, serviço remoto ou colaboração online nesta etapa.

### 1.1 Autor de fases
- Cria, abre, edita, valida e organiza fases.
- Posiciona, gira e configura elementos e entidades.
- Executa testes manuais da fase antes de treinar agentes.
- Importa e exporta arquivos de fase.

### 1.2 Pesquisador/operador de experimentos
- Configura ambiente, população, sementes e parâmetros de execução.
- Inicia, pausa, retoma e encerra experimentos.
- Observa indivíduos, gerações, métricas, trajetórias e descobertas.
- Compara execuções e exporta resultados.

### 1.3 Desenvolvedor de extensões
- Adiciona componentes, sensores, ações, entidades e tipos de objetivo.
- Usa interfaces documentadas sem precisar alterar sistemas não relacionados.
- Cria novos corpos sem acoplar a rede neural à geometria física.

Uma mesma pessoa pode exercer todos os perfis. Não haverá permissões ou autenticação no protótipo local.

## 2. Vocabulário e ciclo de vida

- **Projeto:** contêiner local que reúne fases, configurações, experimentos e metadados.
- **Fase:** definição versionada de um mundo, entidades, regras, objetivos e ponto(s) de início.
- **Episódio:** execução delimitada de uma fase sob uma configuração e uma semente determinadas.
- **Tentativa:** participação de um indivíduo em um episódio. Uma fase pode conter tentativas de vários indivíduos, conforme o modo de execução.
- **Indivíduo:** agente com identidade própria, componentes físicos, sensores, ações, estado e cérebro próprio quando conectado.
- **Geração:** conjunto/população submetido a um ciclo comum de avaliação e evolução.
- **Experimento:** unidade reproduzível que reúne fase(s), população, parâmetros, sementes, versão do código e resultados.
- **Descoberta candidata:** registro de uma observação, ação e consequência que pode representar conhecimento novo. Ainda não é conhecimento validado.
- **Descoberta validada:** descoberta candidata que passou pelos critérios de novidade, contexto e validação definidos no subsistema de memória.

### 2.1 Ciclo de episódio
1. Resolver a versão imutável da fase e a configuração do episódio.
2. Inicializar o mundo e os indivíduos com sementes registradas.
3. Executar passos de simulação, coletando observações, ações e eventos.
4. Encerrar por objetivo concluído, morte/falha, limite de passos ou cancelamento.
5. Persistir o resultado e os registros configurados.
6. Encaminhar descobertas candidatas para validação, sem depender da pontuação ou sobrevivência do autor.

A tentativa é a participação individual; o episódio é a execução do ambiente. Essa distinção permite que vários indivíduos compartilhem condições do mesmo episódio sem compartilhar estado interno.

### 2.2 Ciclo de geração
Uma geração agrupa indivíduos avaliados sob regras comparáveis. Aprendizado individual, avaliação, seleção e reprodução são etapas distintas. O algoritmo de evolução permanece em aberto até a fase correspondente.

### 2.3 Ciclo de experimento
Um experimento referencia versões exatas de fases, parâmetros, sementes, versão do programa e versão do conhecimento coletivo. Resultados não devem ser sobrescritos por uma execução posterior.

## 3. Critérios de aceite por sistema

Os critérios abaixo são condições observáveis de aceite, não afirmações de implementação concluída.

| Sistema | Critério mínimo de aceite |
|---|---|
| Fundamentos e configuração | Configuração inválida produz erro compreensível; semente repetida reproduz a sequência pseudoaleatória do mesmo fluxo. |
| Motor 2D | Atualização lógica funciona sem renderização; pausa, passo único e reinício têm efeitos distintos e previsíveis. |
| Componentes/indivíduo | Componentes são anexáveis/removíveis por contrato; Transform usa origem local central; corpo visual e colisor são independentes. |
| Física | Colisões e limites produzem resultados consistentes nas mesmas condições iniciais. |
| Editor | Criar, selecionar, mover, girar, configurar, desfazer/refazer, salvar e reabrir uma fase preserva os dados. |
| Biblioteca de elementos | Elementos têm tipo, ID estável e propriedades validadas; referências inválidas são reportadas. |
| Entidades do cenário | Comportamentos são configuráveis e não usam o cérebro da população por acidente. |
| Objetivos/eventos | Condições simples e compostas têm resultado determinístico e podem ser inspecionadas. |
| Ambiente de treinamento | Uma fase pode ser executada manualmente e por controlador de referência; sucesso, falha e morte são distinguíveis. |
| Sensores | O cérebro recebe somente observações explicitamente expostas pelo contrato; observações podem ser inspecionadas. |
| Cérebro neural | Entradas/saídas têm dimensões declaradas; propagação e persistência são reproduzíveis com parâmetros iguais. |
| Aprendizado individual | O ciclo observar-decidir-agir-consequência gera histórico e permite comparar estado anterior e posterior. |
| População | Cada indivíduo possui estado isolado; tamanho e sementes são configuráveis; resultados são rastreáveis por ID. |
| Evolução | Gerações, parentesco, seleção e alterações de parâmetros ficam registrados; descobertas não são descartadas por pontuação negativa. |
| Memória coletiva | Descobertas validadas persistem após morte/eliminação do autor e são consultáveis com seu contexto. |
| Curriculum/generalização | Avaliação inclui fases inéditas e mede retenção/transferência, não apenas desempenho em mapas vistos. |
| Desafios avançados | Interações e objetivos compostos podem ser descritos pela fase sem codificar a solução no cérebro. |
| Editor avançado | Fluxos de edição, teste, inspeção e organização funcionam sem editar código-fonte da engine. |
| Laboratório | Um experimento pode ser reproduzido por versão da fase, semente, parâmetros e versão do conhecimento. |
| Novos corpos | Um corpo adicional implementa os contratos sem alterar população, gerações ou memória coletiva. |
| Robustez/dados | Backup e recuperação preservam fases, experimentos e descobertas; migrações são explícitas e reversíveis quando possível. |
| Pesquisa experimental | Variantes são comparáveis sob protocolo registrado; resultados negativos também são preservados. |
| Distribuição | Uma instalação limpa consegue abrir exemplos, criar fase e executar um experimento seguindo a documentação. |

## 4. Dados que precisam ser persistidos

### 4.1 Projeto e fases
- ID do projeto, nome, versão do formato e metadados.
- ID estável da fase, versão, dimensões/unidades, entidades, componentes, propriedades, camadas, objetivos e referências.
- Histórico de alterações suficiente para identificar a versão usada por um experimento.

### 4.2 Execução e experimentos
- ID do experimento, fase e versão exata, parâmetros, sementes e versão do programa.
- ID do episódio/tentativa, indivíduo, geração, estado inicial/final, eventos, observações e ações conforme política de registro.
- Resultados: conclusão, duração/passos, erros, colisões, mortes e pontuação, sem misturar dimensões diferentes.
- Checkpoints necessários para retomar execuções longas.

### 4.3 Indivíduos e evolução
- Identidade, linhagem, geração e estado do indivíduo.
- Arquitetura e parâmetros neurais, estado interno persistível e configuração de componentes.
- Métricas e histórico de avaliação usados na seleção.

### 4.4 Conhecimento
- Descobertas candidatas e validadas, contexto, evidências, origem, episódio, autor, estado de validação e histórico.
- Relações entre descobertas equivalentes, contraditórias ou contextualmente incompatíveis.
- A identidade do autor é metadado de proveniência; a validade não depende de ele sobreviver.

### 4.5 Política de integridade
- Dados de origem não são silenciosamente sobrescritos.
- Formatos persistidos têm versão explícita.
- Migrações devem registrar versão de origem e destino.
- Exportações devem incluir metadados suficientes para interpretar o conteúdo.

## 5. Estratégia de formatos e versionamento

1. Arquivos de fase usarão JSON UTF-8, com um campo obrigatório `schema_version`, IDs estáveis e tipos explícitos.
2. A primeira versão do esquema será definida e validada antes da implementação do salvamento do editor. Este documento define a estratégia, não congela prematuramente todos os campos.
3. Configurações de projeto e experimento também terão versão de esquema explícita.
4. Dados tabulares e relacionais de execução/conhecimento poderão usar SQLite; arquivos de fase continuarão portáteis e independentes do banco.
5. Cada experimento guardará a versão exata da fase e do código. Uma fase editada depois gera nova versão, sem alterar a referência histórica.
6. Mudanças incompatíveis exigem migração explícita. O carregador deve rejeitar versões desconhecidas com mensagem acionável, nunca interpretar silenciosamente como versão atual.
7. Exportações portáteis devem incluir fase(s), metadados e referências necessárias, sem incorporar dependências ou código de terceiros sem revisão.

## 6. Processo de decisões técnicas (ADR)

Decisões arquiteturais relevantes serão registradas em `docs/DECISIONS.md` e indexadas em `docs/PROJECT.md`.

Cada ADR contém:
- contexto e problema;
- decisão e estado: proposta, aceita, substituída ou rejeitada;
- alternativas consideradas;
- consequências positivas, negativas e riscos;
- dependências e impacto nos formatos persistidos;
- data e referência aos commits relacionados.

Uma proposta não vira decisão aceita apenas por aparecer em documentação ou código. Decisões que afetem requisitos do usuário devem preservar a regra original ou registrar claramente a mudança e sua justificativa.

## 7. Decisões deliberadamente não fechadas

Esta especificação não escolhe:
- arquitetura neural, topologia ou funções de ativação;
- mecanismo de aprendizado individual;
- seleção, mutação, elitismo ou cruzamento;
- definição matemática final de aptidão;
- critério formal de descoberta válida, novidade e confiança;
- momento exato de disponibilização do conhecimento coletivo;
- política de compartilhamento de pesos neurais;
- linguagem final de regras/condições do editor;
- biblioteca gráfica ou dependências externas.

Esses tópicos permanecem em aberto até que seus requisitos sejam estudados na fase correspondente. A especificação não autoriza substituir o núcleo autoral por bibliotecas prontas.

## 8. Limites desta entrega

Este documento completa a especificação inicial da Fase 0. Não implementa motor, editor, cérebro, aprendizado, evolução ou persistência. Esses itens continuam pendentes no roadmap até existir código integrado e validação na etapa final.

---

## Fonte consolidada: `ROADMAP.md`

# NeuralLinkGame: roadmap completo

Este documento é o plano mestre do NeuralLinkGame. Ele descreve a evolução do projeto desde a especificação até um laboratório completo de criação de fases, aprendizado neural, evolução populacional e memória coletiva.

**Importante:** roadmap é planejamento, não prova de implementação. Uma tarefa só será marcada como concluída quando existir implementação verificável e evidência de funcionamento. Fases podem ser reordenadas quando uma dependência técnica justificar a mudança, mas decisões confirmadas não devem ser descartadas silenciosamente.

**Legenda:** `[x]` concluído com evidência; `[~]` implementação escrita, integração/validação final pendente; `[ ]` pendente.


## Estado documental vigente — 2026-12-04

Este bloco é a referência mais recente e prevalece sobre notas históricas abaixo quando estas ainda dizem que testes/build não foram executados. Os registros de cada checkpoint preservam o que era conhecido na data original.

- **CI #273 aprovado:** 493 testes Python passaram, 2 foram ignorados, 1 aviso e 9 subtests passaram; APK debug compilado e artefato publicado. [Execução #273](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47008699729). O novo harness multi-seed e seus testes de integração foram incluídos.
- A regressão `tests/test_multi_generation_progression.py` executa gerações 0, 1 e 2, verifica descendentes das gerações 1 e 2 com saída neural e deslocamento físico não nulos, e produz gerações 2 e 3. Isso prova execução/movimento na amostra determinística, **não aprendizagem do objetivo**.
- CI #267–#271 também compilaram o APK debug. Isso não equivale a JUnit, teste instrumentado ou validação em aparelho.
- Nesta execução, a instrução atual do usuário determina que testes, builds e baterias de validação sejam reservados para a etapa final. Nenhum deles deve ser executado durante a implementação.
- CP-074/075/076 estão compiladas no build debug mais recente, mas integração Android e comportamento em aparelho continuam pendentes de validação física. CP-076 continua heurística até benchmark real.
- CP-077: protocolo de benchmark pronto, sem medições físicas.
- CP-078: infraestrutura de release/SBOM não significa release autorizada ou publicada. O foco atual permanece no protótipo; nenhuma release deve ser preparada como prioridade.
- Índice da cobertura e escopo real do workflow: [AUTOMATED_TESTS.md](OPERATIONS.md). Histórico de números: [TEST_RESULTS.md](OPERATIONS.md).


## MEM-02: confirmação independente de descobertas coletivas (parcial)

- A descoberta começa como candidata; um único relato não a promove automaticamente a validated.
- A validação automática exige evidências elegíveis de pelo menos dois individual_id distintos no mesmo contexto, com estado, ação e consequência próprios.
- Repetições do mesmo indivíduo, mensagens herdadas e evidências explicitamente não elegíveis não contam como segunda confirmação.
- A promoção cria uma única reivindicação de +2, atribuída à primeira evidência; a confirmação posterior não recebe recompensa duplicada.
- O executor A→B processa reivindicações ao fim de cada rodada e registra ajustes tardios mesmo quando a vida autora já terminou.
- set_validation(status="validated") também exige duas fontes independentes. A consulta ao cérebro continua limitada a registros validados.
- A migração do schema v2 para v3 preserva o histórico e rebaixa registros legados validados com apenas uma fonte para candidatos; recompensas históricas já registradas não são apagadas.
- Adicionado teste de regressão para duas fontes, repetição pelo mesmo indivíduo e bloqueio de validação manual prematura. Testes/builds não executados; reservados à validação final.

## MEM-01: identidade canônica da evidência semântica coletiva (parcial)

- A consolidação de `interpreted_semantic_evidence` agora usa a identidade da mensagem de origem (`sender_id + episode_id + message_id`) como identidade estável da evidência.
- O receptor não é incluído no hash nem na proveniência canônica. Vários indivíduos podem manter interpretações locais da mesma mensagem, mas a herança global registra uma única evidência.
- As agregações semânticas continuam sendo reconstruídas a partir das evidências únicas persistidas, evitando somar snapshots repetidos.
- Adicionado teste de regressão cobrindo a mesma mensagem interpretada por dois indivíduos e consolidada em sequência.
- Testes/builds não foram executados nesta etapa, conforme a instrução atual; permanecem reservados à validação final.
- Próximos submódulos da frente de memória: confirmação independente de descobertas, consultas sob demanda sem copiar catálogo global para a vida, comunicação voluntária e escalonamento do ciclo de vida.
- 2026-12-05: consultas sob demanda implementadas (MEM-05, parcial até validação): lotes por arquivamento no depósito e provider preguiçoso na memória semântica. Escalonamento implementado (MEM-06): janela de 5 ticks ligada por padrão na consulta à memória coletiva; efeito comportamental ainda não medido. Detalhes em `RESUME_SESSION.md`.

## MEM-03: consolidação incremental de evidências (parcial)

- A reconstrução dos agregados em `consolidate_and_release()` percorre o cursor SQLite sem materializar todas as evidências canônicas de um registro com `fetchall()`.
- A decodificação JSON ocorre item a item; contadores, somas, conjuntos de contribuidores e consequências são mantidos como acumuladores.
- Preservadas as regras de agregação de `semantic-context`, `learned-skill`, `semantic-relation` e `transition-evidence`.
- O histórico continua append-only; sem remoção de evidências, mudança de schema, identidade, recompensa ou política de aprendizagem.
- Teste de regressão cobre os quatro tipos e verifica os agregados após consolidação/herança.
- CI #571: 628 testes passaram, 16 falharam e 14 subtests passaram. O novo teste passou; as 16 falhas existentes em outras áreas continuam impedindo a etapa de APK.
- Estado parcial até a validação final e medição comparativa de pico de memória com volumes crescentes de evidências.

## MEM-04: decisão neural de publicação coletiva (parcial)

- A opção opt-in `collective_publish_decision_enabled` continua desligada por padrão e ligada no executor populacional 2+X. Uma entrada sinaliza experiência pendente; uma saída neural dedicada escolhe compartilhar (valor positivo) ou reter (zero/negativo).
- A fila é FIFO, limitada a 32 oportunidades; cada decisão processa no máximo uma mensagem por tick. Oportunidades antigas expiram após 256 ticks por padrão; relatórios expõem enfileiradas, publicadas, retidas, expiradas, overflow, latência e taxa de publicação.
- A evidência do autor é registrada na memória individual antes da decisão de compartilhar. A recusa não apaga o aprendizado privado.
- Integração 2+X validada: `test_2plusx_declining_publication_keeps_real_private_evidence` cria uma vida por `_make_life`, usa o SQLite individual real e o chat real, recusa a publicação e verifica que conhecimento/evidência permanecem privados e nenhuma mensagem é publicada.
- CI #639 e CI #640 executaram o novo teste na suíte Python. CI #640 (commit `840e2d0`) passou com 2.180 testes Python, 33 subtests e 119 testes Kotlin; a etapa JUnit agora é bloqueante e passou sem `continue-on-error`.
- **Pendente:** medir custo por tick e taxa de publicação em execução populacional real. A integração da persistência privada está validada; a medição operacional de desempenho ainda não.
## F19-A: observabilidade do laboratório (parcial, 2026-12-05)

- Novo `lab/observability.py` (somente leitura sobre o que `record_generation` já grava): `episode_observations`, `neural_activity`, `weight_changes`, `brain_diff`, `provenance`, `replay_spec`, `build_report` e `export_report`. `ExperimentDashboard` delega a esses métodos.
- Oito métodos novos no serviço: `experiments.observations`, `neural_activity`, `weight_changes`, `brain_diff`, `provenance`, `replay_spec`, `report` e `export_report` (o relatório é gravado só em `exports/<id>-report.json` dentro do projeto).
- Antes não havia teste algum de `ExperimentDashboard` nem exposição dele no serviço; os novos testes estão em `tests/test_lab_observability.py` (fixture gravada à mão, sem rodar o coordenador).
- Sem mudança em reward, fitness, penalidades, seleção, schema ou regras de aprendizagem. Corrigida uma chave duplicada (`hard_memory_limit_bytes`) em `lab/metadata.py`, sem efeito de valor.
- **Não executado**: testes reservados para a validação final. Telas Android seguem pendentes.
- **F19-C (Kotlin, sem build):** modelos e parsers em `Models.kt` (`parseNeuralActivity`, `parseEpisodeObservations`, `parseWeightChanges`, `parseProvenance`, `parseReplaySpec`, `parseReplayOutcome`) e métodos em `NlgRepository.kt` para as consultas novas. Sem tela. Testes JUnit dos parsers em `ObservabilityModelsTest.kt` (cinco casos), com `org.json:json:20240303` adicionado só a `testImplementation`, porque o `org.json` do Android lança "not mocked" em teste local. Escrito, não executado; o passo JUnit do CI é informativo.
- **F19-E (Kotlin, sem build):** `ui/ObservabilitySection.kt` mostra proveniência (versões de código e conhecimento) e mudanças de pesos por geração no painel do laboratório; ligada via `NlgViewModel.loadObservability`, `LabScreen` e `App.kt`. Atividade neural, observações e replay por indivíduo ainda não têm tela. Não compilado nem visto em aparelho.
- **F19-F (Python + Kotlin):** `experiments.members` (lista os indivíduos de uma geração, a última por padrão) e `ui/IndividualInspector.kt`: escolhe um indivíduo e mostra sensores, atividade neural por camada e especificação de replay; o botão "Reproduzir episódio" chama `experiments.replay` e mostra o resultado ou o motivo da recusa. Python: 19 testes de `test_lab_observability.py` executados e aprovados. Kotlin: não compilado, sem teste de UI; `parseGenerationMembers` tem teste JUnit escrito e não executado. Limites: 12 indivíduos listados; a lista de ticks vem truncada em 200.
- **F19-G (Kotlin, sem build):** comparação de experimentos no painel do laboratório (`ui/ComparisonSection.kt`, `parseExperimentComparison`, `settingDifferences`, `NlgViewModel.compareExperiments`); três testes JUnit escritos e não executados. Limite: séries alinhadas pelo índice da geração.
- **F19-B:** `experiments.compare` e `experiments.replay`. O replay usa a revisão atual da fase no repositório; se a revisão ou o sha256 divergirem do registro, `EpisodeReplay` recusa com erro (não há versionamento de fases antigas).

## CP-079: orçamento explícito de ticks lógicos (parcial)

- `SimulationRunner.advance_ticks(tick_budget)` acrescenta ao runner de mundo um orçamento explícito de ticks lógicos por ciclo, mantendo `fixed_delta_seconds` invariável.
- O caminho populacional já possui orçamento por chamada em `LiveRun.advance(steps)`/`experiments.live_step` (limite de 500); no Android, `LiveSpeed` solicita lotes de 1, 5 ou 25 ticks e `LiveScreen` interpola os marcadores entre quadros.
- O caminho de tempo real `advance_frame` e o acumulador do relógio foram preservados; a aceleração não é simulada aumentando o delta temporal.
- Testes de contrato do novo método foram adicionados, mas **não executados** conforme a instrução desta missão. CI anterior cobre o serviço ao vivo, não o novo método.
- CP-079 permanece parcial até validação final e benchmark comparável visual/headless em aparelho; não há medição física nesta etapa.


## CP-080: sincronização da documentação física (2026-12-04)

- Auditoria do `PhysicsSystem` confirmou colisões círculo-círculo, círculo-retângulo, retângulo-retângulo e limites do mundo para ambos os corpos.
- A broad phase usa sweep-and-prune por AABB antes da narrow phase e expõe contadores de pares possíveis/candidatos.
- O integrador usa subpassos com deslocamento estimado máximo de 0,2 unidade; isso reduz tunneling, mas não é CCD analítica. A documentação foi corrigida para não declarar ausência de colisão retângulo-retângulo nem prometer CCD.
- Nenhum código de produção foi alterado neste checkpoint; a implementação já existia. Testes e benchmarks não foram executados nesta missão.


## CP-081: auditoria do editor de fases e reabertura (2026-12-04)

- Inspecionados `PhaseEditorScreen`, `EditorDraft`, `DraftHistory`, `NlgViewModel`, `NlgRepository`, `grid_phase.py`, `PhaseValidator`, `PhaseGallery` e o codec de fase.
- Confirmada a edição de fases existentes criadas pelo editor: `phaseDraft` lê `metadata.grid_editor`, `EditorDraft` reconstrói o rascunho canônico e `phases.create_from_grid` atualiza a mesma identidade com revisão incrementada.
- Fases legadas/externas sem `metadata.grid_editor` não são reconstruídas por aproximação; continuam disponíveis para visualização. `docs/OPERATIONS.md` foi corrigido para refletir essa limitação.
- O editor já possui zoom/pan, grade, A/B, seleção, operações individuais/em grupo, rotação, offsets contínuos, clipboard, undo/redo, camadas e salvamento/validação no núcleo. Propriedades avançadas de entidades pertencem à Fase 6.
- Não houve alteração de código de produção. Testes JUnit/Python e build Android não foram executados nesta missão.


## CP-082: obstáculos móveis no editor de grade (parcial)

- O catálogo do editor agora mapeia `moving_obstacle` para uma ferramenta utilizável; o rascunho guarda rota em células, velocidade e ciclo.
- A interface permite informar pontos como `coluna,linha; coluna,linha`, desenha a rota no canvas e edita velocidade/loop.
- `EditorDraft` converte os centros de células para coordenadas de mundo, restaura o metadado canônico e impede salvar rotas curtas, repetidas ou fora da folga segura do corpo.
- `grid_phase.py` aceita `moving_obstacle`, valida propriedades/rota/limites e grava entidade retangular com rota; `PhaseValidator` também rejeita pontos fora dos limites seguros.
- O `PhaseLoader` já cria `PatrolPath` e `PatrolBehavior`; testes adicionados para criação, persistência, carregamento, movimento, configurações inválidas e limites. **Não executados**, conforme a instrução desta missão.
- Inimigos (`enemy`) continuam sem ferramenta editável e permanecem como próximo item de integração do catálogo; propriedades específicas de armadilhas/zonas também seguem pendentes.


## CP-083: propriedades de armadilhas e zonas no editor (parcial)

- `GridBlock` agora persiste raio personalizado, dano, modo de acionamento (`contact`, `proximity`, `timed`), alcance e atraso; zonas seguras persistem raio.
- `PhaseEditorScreen` expõe os campos e escolhas no painel de propriedades; raio personalizado alimenta hit-test e renderização.
- `EditorDraft` valida e serializa os valores; `grid_phase.py` valida propriedades e transfere os valores para entidades; `PhaseLoader` já mapeia para `TrapState`/`CircularZone` e `ScenarioSystem` processa os gatilhos.
- Testes Python e JUnit adicionados para round-trip, mapeamento runtime e rejeição de valores inválidos. **Não executados** conforme a regra da missão.
- Inimigos (`enemy`) e catálogo/paleta totalmente integrada continuam pendentes.


## CP-084: inimigos editáveis no editor de fases (parcial)

- Adicionado `enemy` como ferramenta circular no catálogo/editor; a UI permite selecionar `patrol`, `pursue` ou `guard`.
- Propriedades editáveis: raio, rota, velocidade, ciclo, alvo, objeto protegido, alcance de detecção, FOV, raio de guarda e objetivo. As rotas são desenhadas no canvas.
- `EditorDraft` valida requisitos por comportamento e serializa/restaura os dados; `grid_phase.py` valida propriedades, rota e limites; `PhaseValidator` verifica rota, FOV e referências.
- `PhaseLoader` usa os comportamentos já existentes e agora resolve o alias `$agent` para o indivíduo efetivamente criado quando `spawn_individual=True`.
- Testes Python/JUnit adicionados para os três comportamentos, persistência, referências, alias `$agent` e configurações inválidas. **Não executados** conforme a regra da missão.
- A Fase 6 continua parcial: seleção explícita de pares de teletransportador, paleta totalmente integrada ao canvas e refinamentos restantes do catálogo ainda pendentes.


## CP-085: seleção explícita de pares de teletransportadores (parcial)

- `GridBlock`/`EditorDraft` reutilizam `targetEntityId` para persistir destinos diretos e oferecem `linkTeleporters`/`unlinkTeleporter` com vínculos recíprocos por ID.
- O painel Android lista os outros teletransportadores disponíveis (`block-XXXX`) e permite selecionar ou remover o vínculo; o campo legado `pair_id` continua compatível.
- `grid_phase.py` valida referências diretas, exige reciprocidade, preserva grupos `pair_id` e mantém pareamento automático por ordem para os teletransportadores restantes sem vínculo explícito.
- `PhaseValidator` já valida existência e tipo do destino. Testes Python/JUnit adicionados para vínculo direto, fallback, referências inválidas e unlink. **Não executados** conforme a regra da missão.


## CP-086: espessura contínua para overlays de caminho (parcial)

- `GridBlock` passou a distinguir a caixa de posicionamento em células das dimensões físicas do `path`; a espessura é contínua e independente do comprimento/orientação.
- Android expõe espessura em unidades do mundo, mostra pré-visualização durante o posicionamento, desenha a faixa com dimensões físicas e preserva o valor no metadado `grid_editor`.
- `grid_phase.py` valida espessura positiva, calcula largura/altura físicas, aplica limites rotacionados e gera `PhaseEntity` com dimensões físicas; hit-test/culling usam centro físico mesmo após rotação; `path` permanece overlay não bloqueante.
- Testes Python/JUnit adicionados para round-trip, dimensões físicas, limites, hit-test rotacionado e não bloqueio. **Não executados** conforme a regra da missão.
- Propriedades avançadas de `floor` e paleta totalmente integrada ao canvas ainda pendentes.


## CP-087: cores customizadas para overlays de piso e caminho (parcial)

- O catálogo declarativo agora descreve `color` para `floor` e `path`; o editor aceita hexadecimal `#RRGGBB` e persiste a escolha no rascunho canônico.
- `PhaseEditorScreen` expõe o campo e renderiza a cor selecionada; `grid_phase.py` valida formato e aplica a cor à entidade visual; `PhaseValidator` também verifica a propriedade.
- Testes Python/JUnit adicionados para persistência, round-trip e rejeição de cores inválidas. **Não executados** conforme a regra da missão.
- A paleta integrada ao canvas e previews mais ricos continuam pendentes.


## CP-088: previews visuais na paleta do editor (parcial)

- A faixa de ferramentas agora exibe glifo e amostra de cor por ferramenta, incluindo formas circulares, retangulares e a linha fina de `path`.
- A Biblioteca usa `shape` e `preview_color` do catálogo declarativo para mostrar uma amostra visual junto aos dados de cada elemento.
- Todos os tipos suportados pelo editor têm correspondência visual na faixa; tipos sem ferramenta executável continuam identificados como integração pendente.
- Nenhum teste/build foi executado; validação visual em aparelho fica reservada à etapa final.


## CP-089: paleta de ferramentas integrada ao canvas (parcial)
## CP-090: auditoria do contrato de propriedades de piso e fechamento de escopo da Fase 6 (parcial)

- O catálogo declarativo de floor define width, height e color. O painel geral edita dimensões; o painel específico de floor edita a cor hexadecimal.
- EditorDraft persiste o contrato no metadata.grid_editor; grid_phase.py valida dimensões/limites e cor; PhaseValidator rejeita cor inválida; PhaseLoader cria RectangleVisual com largura, altura e cor.
- Floor continua sendo overlay não bloqueante, conforme a decisão da Fase 6. Não há propriedade material/surface especificada no Roadmap, no catálogo ou no modelo de runtime; não foi inventado um novo efeito físico.
- A área especial atualmente modelada é safe_zone; platform é a superfície retangular sólida. Nenhum tipo adicional de área especial está definido como requisito.
- A implementação da Fase 6 está coberta pelos CP-064/071/082–090. O estado permanece [~] até a validação final de testes Python/JUnit, build e inspeção visual em aparelho.
- Próximo submódulo: auditoria da Fase 7, entidades de cenário, estados, regras, objetivos e comportamentos, comparando cada requisito com o código real.


- A seleção de ferramentas foi movida para uma faixa flutuante sobre o próprio canvas, ancorada na parte inferior e com rolagem horizontal.
- Cada chip mantém seleção direta e acessível, sem abrir a Biblioteca; a Biblioteca continua disponível para consultar detalhes e propriedades do catálogo.
- Glifos e cores de preview das ferramentas de elementos passam a usar shape e preview_color do catálogo declarativo, com fallback visual para ferramentas de edição sem entidade.
- Adicionado contrato estático da UI para garantir a presença da paleta sobre o canvas e o uso dos previews do catálogo. Testes/builds não executados, reservados à validação final.
- Próximo submódulo da Fase 6: propriedades avançadas de floor.


## Auditoria de evolução entre gerações (CP-061, parcial)
> Relatório consolidado: [Auditoria técnica CP-060 a CP-071](AUDITS.md).

## CP-076: perfis adaptativos de recursos móveis

- O diálogo de novo experimento oferece Económico, Equilibrado e Desempenho, com limites máximos de população 8/16/32.
- Os perfis são convertidos em `ExecutionBudget`: `max_workers=1` (execução serial deliberada até benchmark), `max_population_size`, `max_population_steps`, `max_wall_seconds` e `max_memory_bytes`.
- O teto de memória é calculado no aparelho no momento da criação a partir de PSS do processo como linha de base e uma folga relativa à memória disponível, com piso desejado limitado ao teto de 35% da RAM física; não usa `hard_memory_limit_bytes`/RLIMIT_AS.
- Battery Saver ou temperatura moderada reduzem um nível; temperatura severa força Económico. A UI aplica o teto efetivo também à validação do tamanho da população.
- Os limites são persistidos no manifesto pelo contrato existente de `ExecutionBudget`; o núcleo aplica os limites por geração em execução rápida e ao vivo e recusa reproduzir uma geração parcial se tempo/passos/memória excederem o orçamento.
- **Status atualizado (2026-12-03):** o código está incluído nos builds debug aprovados pelos CI #267–#271 e a suíte Python passou no #271. Não há teste JUnit, teste físico ou benchmark em aparelho. Os valores continuam heurísticos e permanecem `[~]` até calibração real.

## CP-075: execução Android em primeiro plano e retomada por checkpoint

- Serviço Android `ExperimentForegroundService` declarado como foreground service `specialUse`, com notificação persistente, `PARTIAL_WAKE_LOCK` durante a execução, ação para parar após a geração atual e restauração do identificador em caso de recriação do processo.
- A tela de Experimentos oferece **Segundo plano** para iniciar a execução sem manter a Activity visível; estado é sincronizado por broadcast/SharedPreferences com PID para ignorar estado fantasma após force-stop, e o cartão permite solicitar parada sem abrir a notificação; erros são exibidos na UI e mantidos em notificação não persistente.
- O serviço consulta o estado no núcleo; reativa sessões inativas com `experiments.resume`; avança gerações rápidas com `experiments.run_generation` ou continua uma geração ao vivo por `experiments.live_step` em lotes, sem exigir renderização.
- O núcleo grava checkpoint de entrada e diário de recuperação antes da geração e persiste a próxima população ao concluir. Se o processo for encerrado durante a geração, a retomada recomeça da última fronteira íntegra; a geração parcial não é declarada concluída.
- A ação de parar solicita encerramento após a geração em curso; o pedido é persistido para sobreviver a recriação do processo.
- **Status atualizado (2026-12-03):** APK debug compilado nos CI #267–#271 e suíte Python aprovada no #271. Isso não valida o serviço em aparelho, Doze, force-stop, notificações, wake lock ou política de distribuição. CP-075 permanece `[~]` até validação física.

## CP-074: armazenamento Android e pacotes portáteis

- A pasta privada do projeto continua em `filesDir/nlg-project`; a ponte Kotlin transfere arquivos somente por URIs concedidas pelo Storage Access Framework.
- A tela Dados permite exportar um NLGBundle para destino escolhido pelo usuário e importar um pacote selecionado.
- A importação copia o arquivo para `inbox/`, executa `bundles.verify` antes de `bundles.import` e remove a cópia temporária; o núcleo mantém validação de nome/caminho e recusa sobrescritas.
- A exportação usa `bundles.export` em `exports/`, valida que o caminho resolvido permanece dentro da pasta privada e transmite o pacote ao URI escolhido.
- **Status atualizado (2026-12-03):** APK debug compilado nos CI #267–#270 e suíte Python aprovada no #270. O fluxo SAF ainda não foi validado em aparelho. CP-074 permanece `[~]` até teste físico.

## CP-073: movimento visual contínuo no mapa ao vivo

- O mapa Android interpola X/Y dos indivíduos entre estados recebidos do núcleo, com animação linear e duração ajustada ao modo de velocidade (lento/normal/rápido/turbo).
- A interpolação é somente de apresentação: não altera ticks, decisões neurais, física, colisões, pontuação, trilhas persistidas nem estado da simulação. Pausar e avançar um passo continuam obedecendo ao controle lógico existente.
- A trilha e as métricas continuam derivadas dos pontos reais do núcleo; apenas o marcador visível é animado.
- **Status atualizado:** o código foi incluído na compilação APK debug dos CI #267–#270. O workflow não executa testes JUnit/Kotlin nem simulação visual; validação de animação e fluidez em aparelho permanece pendente.

## CP-072: pareamento explícito de teletransportadores

- O editor Android permite informar um ID de par em cada teletransportador; IDs são persistidos no rascunho reeditável.
- O núcleo exige que todos os teletransportadores usem IDs quando o recurso é ativado e que cada ID identifique exatamente dois elementos; destinos são recíprocos e independentes da ordem de criação.
- Compatibilidade: rascunhos antigos sem IDs mantêm o pareamento sequencial anterior; propriedades vazias continuam omitidas na serialização.
- **Status atualizado:** a suíte Python foi executada e aprovada no CI #270, e o APK debug foi compilado. O workflow não executa JUnit/Kotlin; a validação específica do editor em aparelho permanece pendente.

## CP-071: elementos interativos no editor por grade

- Android expõe ferramentas de chave, porta, teletransportador e caixa na paleta e persiste suas propriedades específicas em metadata.grid_editor.
- Serviço phases.create_from_grid converte chave para coletável, porta para barreira com estado, caixa para objeto empurrável/carregável e teletransportadores para pares com referências recíprocas. Pares incompletos são rejeitados.
- Navegação considera porta/caixa sólidos e chave/teletransportador circulares não bloqueantes; raios de chave e teletransportador seguem o catálogo (0,2 e 0,4). A/B podem compartilhar célula com elementos não bloqueantes.
- **Status atualizado:** a suíte Python foi executada e aprovada no CI #270, e o APK debug foi compilado. O workflow não executa JUnit/Kotlin nem teste em aparelho; a validação da integração do editor permanece parcial.
- Compatibilidade: teletransportadores sem `pair_id` mantêm o pareamento sequencial legado; com IDs explícitos, cada ID precisa ocorrer exatamente duas vezes e os destinos são recíprocos. Propriedades avançadas de armadilhas/zonas continuam pendentes.

## CP-069: auditoria estática da saída neural até a ação física

- `NeuralNetwork.forward_with_trace()` valida entradas finitas/dimensionais e propaga a rede sem ramo específico por geração; `NeuralNetwork.clone()` copia pesos/arquitetura e `ParameterMutation` altera uma cópia independente (padrão: probabilidade 0,05, sigma 0,1, ao menos uma alteração quando aplicável).
- `PopulationBreeder` conecta cada clone/mutação ao novo episódio; `PopulationRunner` executa `observe()` → `decide()` → `step()` para cada membro ativo. Nenhum defeito estático de herança/conexão ou caminho diferente entre gerações foi encontrado.
- O corpo circular normaliza qualquer vetor de ação acima de 1e-12 para direção unitária. Logo, saída pequena não significa movimento lento. O contador legacy só considera inatividade quando a ação física tem norma ≤1e-4 e o deslocamento ≤1e-6 por dez passos.
- O serviço do aplicativo configura `memory_replay_enabled=False`; memória coletiva também não substitui a ação neural. Replay não é suspeito principal no fluxo Android padrão.
- Sensores padrão incluem estado próprio, raios, contato, objetivo e proximidade. Com orientação zero, o seno/cosseno do estado próprio inclui cos=1; a observação inicial padrão não é toda zero, embora uma saída nula ainda seja possível conforme os parâmetros da rede.
- `PhysicsSystem` integra velocidade por `delta_seconds` em subpassos de até 0,2 unidade; colisões corrigem posição e removem a componente de velocidade contra a superfície. `EpisodeRunner.reset()` cria estado físico novo, reconecta o mesmo cérebro e preserva políticas/configurações necessárias. Nenhum defeito estático de reset ou integração foi encontrado.
- A telemetria existente já expõe norma da observação, saída neural, origem de replay, ação aplicada, magnitude, deslocamento, contador de inatividade, contatos, velocidade e motivo terminal. Nenhuma alteração executável foi necessária nesta etapa.
- A regressão atual é `tests/test_multi_generation_progression.py`: executada nos CI #268–#270; verifica ação neural e deslocamento físico de todos os descendentes amostrados nas gerações 1 e 2 e produz a geração 3.
- **Status atualizado:** ciclo multi-geração e movimento dos descendentes verificados na amostra determinística pelo CI #270. A causa única do sintoma original não está demonstrada, e aprendizagem do objetivo A→B ainda não foi medida.


## CP-070: auditoria de causas de morte e penalidades

- A terceira entrada na mesma célula aplica -30 no regime `legacy`; com o piso padrão -30, pode encerrar uma vida no mesmo tick conforme o saldo anterior.
- Sem descoberta própria, a pressão de exploração começa a cobrar no tick 150 e aplica -10 por intervalo padrão de 50 passos; pode somar-se a outras penalidades até o piso.
- Armadilhas podem reduzir a saúde até zero e teletransportadores perigosos podem emitir `entity.died` diretamente. A falha do objetivo encerra a vida independentemente do piso de pontuação.
- O motivo terminal distingue `objective_or_agent_failure`, `score_floor` e `step_limit`. A auditoria final deverá cruzar esse motivo com os eventos do episódio; não inferir causa apenas pelo saldo final.
- **Status:** inspeção estática/documental; sem alteração de regras e sem execução.

## CP-067: diagnóstico explícito de imobilidade e penalidade

- O quadro ao vivo classifica cada indivíduo como `moving`, `zero_action`, `collision_blocked`, `no_displacement` ou `not_observed`, usando ação física, deslocamento e contatos do último passo.
- Expõe também `inactivity_penalty_applied`, permitindo identificar quando a penalidade de inatividade já foi aplicada àquela vida.
- A auditoria estática identificou que a penalidade legada de -50 só é aplicada após 10 passos consecutivos sem deslocamento **e** com ação praticamente nula. Um indivíduo com ação não nula bloqueada por colisão não entra nessa condição.
- O regime de penalidade da instância `EpisodeRunner` começa como `legacy`. Embora `EvolutionCoordinator` aceite `life_policy=None`, `CoreService` fornece `IndividualLifePolicy()` na criação e retomada do experimento (padrões: 1000 passos e piso -30).
- Isso é uma pista concreta para separar cérebro que emite ação nula de bloqueio físico; não prova que esse seja o caso observado nas gerações posteriores.
- **Status:** telemetria implementada. O CI #270 executou a suíte Python e compilou o APK debug; isso não valida a telemetria em aparelho nem confirma empiricamente a hipótese de causa.
- CP-068 expõe no quadro ao vivo o regime de penalidade, a política de vida efetiva (`max_steps`/`minimum_score`) e o motivo de término do episódio. A auditoria do serviço corrigiu uma interpretação anterior: embora `EvolutionCoordinator` aceite `life_policy=None`, `CoreService` converte política ausente em `IndividualLifePolicy()` (padrões: 1000 passos e piso -30), tanto na criação quanto na retomada. `CoreService` não define nem recebe `penalty_regime`, portanto os episódios permanecem no padrão `legacy`. Assim, no fluxo padrão, a penalidade legacy -50 após dez ticks sem ação/deslocamento pode provocar `score_floor` no mesmo tick. Isso é uma explicação plausível para indivíduos que emitem ação nula, ainda sem confirmação empírica para os descendentes observados.


- A reprodução atual clona cérebros de elites e muta os demais; todos são conectados aos novos `EpisodeRunner` antes da execução.
- `PopulationRunner` chama observação, decisão neural e passo físico para cada membro ativo, sem um caminho de execução separado por geração.
- A cobertura anterior confirmava nascimento da geração 1, mas não verificava ação neural nem deslocamento dos descendentes.
- Instrumentação aditiva no quadro ao vivo expõe modo/velocidade efetiva de movimento, norma da observação, saída neural bruta, origem/registro de eventual ação recuperada da memória, ação física selecionada, magnitude, deslocamento e contador de imobilidade por indivíduo. Foi acrescentada regressão que percorre as gerações 1, 2 e 3 após concluir a geração 0.
- CP-066 ampliou o quadro ao vivo com velocidade física atual, contatos de colisão filtrados pelo indivíduo (entidade envolvida, causa e penetração) e indicador derivado de ação não nula sem deslocamento na presença de contato. Isso permite distinguir decisão silenciosa, ação convertida em velocidade, bloqueio por colisão e deslocamento ausente sem impor direção ou movimento artificial. Implementado em `service/live_run.py`; NÃO validado por execução.
- **Causa concreta encontrada:** `_configure_mini_grid_movement()` dividia `max_speed` por 10. Com fator padrão 1 e `fixed_delta_seconds=1/60`, o deslocamento era 0,001667 unidade por tick, 60 vezes menor que a mini-célula de 0,1 unidade. Esse defeito pode explicar a aparência de imobilidade, mas ainda não foi confirmado como causa única do sintoma específico das gerações posteriores. A conversão agora usa `1 / (MINI_GRID_SUBDIVISIONS * fixed_delta_seconds)` como velocidade-base, aplicada ao fator configurado, tanto para movimento direcional quanto diferencial.
- **Correção escrita:** deslocamento nominal de uma mini-célula por tick na configuração padrão, independente do intervalo temporal. A telemetria de observação, saída neural, ação e deslocamento permanece disponível para inspecionar descendentes.
- **Status:** correção implementada e regressões escritas, mas NÃO executadas. A causa única do sintoma geracional ainda não está empiricamente confirmada. Não afirmar validação das gerações 1+ até a execução final da suíte e uma simulação controlada.

---

## Visão do produto

O NeuralLinkGame é um motor agnóstico de jogos com inteligência própria. A prioridade é construir o ciclo perceber → decidir → agir → receber consequências → aprender, com evolução populacional e memória persistente. O usuário fornece o objetivo; o agente descobre o caminho sem receber uma estratégia pronta.

Os sistemas integrados são:

1. **Game Engine e adaptadores:** interpretam o ambiente hospedeiro, executam regras/ações e expõem observações e feedback por contratos estáveis.
2. **Sistema neural e evolutivo:** cada indivíduo possui seu próprio cérebro; indivíduos aprendem, são avaliados e participam de gerações.
3. **Memória individual/coletiva e laboratório:** experiências e descobertas são preservadas e analisadas sem confundir herança, aprendizado e conhecimento coletivo.
4. **Ferramentas de criação e observação:** editor, visualização e interface Android apoiam a configuração e inspeção do laboratório, sem ditar estratégias ao cérebro.

O protótipo 10×10/A→B é um ambiente de ensaio, não o produto final. Pokémon FireRed é o primeiro benchmark externo considerado para uma etapa futura, depois que os contratos do motor e a aprendizagem forem demonstrados em ambientes controlados.

---

## Fase 0: visão, requisitos e decisões fundamentais

### Objetivo
Transformar a ideia em especificações que orientem a implementação sem fechar prematuramente decisões ainda em discussão.

- [x] Registrar a visão geral do projeto.
- [x] Definir desenvolvimento autoral do núcleo.
- [x] Definir Python como linguagem inicial.
- [x] Definir a bola/círculo como primeiro indivíduo.
- [x] Definir a memória coletiva independente da sobrevivência e pontuação do indivíduo.
- [x] Definir a pontuação inicial proposta:
  - descoberta nova e válida: +2;
  - utilização de descoberta conhecida: 0;
  - erro de caminho: -1;
  - morte: -1.
- [x] Definir o editor visual de fases como parte central do produto.
- [x] Definir a separação entre indivíduo neural e entidades do cenário.
- [x] Definir o princípio de corpo modular e cérebro independente.
- [x] Especificar os tipos de usuário e os principais fluxos de uso.
- [x] Definir o que é uma fase, um episódio, uma tentativa, uma geração e um experimento.
- [x] Definir critérios de aceite para cada sistema principal.
- [x] Definir quais dados precisam ser persistidos.
- [x] Definir estratégia de versionamento de fases e formatos de dados.
- [x] Definir o processo de documentação de decisões técnicas.

**Entrega:** especificação funcional e técnica inicial aprovada.

## Fase 1: arquitetura do projeto e fundações

### Objetivo
Criar uma base modular em que editor, motor, cérebro e persistência possam evoluir sem dependência circular.

- [x] Definir a estrutura de pacotes Python.
- [x] Separar domínio, lógica do motor, renderização, editor, rede neural, evolução e persistência.
- [x] Definir interfaces entre editor e motor.
- [x] Definir interfaces entre motor e indivíduo.
- [x] Definir interfaces entre indivíduo e cérebro.
- [x] Definir interfaces entre motor e entidades do cenário.
- [x] Definir configuração central do projeto.
- [x] Definir sistema de logs e níveis de diagnóstico.
- [x] Definir tratamento de erros e validação de dados.
- [x] Definir convenções de coordenadas, unidades, escala e tempo.
- [x] Definir execução determinística por semente aleatória.
- [x] Definir formato inicial de configuração e salvamento.
- [x] Documentar dependências e suas licenças.

**Entrega:** esqueleto executável e contratos entre os módulos documentados.

**Estado:** estrutura de pacotes, contratos, configuração, logging, erros, coordenadas, aleatoriedade e envelope de persistência escritos. A execução/integração ainda não foi validada; essa validação permanece reservada para a etapa final. O desenvolvimento pode avançar sobre a fundação, sem declarar a validação concluída.

## Fase 2: Game Engine 2D mínimo

### Objetivo
Criar o mundo independente da inteligência que irá controlá-lo.

- [~] Janela de simulação: pertence à interface Android (Fase 24). Verificado em 2026-12-05 (F19-N): `ui/LiveScreen.kt` mostra a execução de um experimento ao vivo (mapa, indivíduos, trilhas, chat) e `ui/PhaseTestScreen.kt` o playtest manual de uma fase; ambos escritos, sem build nem validação em aparelho. Não há janela desktop, e o núcleo continua separado da renderização.
- [~] Implementar mundo 2D e sistema de coordenadas X/Y.
- [~] Implementar tempo de simulação e atualização por passos.
- [~] Separar simulação lógica da renderização.
- [~] Implementar câmera e conversão entre coordenadas do mundo e da tela.
- [~] Implementar grade e unidades de medida.
- [~] Implementar entidades com identificadores estáveis.
- [~] Implementar ciclo de vida: criação, atualização, remoção e reinicialização.
- [~] Implementar sistema de eventos do mundo.
- [~] Implementar pausa, avanço de um passo e reinício.
- [~] Implementar modo de simulação sem renderização.
- [~] Implementar registro reproduzível de episódios.

**Entrega:** mundo 2D funcional que pode ser executado visualmente ou em simulação acelerada.

**Estado:** implementação-base escrita em `engine/`: entidades, mundo, eventos, relógio de passo fixo, runner, modo headless, gravação de episódios, câmera e grade lógica. A execução populacional ao vivo já aceita lotes de ticks e a interface Android possui velocidades e interpolação visual. CP-079 acrescenta a API de orçamento ao runner de mundo. A validação final e o benchmark visual/headless em aparelho permanecem pendentes.

## Fase 3: sistema de componentes e indivíduo modular

### Objetivo
Garantir que o corpo possa mudar sem reconstruir o cérebro ou os sistemas de população.

- [~] Implementar composição de entidades por componentes.
- [~] Implementar Transform com posição, rotação e escala.
- [~] Definir origem local (0, 0) de cada indivíduo.
- [~] Implementar componente visual separado da geometria física.
- [~] Implementar componente Body.
- [~] Implementar componente Collider independente da aparência.
- [~] Implementar componente Sensors.
- [~] Implementar componente Movement/Actions.
- [~] Definir interface comum de observação e ação.
- [~] Implementar o círculo como primeiro corpo.
- [~] Implementar colisor circular centrado na origem local.
- [~] Permitir configurar raio e propriedades físicas.
- [~] Garantir que o colisor acompanhe o Transform.
- [~] Garantir que o cérebro não acesse diretamente detalhes internos do corpo.
- [~] Criar uma entidade de teste sem cérebro para validar o motor físico.
- [~] Documentar como novos corpos e capacidades poderão ser adicionados.

**Regra:** o primeiro corpo é um círculo. Outros formatos são expansão futura; não devem ser necessários para validar a primeira versão.

**Entrega:** indivíduo circular modular, com origem central e colisor separado do visual.

**Estado:** componentes, indivíduo modular e visualização independente de corpo/colisor escritos. CP-093 alinha `IndividualPort` e `ActionReceiver` à API efetiva (`observe(world)`/`apply_action(...)`) e acrescenta regressões de separação visual/física e indivíduo sem cérebro. Integração completa com física, sensores concretos e validação final permanecem pendentes.

## Fase 4: física, colisões e navegação básica

### Objetivo
Dar consistência física ao ambiente e às interações.

- [~] Definir modelo de movimento e integração física inicial.
- [~] Implementar velocidade e aceleração.
- [~] Implementar limites do mundo.
- [~] Implementar colisão círculo-círculo.
- [~] Implementar colisão círculo-parede.
- [~] Implementar colisão com obstáculos retangulares.
- [~] Implementar detecção de contato e resolução de colisão.
- [~] Implementar materiais ou propriedades de superfície, se necessários.
- [~] Implementar zonas de perigo e zonas de objetivo.
- [~] Implementar reinício de posição e estado.
- [~] Registrar colisões e causas de morte.
- [~] Criar cenários de validação física.

**Entrega:** o círculo se movimenta e colide de maneira previsível.

**Estado:** integração, colisões e zonas iniciais implementadas em código. CP-093 corrige a distância e a normal do contato círculo-retângulo usando segmentos em coordenadas do mundo, inclusive com rotação e escala não uniforme, e adiciona regressão geométrica. CP-094 resolve contatos simultâneos nos dois eixos ao alcançar cantos dos limites, tanto para círculos quanto para retângulos, com regressões dedicadas. Na validação direcionada da branch `audit/phase-4-physics-validation-2026-12-06`, os testes de movimento, colisões, geometria, limites, broad phase e cenários passaram: **50 testes**; os quatro cenários preparados (círculo-círculo, círculo-parede, limites e zona de perigo) também passaram diretamente. A fase permanece implementada em parte: validação visual/aparelho, benchmark e combinações físicas não cobertas continuam pendentes.

## Fase 5: editor visual de fases, núcleo

### Objetivo
Permitir criar uma fase simples visualmente, sem escrever código.

- [~] Criar tela principal do editor (Compose `PhaseEditorScreen`, integração escrita; build/validação pendentes).
- [~] Criar área de edição com grade (editor por toque, A/B, paredes, obstáculos e perigos).
- [~] Implementar zoom e movimentação da câmera (pinça, pan, zoom +/− e ajustar).
- [~] Implementar seleção de células e objetos (CP-056: seleção independente de células por toque/alternância e arraste retangular; seleção de blocos/objetos permanece disponível. Limite de 10.000 células por seleção para conter uso de memória; testes escritos, sem execução/build).
- [~] Implementar posicionamento de elementos (pontos A/B e blocos por toque/arraste).
- [~] Implementar mover, duplicar e excluir elementos (CP-057: seleção, movimentação por arraste e exclusão de A/B; pontos únicos não são duplicáveis. Blocos mantêm operações individuais e em grupo; elementos adicionais ainda dependem do catálogo da Fase 6).
- [~] Implementar rotação de elementos em ângulos definidos (CP-058: campo numérico aceita qualquer ângulo válido de 0° a <360°; modelo, interseção célula/forma, colisão, pathfinding e transform físico suportam ângulos arbitrários; editor acrescenta passos de ±15° e zeragem. Testes JUnit/Python existentes, não executados/build pendente).
- [~] Implementar encaixe na grade e posicionamento livre quando aplicável (CP-060 implementou offsets contínuos no modelo/payload/renderização, arraste subcelular, validação geométrica de limites/colisões em movimentação individual/em grupo, criação, duplicação, rotação, propriedades e clipboard; fases do editor podem ser reabertas com camadas, rotação e offsets preservados, e salvas novamente no mesmo ID com revisão incrementada. Regressões adicionadas, NÃO executadas; build/validação final pendentes).
- [~] Implementar seleção múltipla (toque alterna seleção de blocos; mover, duplicar e excluir em grupo).
- [~] Implementar copiar e colar elementos (clipboard local do editor, cópia de conjuntos com rotação/arranjo preservados e colagem com deslocamento incremental validado).
- [~] Implementar desfazer e refazer (CP-055: pilhas simétricas undo/redo, histórico limitado a 100 snapshots, novo ramo de edição limpa o redo; controles no editor. Testes escritos, não executados/build pendente).
- [~] Implementar painel de propriedades do elemento selecionado (tipo e dimensões dos blocos; propriedades específicas avançadas ainda pendentes).
- [~] Implementar camadas visuais e bloqueio/ocultação de camadas (CP-054: criar/selecionar camadas; ocultar/mostrar; bloquear/desbloquear; atribuir blocos por `layer_id`; persistir `visible`/`locked` em `PhaseLayer`; camada Principal controla A/B. Testes escritos, sem execução/build).
- [~] Implementar salvar fase.
- [~] Implementar abrir fase.
- [~] Implementar validação de fase antes de executar.
- [~] Criar formato de arquivo de fase versionado e documentado.
- [~] Criar fase vazia, salvar, fechar e reabrir preservando os dados.

**Entrega:** editor utilizável para montar, editar e salvar uma fase básica.

**Estado:** modelo de fase, schema JSON versionado, repositório atômico, validação e carregamento escritos no núcleo Python. O app Android já contém a tela Compose do editor por toque com grade, zoom/pan, criação de A/B e blocos, desfazer, e agora seleção, movimentação, duplicação e exclusão de blocos. CP-050 acrescentou rotação em passos de 90° para blocos, com dimensões ocupadas, caminho livre e `Transform2D.rotation_radians` coerentes no núcleo. CP-051 acrescentou seleção múltipla de blocos e movimentação, duplicação e exclusão em grupo. CP-052 acrescentou copiar/colar de conjuntos de blocos com clipboard local, preservação de arranjo e rotação e validação de limites/sobreposição. CP-053 acrescentou painel contextual para editar tipo e dimensões de blocos, com validação de limites, A/B e sobreposição. CP-054 acrescentou camadas visuais criáveis/selecionáveis, visibilidade e bloqueio, com atribuição dos blocos e persistência no schema de fase existente (`PhaseLayer`); ocultação não remove a colisão física, e bloqueio protege somente a edição. CP-055 acrescentou histórico simétrico de desfazer/refazer, limitado a 100 snapshots, com descarte do ramo de refazer após nova edição. CP-056 acrescentou seleção independente de células por toque e arraste retangular, com teto de 10.000 células por seleção; a seleção não altera o documento. CP-057 ampliou a seleção de objetos para os pontos únicos A/B, com destaque visual, movimentação por arraste e exclusão; duplicação de pontos não é permitida por sua semântica de unicidade. CP-058 consolidou o uso de ângulos arbitrários no editor, com campo numérico, passos de ±15° e retorno a 0°. CP-059 auditou o contrato grid-native. CP-060 implementou o posicionamento contínuo: offsets X/Y em `GridBlock`, payload, renderização e arraste subcelular; o núcleo valida offsets no intervalo `[-0.5, 0.5)`, limites geométricos e células vizinhas no pathfinding. A validação geométrica compartilhada cobre movimentação individual/em grupo, criação, duplicação, rotação, edição de propriedades e clipboard. O rascunho canônico é persistido em `metadata.grid_editor`; fases do editor podem ser reabertas com camadas, camada ativa, dimensões, rotação e offsets preservados e salvas novamente no mesmo ID com revisão incrementada. O codec de fase preserva `metadata` integralmente. Fases antigas ou criadas fora do editor, sem `grid_editor`, continuam sem conversão destrutiva e não exibem a ação de reabertura no editor de grade. CP-060 está implementado em código; a suíte Python foi executada no CI #270 e o APK debug compilado. O workflow não executa JUnit/Kotlin; validação física e os fluxos visuais combinados do editor permanecem pendentes. As propriedades específicas e operações dos elementos adicionais foram ampliadas na Fase 6 (CP-071/083/085/086/087/090); o editor já persiste e reabre esses dados. A validação integrada, física e visual continua pendente. Na branch `audit/phase-5-editor-validation-2026-12-06`, 124 testes Python direcionados de criação, persistência, validação, galeria, camadas, referências e playtest manual passaram. O build/JUnit Kotlin, a inspeção visual e a validação em aparelho não foram executados porque este ambiente não possui Gradle nem `gradlew`.

## Fase 6: biblioteca de elementos e entidades do cenário

### Objetivo
Transformar o editor em uma caixa de ferramentas de construção de jogos.

- [~] Criar catálogo/paleta de elementos (catálogo declarativo, API `elements.catalog`, biblioteca e faixa visual de ferramentas conectadas; CP-088 adiciona glifos/cores na faixa e previews de forma/cor na Biblioteca. A paleta ainda pode receber refinamentos de organização e interação).
- [~] Implementar pisos e caminhos (CP-064/086/087/090: `floor` e `path` são overlays não bloqueantes; `path` permite espessura contínua; ambos expõem dimensões e cor hexadecimal editável, com hit-test, desenho, persistência e validação física. CP-090 auditou o contrato completo de `floor`: largura, altura e cor são as propriedades definidas pelo catálogo e todas são editáveis/validadas. Não existe requisito de material/surface no catálogo ou no modelo atual, portanto nenhum efeito físico não especificado foi inventado).
- [~] Implementar paredes.
- [~] Implementar obstáculos estáticos (paredes e obstáculos retangulares já suportados pelo editor; catálogo completo ainda em integração).
- [~] Implementar obstáculos móveis (CP-082: ferramenta no editor, rota por centros de células, velocidade/ciclo, desenho da rota, conversão world-space, validação de limites e runtime `PatrolBehavior`/`PhysicsSystem`; testes adicionados, ainda não executados).
- [~] Implementar caixas interativas (CP-071: crate configurável com coleta automática e impulso máximo, renderização/colisor/runtime já disponíveis no loader).
- [~] Implementar armadilhas (CP-065/083: `trap` circular pode ser inserida, selecionada, renderizada e persistida; CP-083 acrescenta edição de raio, dano, gatilho contact/proximity/timed, alcance e atraso, com mapeamento para `TrapState`; testes adicionados, não executados).
- [~] Implementar zonas de dano e zonas seguras (CP-065/083: `damage_zone` e `safe_zone` têm hit-test circular, raio editável, persistência e conversão para `CircularZone`; `damage_zone` também expõe dano/acionamento/alcance/atraso; testes adicionados, não executados).
- [~] Implementar ponto inicial do indivíduo.
- [~] Implementar linha/área de chegada.
- [~] Implementar portas abertas e fechadas (CP-071: ferramenta de porta na paleta, estado aberto/fechado editável e key_id opcional; porta fechada bloqueia o caminho e exige referência de chave válida quando configurada).
- [~] Implementar chaves e itens coletáveis (CP-071: ferramenta de chave com key_id editável, coletável no loader e validação de referência da porta).
- [~] Implementar teletransportadores com entrada e destino configuráveis (CP-071/085: pares automáticos por ordem e por `pair_id` mantidos; CP-085 adiciona seleção direta do teletransportador de destino por `block-XXXX`, vínculo recíproco e desvinculação; testes adicionados, não executados).
- [~] Implementar plataformas e áreas especiais, se exigidas pelo modelo de jogo (CP-064 adicionou `platform` retangular sólido; `safe_zone` cobre a zona especial atualmente definida. Não há outro tipo de área especial especificado no catálogo/roadmap).
- [~] Implementar propriedades específicas por tipo de elemento (CP-071 cobre chave, porta, teletransportador e caixa; CP-083 cobre armadilha e zonas; CP-084 cobre inimigo patrol/pursue/guard; CP-085 cobre destino explícito de teletransportador; CP-086 cobre espessura de caminho; CP-087/090 cobrem cor, dimensões e contrato de piso/caminho).
- [~] Implementar identificadores e referências entre elementos.
- [~] Implementar duplicação de grupos de elementos.
- [~] Implementar pré-visualização de cada elemento na paleta (CP-088 previews na Biblioteca/faixa; CP-089 paleta flutuante sobre o canvas, seleção direta e previews derivados do catálogo).
- [~] Validar configurações incompletas ou referências quebradas.

**Entrega:** biblioteca inicial de peças para construir mapas variados.

**Estado:** catálogo declarativo de 16 tipos, schemas de propriedades, previews por definição, validação semântica e conversão de fase para entidades/componentes do mundo implementados no domínio. CP-095 auditou a correspondência dos 16 tipos com as ferramentas do editor e adicionou verificação de consistência dos defaults declarados. CP-062 acrescentou API JSON `elements.catalog` e consumo tipado pelo cliente Android; CP-063 conectou o catálogo à biblioteca visual. CP-071 cobre chave, porta, teletransportador e caixa; CP-082 adiciona obstáculo móvel; CP-083 adiciona propriedades de armadilhas/zonas; CP-084 adiciona inimigos com patrulha, perseguição e guarda; CP-085 adiciona destino explícito recíproco; CP-086 adiciona espessura contínua para `path`; CP-087/090 fecham as propriedades catalogadas de piso/caminho; CP-088/089 integram previews e seleção direta na paleta sobre o canvas. A auditoria CP-090 não encontrou propriedade de material/surface definida; o contrato de piso existente (width, height, color) está integralmente exposto e validado. Os testes Python direcionados desta revisão passaram (**143 testes**), cobrindo catálogo, API, conversão, camadas, validação, referências, comportamentos, armadilhas e segurança populacional. JUnit/Kotlin, build Android e validação visual/física em aparelho permanecem reservados à etapa final. Comportamentos autônomos completos permanecem na Fase 7.

## CP-091: auditoria de implementação das entidades de cenário (2026-12-04)

- A auditoria confirmou o modelo separado `ScenarioEntity`/`ScenarioSystem` em relação a `ModularIndividual`; estados e objetivos próprios são componentes da entidade.
- Confirmados os comportamentos de patrulha por pontos, perseguição por alcance/FOV com fallback para patrulha e guarda de entidade/posição com retorno ao raio protegido.
- Confirmadas condições configuráveis de proximidade, inventário e evento; ações de estado, evento, porta, ativação, pickup, drop, push e neutralização.
- O carregador injeta componentes, comportamentos e regras a partir das propriedades da fase. A validação semântica verifica estruturas, referências, estados e parâmetros.
- A ordem de atualização é estável pela ordem das entidades do mundo. Limitações mantidas: perseguição sem oclusão por paredes; movimento de patrulha/guarda cinemático; construtor visual de regras e overlays continuam na Fase 24.
- Nenhum código de produção precisou ser criado neste submódulo: as capacidades do núcleo já estavam implementadas. Documentação foi alinhada aos contratos efetivamente encontrados.
- Testes/build não executados, conforme a instrução atual; ficam reservados à validação final.
- Próximo submódulo: auditoria da Fase 8, com foco em cobertura do grafo de objetivos, eventos, transições, validação e sessão manual sem cérebro/população.

## CP-092: câmera 2D com escala uniforme no mapa e playtest (parcial)

- Criada a câmera ortográfica `WorldCamera2D` no adaptador Android, mantendo a conversão mundo/tela fora do núcleo de simulação.
- A câmera ajusta o mundo ao viewport com escala uniforme e centralização, preservando proporções e aplicando letterbox quando necessário.
- O mapa ao vivo e a tela de teste de fase usam a mesma transformação para entidades, trajetórias, grade e dimensões físicas; a simulação e os dados de posição não são alterados.
- Adicionados testes unitários para ajuste/centralização, conversão inversa e rejeição de dimensões inválidas. **Não executados**, conforme a instrução atual de reservar testes e builds para a validação final.
- Estado parcial até revisão integrada, execução da suíte Android e inspeção visual em diferentes proporções de tela.

## CP-093: contratos do indivíduo e contato círculo-retângulo em espaço de mundo

- A interface `IndividualPort` agora corresponde ao indivíduo implementado: observação recebe `WorldPort` e ações entram por `apply_action`. `ModularIndividual` expõe esse adaptador sem entregar componentes ao cérebro.
- Adicionadas regressões para corpo circular sem cérebro, observação/ação pelos contratos e independência entre raio visual e raio físico.
- A colisão círculo-retângulo agora encontra o ponto mais próximo nos segmentos das arestas transformadas e calcula distância, normal e penetração em coordenadas do mundo. Isso evita falsos negativos/penetrações incorretas com rotação e escala não uniforme.
- Adicionada regressão com retângulo rotacionado e escala X diferente da escala Y; a correção posicional deve encerrar exatamente no contato.
- Atualizado `docs/ENGINE.md` e o ADR-002 para refletir os contratos reais.
- Testes adicionados, **não executados**. Nenhum build foi realizado; a validação continua reservada para o fechamento das fases.

## CP-094: resolução simultânea dos limites do mundo

- A física agora resolve cada face violada do limite no mesmo subpasso, em vez de corrigir somente a maior penetração.
- Círculos e retângulos podem tocar um canto e são corrigidos nos dois eixos, com um evento de contato por face.
- Adicionadas regressões para círculo e retângulo dinâmico no canto superior direito do mundo.
- Testes adicionados, **não executados**. Sem build; a validação final permanece reservada.

## CP-095: consistência do contrato declarativo de elementos

- Revisada a ligação entre o catálogo Python, a API `elements.catalog`, os modelos Kotlin e as ferramentas do editor: os 16 tipos declarados têm correspondência no editor (início/chegada continuam como marcadores dedicados).
- As propriedades específicas dos tipos estão presentes no painel contextual: rota/velocidade, comportamento e detecção de inimigos, dano/gatilho/atraso, chave/porta, teletransportador, caixa, espessura e cor de piso/caminho.
- Acrescentado teste de contrato que verifica unicidade das propriedades e coerência de cada valor padrão com tipo, mínimo e opções declaradas.
- Não foi necessário alterar a lógica de produção neste submódulo; a cobertura automatizada é adicionada, mas **não executada** conforme a regra de validação final.

## Fase 7: entidades com objetivos, regras e comportamentos

### Objetivo
Permitir que cada entidade do cenário tenha função própria sem confundir sua lógica com a rede neural do indivíduo.

- [~] Definir modelo de entidade do cenário.
- [~] Separar entidade do cenário de indivíduo da população.
- [~] Definir propriedades, estados e eventos das entidades.
- [~] Criar sistema de condições e ações configuráveis.
- [~] Implementar objetivos individuais de entidades.
- [~] Implementar patrulha por pontos.
- [~] Implementar detecção por alcance ou campo de visão.
- [~] Implementar perseguição de alvo.
- [~] Implementar retorno à posição ou rota de patrulha.
- [~] Implementar guarda de região ou objeto.
- [~] Implementar ativação por proximidade, contato ou evento.
- [~] Implementar estados de entidades, como inativa, ativa, alerta, derrotada e concluída.
- [~] Permitir configurar parâmetros no editor. (painel de propriedades, editor de regras/sensores e rotas)
- [~] Permitir visualizar rotas e áreas de percepção no editor. (overlays de rota e de alcance/campo de visão de inimigos)
- [~] Garantir que entidades não controladas pela população usem regras próprias e reproduzíveis.

**Exemplo de uso:** inimigo protege uma chave, outro patrulha um corredor, uma porta só abre após uma condição e a bola é o indivíduo neural que precisa resolver a fase.

**Entrega:** entidades do cenário configuráveis com objetivos e comportamentos próprios.

**Estado:** modelo, estados, objetivos, patrulha, perseguição, guarda e regras configuráveis implementados no núcleo. A validação direcionada desta revisão passou (**83 testes**), cobrindo entidades separadas do indivíduo neural, ações, condições, objetivos compartilhados e comportamentos. A edição visual de rotas, propriedades e regras será feita no editor por toque (Fase 24). Permanecem as limitações de perseguição sem oclusão/raycast, patrulha e guarda cinemáticas, ausência de combate e validação visual/aparelho.

## CP-092: auditoria do grafo de objetivos e runtime (2026-12-04)

- Confirmado `ObjectiveGraph` serializável com objetivos reach/collect/activate/survive/eliminate/avoid/transport, grupos all/any, dependências, pré/pós-condições e conclusão global all/any.
- Confirmado `ObjectiveSystem` com estados pending/active/completed/failed, progresso temporal, eventos de início/conclusão/falha, vitória/falha da fase e reinício.
- Condições cobertas: proximidade, evento, estado de entidade, item coletado, porta aberta, tempo decorrido, colisão e entidade derrotada.
- `PhaseValidator` verifica alvos, referências, valores temporais, condições e ciclos de dependência. `ManualPhaseSession` executa cenário e objetivos sem cérebro/população, com snapshot/restart.
- Não foi identificado gap no núcleo/runtime nesta auditoria. O editor visual de nós e o painel Android de inspeção/edição do grafo continuam explicitamente pendentes; o formato canônico permanece JSON no documento de fase.
- Documentação atualizada. Nenhum teste/build executado, conforme a instrução atual.
- Próximo: auditoria da Fase 9 (ambiente de referência, controlador manual/aleatório, limites de episódio, eventos e registros).

## Fase 8: sistema de objetivos, eventos e lógica de fases

### Objetivo
Permitir desafios compostos, definidos no editor.

- [~] Criar painel de objetivos da fase.
- [~] Implementar objetivo de alcançar um local.
- [~] Implementar objetivo de coletar item.
- [~] Implementar objetivo de ativar mecanismo.
- [~] Implementar objetivo de sobreviver por determinado período.
- [~] Implementar objetivo de eliminar ou evitar entidade.
- [~] Implementar objetivo de transportar objeto.
- [~] Implementar pré-condições e pós-condições.
- [~] Implementar sequência de objetivos.
- [~] Implementar objetivos simultâneos.
- [~] Implementar condições alternativas (A ou B).
- [~] Implementar dependências entre objetivos.
- [~] Implementar gatilhos por colisão, proximidade, tempo e estado.
- [~] Implementar eventos de vitória, falha, morte e reinício.
- [~] Implementar validação de objetivos impossíveis ou incompletos.
- [~] Criar painel de inspeção da lógica da fase.
- [~] Permitir testar a lógica sem executar uma população neural.

**Entrega:** editor capaz de descrever fases com múltiplas condições e etapas.

**Estado:** grafo de objetivos, runtime, validação e teste manual sem população neural implementados. A validação direcionada desta revisão passou (**135 testes**), cobrindo tipos de objetivos, condições, dependências, eventos e integração da sessão manual. O painel atual edita JSON estruturado; editor visual de nós, inspeção visual completa do grafo e validação Android/aparelho permanecem pendentes.

## CP-093: limite temporal explícito por episódio (2026-12-04)

- SimulationConfig.max_duration_seconds adiciona limite opcional, positivo e finito de duração simulada, independente do limite de passos.
- EpisodeRunner encerra com timeout/time_limit quando os ticks acumulados atingem a duração configurada; o limite de passos permanece ativo e distinto.
- O evento episode.timeout registra motivo, tempo simulado, limite temporal e limite de passos. O recorder também guarda a configuração temporal.
- Compatibilidade: None mantém o comportamento legado limitado por passos; a duração continua determinística por world.tick * fixed_delta_seconds.
- Foram escritos testes para timeout temporal, continuidade do limite de passos e rejeição de valores inválidos. Não executados conforme instrução atual.
- Próximo: continuar a auditoria da Fase 9 para controle manual, reinício e integridade dos registros de episódio.
## CP-094: persistência da trajetória no registro do episódio (2026-12-04)

- EpisodeRecorder passa a persistir a posição inicial (tick 0) e uma amostra por tick, associadas ao individual_id.
- O JSON do episódio agora contém trajectory, além de eventos, observações, ações, traces e estados inicial/final.
- Coordenadas e identificadores são validados na entrada; o campo é aditivo e mantém compatibilidade de leitura dos registros existentes.
- Teste de regressão escrito para posição inicial e amostra por tick; não executado conforme instrução atual.
- Próximo: concluir a auditoria da Fase 9 e avançar para sensores (Fase 10).
## CP-095: auditoria do ambiente de referência (2026-12-04)

- Confirmados mapas introdutórios simples/alternativos, mapa de exploração e retorno e mapa composto de interações.
- Confirmado carregamento com indivíduo sem cérebro, sessão manual por movimento explícito, controlador aleatório com seed própria e execução headless pelo EpisodeRunner.
- Confirmados limites por passos e duração simulada, resultados de sucesso/falha/timeout, reinício por recriação limpa do runner e registro de eventos, observações, ações, traces, estados e trajetória persistida.
- A interface manual por toque continua na Fase 24; os mapas compostos são referências declarativas, não evidência de aprendizagem do agente.
- Fase 9 implementada no núcleo. Testes/build não executados nesta missão; pendentes para validação final.
- Próximo submódulo: auditoria da Fase 10, sensores e contrato de observação.
## Fase 9: primeiro jogo de referência e ambiente de treinamento

### Objetivo
Construir o primeiro desafio simples e verificável.

- [~] Criar fase de percurso e chegada.
- [~] Configurar o círculo no ponto inicial.
- [~] Configurar chegada em local conhecido pelo editor, mas não entregue como rota ao indivíduo.
- [~] Implementar observações básicas do ambiente.
- [~] Definir ações iniciais possíveis: movimentar, frear ou outras ações mínimas justificadas.
- [~] Definir limites de tempo e passos por episódio.
- [~] Implementar sucesso, falha e morte.
- [~] Implementar reinício de episódio.
- [~] Criar mapas simples alternativos.
- [~] Permitir executar a fase manualmente com controle de teste.
- [~] Permitir executar a fase com um controlador aleatório de referência.
- [~] Registrar trajetórias e eventos.

**Entrega:** primeiro ambiente que pode ser testado antes de conectar o cérebro neural.

**Estado:** mapas de referência, carregamento com indivíduo sem cérebro, controle manual, controlador aleatório, execução headless, limites de passos e duração, reinício e gravação de trajetória/eventos implementados. A validação direcionada desta revisão passou (**170 testes e 5 subtests**), cobrindo o ambiente e o replay. A interface manual por toque, validação visual/aparelho e evidência de aprendizagem A→B permanecem pendentes.

## CP-096: percepção configurável das bordas do mundo (2026-12-04)

- Auditoria confirmou que os raios já percebiam colisores/zonas próximos, mas não as bordas externas do mundo: WorldBounds pertence ao PhysicsSystem e não faz parte do WorldPort.
- Adicionado WorldBoundarySensor opcional com quatro distâncias normalizadas (esquerda, superior, direita, inferior), calculadas com os limites reais da fase injetados pelo PhaseLoader.
- A ativação ocorre pela metadata agent_sensors; a suite padrão permanece com 26 entradas para preservar compatibilidade dos cérebros já existentes.
- Testes de integração e validação do sensor foram escritos, não executados. Visualização Android dos sensores continua no escopo da Fase 24.
- Próximo: auditar normalização, máscara de observação e registro exato das entradas entregues ao cérebro.
## CP-098: auditoria do contrato sensorial e observações (2026-12-04)

- Confirmado contrato Sensor/SensorDescriptor, suite de dimensão estável e rejeição de valores não finitos.
- Suite padrão do círculo: 26 entradas (estado próprio, 8 raios com distância/categoria, contato, vetor de chegada limitado por alcance e proximidade de entidades configuradas).
- Configuração declarativa permite incluir/excluir sensores; WorldBoundarySensor adiciona percepção opcional das quatro bordas sem alterar o vetor legado.
- RaySensor.trace é fonte única da geometria usada pela leitura; GoalVectorSensor e ProximitySensor expõem nearest_target para depuração futura.
- ObservationMask aplica índices visíveis/dropout determinístico por seed/tick/indivíduo; EpisodeRunner registra exatamente o vetor entregue na decisão, após máscara/codec e expansões habilitadas.
- Único item ainda não implementado nesta fase é o overlay visual Android, explicitamente atribuído à Fase 24. Testes/build não executados nesta missão.
- Próximo submódulo: auditoria da Fase 11, cérebro neural autoral e contrato de propagação.
## Fase 10: sensores e interface de percepção

### Objetivo
Definir como o indivíduo percebe o mundo, sem entregar a solução pronta.

- [~] Definir contrato de observação independente do corpo.
- [~] Implementar percepção de limites e colisões próximas.
- [~] Implementar sensores direcionais ou raios de percepção.
- [~] Implementar percepção de obstáculos.
- [~] Implementar percepção de objetivo conforme regras do experimento.
- [~] Implementar percepção de entidades e objetos.
- [~] Definir alcance, ângulo, resolução e ruído dos sensores.
- [~] Normalizar valores de entrada.
- [~] Distinguir informação observável de informação interna do motor.
- [~] Permitir ativar/desativar sensores por configuração do indivíduo.
- [~] Criar visualização dos sensores no modo de depuração. F19-I (2026-12-05, escrito, não executado): `EpisodeRunner.sensor_layout()` grava `metadata.sensor_layout` (nome e tamanho por bloco) ao final do episódio; `experiments.observations` devolve `sensor_layout` com `start` por bloco (ou `null` em registros antigos ou se a soma não fechar com o vetor); `IndividualInspector` mostra o último tick por sensor. Não cobre o playtest manual (agente sem `SensorSuite`) nem desenho dos raios/alcances no mapa.
- [~] Registrar exatamente quais observações foram entregues ao cérebro.

**Entrega:** conjunto de sensores configurável e documentado para o círculo inicial.

**Estado:** suite padrão de 26 valores implementada com estado próprio, raios, contato, chegada e proximidade; dimensões e descriptors estáveis. `RaySensor.trace` é a única fonte da geometria dos raios, usada também por `read`, e `nearest_target` expõe o alvo escolhido, para a futura visualização de depuração. A validação direcionada desta revisão passou (**156 testes e 5 subtests**), cobrindo sensores, máscaras, layout e integração com episódios/memória. Overlay visual, desenho de raios/alcances, playtest manual sem `SensorSuite` e validação Android/aparelho permanecem pendentes.

## CP-099: cobertura de ciclo de vida do cérebro neural (2026-12-04)

- Auditoria confirmou MLP feedforward autoral, ativações tanh/relu/sigmoid/linear, inicialização Xavier com seed, traços de propagação, clone, vetor plano de parâmetros, atualização de parâmetros, serialização e inspector.
- FileBrainRepository salva por escrita atômica e restaura rede versionada.
- Criada suíte dedicada para seed determinística, independência de clone, round-trip serializado, persistência em arquivo e inspeção de pesos/biases/ativações.
- Os testes foram escritos, não executados. A estratégia de aprendizagem permanece evolução de parâmetros, implementada na Fase 14; não há backpropagation nem recorrência nesta arquitetura.
- Próximo: auditoria da Fase 12, conexão cérebro-indivíduo e aprendizado individual.
## Fase 11: cérebro neural autoral

### Objetivo
Implementar o mecanismo neural do projeto sem delegar o cérebro a uma biblioteca pronta.

- [~] Definir estrutura inicial da rede.
- [~] Definir entradas e saídas.
- [~] Implementar neurônios.
- [~] Implementar conexões e pesos.
- [~] Implementar funções de ativação.
- [~] Implementar propagação de sinais.
- [x] Implementar estado interno, se necessário. (Decisão inicial: MLP feedforward sem recorrência.)
- [~] Definir como o cérebro converte saídas em ações.
- [~] Escolher e documentar o primeiro mecanismo de aprendizado.
- [~] Implementar o mecanismo matemático escolhido. (evolução de pesos: `ParameterMutation`, Fase 14)
- [~] Implementar atualização dos parâmetros. (`load_flat_parameters` + mutação/reprodução, sem gradiente por decisão registrada)
- [~] Implementar inicialização aleatória controlada.
- [~] Implementar cópia, serialização e restauração da rede.
- [~] Criar inspeção de neurônios, conexões, pesos e ativações.
- [~] Criar experimentos pequenos para validar cálculos. (`tests/test_neural_reference_calculations.py`, cálculos manuais; não executado)
- [~] Comparar resultados com cálculos de referência independentes. (referência matricial independente nos mesmos testes; não executado)
- [~] Documentar limitações da primeira arquitetura.

**Entrega:** cérebro próprio que recebe observações e produz ações, com parâmetros persistíveis.

**Estado:** MLP autoral, propagação, ativações, Xavier, cópia, persistência e inspeção implementados. A atualização evolutiva dos parâmetros é feita por `ParameterMutation`/reprodução (Fase 14). Foram escritos experimentos numéricos com resultados calculados à mão e comparação com referência independente (`tests/test_neural_reference_calculations.py`), ainda não executados; validação final pendente.

## CP-100: auditoria da Fase 12 (2026-12-04)

- Auditoria confirmou o ciclo observar/decidir/agir/consequência, gravação de experiência, score e métricas separados, snapshots individuais e persistência do cérebro.
- Identificados produtores automáticos de descoberta para célula nova, item, porta, entidade, objetivo e solução da fase.
- `report_wrong_path()` não possui chamadores identificados; colisões não são promovidas a erro semântico.
- `EpisodeComparison` existe, mas o fluxo do laboratório para selecionar e apresentar comparação antes/depois ainda não está integrado. Visualização individual pertence à Fase 24.
- Nenhum teste, build, benchmark ou experimento executado. Auditoria: [AUDIT_PHASE12_INDIVIDUAL_LEARNING_2026-12-04.md](AUDITS.md).
- Próximo: auditoria da Fase 13, população e execução paralela.

## Fase 12: indivíduo neural e aprendizado individual

### Objetivo
Conectar um cérebro a um corpo e permitir que um indivíduo aprenda por experiência.

- [~] Implementar ciclo observar, decidir, agir e receber consequência.
- [~] Conectar observações dos sensores às entradas neurais.
- [~] Conectar saídas neurais às ações do indivíduo.
- [~] Implementar episódio individual.
- [~] Registrar estado inicial e final.
- [~] Registrar ações, observações, colisões e resultados.
- [~] Implementar recompensa e pontuação inicial definidas.
- [~] Distinguir descoberta nova, reutilização, erro e morte.
- [~] Separar pontuação de descoberta das métricas de conclusão e eficiência.
- [~] Medir sucesso, tempo, passos, erros e mortes.
- [~] Permitir repetir episódios com a mesma fase e semente.
- [~] Comparar o indivíduo antes e depois do aprendizado.
- [~] Salvar e carregar o estado do indivíduo.
- [~] Criar visualização de uma execução individual. F19-K (2026-12-05, escrito, não executado): `lab/observability.trajectory` e `experiments.trajectory` (pontos x, y por tick, limites e resultado, com redução por passo fixo acima de `limit`); `IndividualInspector` desenha o caminho gravado com início e fim e o botão de replay já existente reexecuta o episódio. Limites: sem o mapa da fase ao fundo, sem reprodução animada e sem validação em aparelho.

**Entrega:** um círculo com cérebro próprio aprende e seus resultados podem ser analisados.

**Estado:** núcleo implementado: ciclo neural, episódios, observações/ações, recompensas incrementais, métricas independentes, experiência por transição, traces e snapshots/restauração. O episódio produz descobertas para novas células, coleta de itens, abertura de portas, ativação de entidades, conclusão de objetivos e solução da fase; a classificação contextual é delegada à memória. `report_wrong_path()` existe, mas a auditoria CP-100 não encontrou chamadores; erros continuam exigindo produtor semântico explícito, sem inferência por colisão. `EpisodeComparison` compara score, conclusão, passos e distância, porém falta o fluxo de seleção/apresentação no laboratório. A visualização individual permanece na Fase 24. Fase parcial até integração do laboratório e validação final.

## CP-101: auditoria da Fase 13 e população padrão A→B (2026-12-04)

- Auditoria confirmou fábrica, IDs/seeds distintos, mundos e cérebros isolados, runner lockstep, lote headless, threads opcionais, execução cooperativa em duas fases, estados e limites de recursos.
- Corrigida divergência: o executor A→B usava 5 indivíduos por padrão embora a referência da fábrica e do Roadmap seja 10. Agora o padrão e a ajuda da CLI indicam 10; tamanho explícito continua permitido.
- Visualização simultânea e acompanhamento visual pertencem à Fase 24. Threads não são declaradas mais rápidas sem benchmark.
- Nenhum teste, build, benchmark ou experimento executado. Auditoria: [AUDIT_PHASE13_POPULATION_2026-12-04.md](AUDITS.md).
- Próximo: auditoria da Fase 14, avaliação, seleção e evolução.

## Fase 13: população e execução paralela

### Objetivo
Fazer vários indivíduos enfrentarem o mesmo desafio sob condições comparáveis.

- [~] Implementar população configurável.
- [~] Começar com população de referência de 10 indivíduos.
- [~] Criar cérebro independente para cada indivíduo.
- [~] Definir sementes e condições comparáveis entre indivíduos.
- [~] Executar indivíduos simultaneamente na visualização. Verificado em 2026-12-05 (F19-H): `ui/LiveScreen.kt` desenha todos os indivíduos da geração no mesmo mapa, com cor por indivíduo, trilhas e chat; Kotlin sem validação em aparelho, desempenho com população grande não medido.
- [~] Permitir executar simulações em lote sem renderização.
- [~] Implementar isolamento de estado entre indivíduos.
- [~] Registrar identidade, linhagem e histórico individual.
- [~] Exibir indivíduos ativos, concluídos, mortos e eliminados.
- [~] Permitir acompanhar um indivíduo selecionado.
- [~] Implementar limites de recursos e encerramento seguro de episódios.

**Entrega:** população observável, configurável e executável em lote.

**Estado:** fábrica de população com dez indivíduos por padrão, cérebros independentes e seeds determinísticas; mundos/episódios isolados; runner lockstep, lote headless e opção de threads; identidade, geração, pais e histórico. CP-101 alinhou também o executor A→B para iniciar com dez indivíduos ativos por padrão. A eliminação já possui estado de domínio, mas o mecanismo de seleção pertence à Fase 14. Checkpoints de gerações pertencem à Fase 14; visualização simultânea/seleção visual ficam na Fase 24. Validação final permanece pendente.

## CP-102: auditoria da Fase 14 e correções de avaliação/checkpoint (2026-12-04)

- Confirmados ranking, seleção, elitismo, mutação de parâmetros/topologia, diversidade, estagnação, genealogia, relatórios e checkpoints atômicos com SHA-256.
- Corrigida a sobrescrita de execuções repetidas da mesma fase em `evaluate_generalization`; agora todas as repetições entram na taxa de sucesso e na média, com contagens explícitas por fase.
- Corrigido o checkpoint para persistir `SimulationConfig.max_duration_seconds`; arquivos antigos sem o campo permanecem compatíveis.
- Removida chave duplicada `hard_memory_limit_bytes` dos metadados do coordenador.
- Testes de regressão adicionados, não executados. Nenhum build, benchmark ou experimento executado.
- Auditoria: [AUDIT_PHASE14_EVOLUTION_2026-12-04.md](AUDITS.md).
- Próximo: auditoria da Fase 15, memória individual e memória coletiva.

## Fase 14: avaliação, seleção e evolução

### Objetivo
Criar o ciclo de gerações e permitir que a população evolua.

- [~] Definir métricas de avaliação.
- [~] Preservar pontuação de descobertas conforme regra definida.
- [~] Medir conclusão, eficiência, sobrevivência e generalização separadamente.
- [~] Definir critério de aptidão sem apagar descobertas de indivíduos mal pontuados.
- [~] Implementar seleção de progenitores.
- [~] Implementar preservação de elites, se aprovada.
- [~] Implementar mutação de parâmetros.
- [~] Definir se haverá cruzamento de parâmetros e em que condições.
- [~] Implementar geração seguinte.
- [~] Preservar diversidade populacional.
- [~] Detectar estagnação.
- [~] Registrar árvore genealógica.
- [~] Salvar checkpoints de gerações.
- [~] Permitir retomar uma simulação.
- [~] Comparar desempenho entre gerações.
- [~] Criar relatórios de evolução.

**Entrega:** ciclo completo de gerações com seleção, reprodução, mutação e histórico.

**Estado:** avaliação/ranking, métricas separadas, seleção, elitismo configurável, mutação determinística, reprodução, diversidade, detecção de estagnação, genealogia, relatórios e checkpoints estão escritos e conectados pelo `EvolutionCoordinator`. A reprodução usa seleção farthest-first para formar um conjunto de até quatro progenitores geneticamente diversos entre os sobreviventes. O cruzamento foi deliberadamente desativado na primeira versão e essa configuração é registrada. CP-102 corrigiu a agregação de múltiplas execuções por fase na análise de generalização e a persistência de `max_duration_seconds` nos checkpoints; checkpoints antigos continuam usando `None`. Checkpoints são gravados antes da execução e na fronteira da próxima geração; restauram população, linhagem, histórico, estagnação e parâmetros de seleção, mutação e diversidade. Validação final e evidência comportamental permanecem pendentes.

## CP-103: auditoria da Fase 15 e integridade da memória (2026-12-04)

- Confirmados bancos episódicos privados, herança por referência, snapshot do pai vivo, consolidação idempotente, recuperação após interrupção, validação contextual por duas fontes, +2 à primeira evidência e filtragem de conteúdo privado nas consultas.
- Corrigida importação que aceitava status `validated` sem duas fontes independentes ou sem state/action/consequence próprios.
- Corrigido merge de candidatos de bancos distintos: após importar evidências, o estado é recalculado, com validação e reivindicação única de +2 para a primeira evidência.
- Corrigida promoção de candidato com payload inicial incompleto: payload passa a usar a primeira evidência independente completa.
- Documentada a arquitetura 2+X e o banco auxiliar isolado por experimento; chat mantém TTL de duas rodadas, leitura contínua e arquivamento antes da expiração.
- Testes de regressão adicionados, não executados. Nenhum build, benchmark ou experimento executado.
- Auditoria: [AUDIT_PHASE15_MEMORY_2026-12-04.md](AUDITS.md).
- Próximo: auditoria da Fase 16, curriculum e generalização.

## Fase 15: memória individual e memória coletiva

### Objetivo
Garantir que conhecimento útil não desapareça com o indivíduo que o descobriu.

- [~] Definir diferença entre memória episódica individual e conhecimento coletivo.
- [~] Definir estrutura de uma descoberta: contexto, estado, ação, consequência e validade.
- [~] Definir como identificar novidade e duplicatas.
- [~] Definir critérios de utilidade e validação.
- [~] Registrar descoberta mesmo se o autor tiver pontuação negativa.
- [~] Registrar descoberta mesmo se o autor morrer ou for eliminado.
- [~] Preservar origem, geração e episódio da descoberta.
- [~] Implementar banco persistente.
- [~] Implementar busca por contexto.
- [~] Implementar mecanismo de consulta da memória coletiva.
- [~] Definir quando o conhecimento fica disponível: durante a geração ou entre gerações.
- [~] Definir se o compartilhamento será de fatos, experiências, rotas ou parâmetros neurais.
- [~] Registrar confiança, validações e refutações sem apagar o histórico.
- [~] Evitar que uma descoberta válida em um mapa seja aplicada cegamente em outro.
- [~] Permitir inspeção manual do acervo coletivo.
- [~] Criar exportação e importação do conhecimento.

**Entrega:** biblioteca de descobertas persistente, contextual e independente da vida dos indivíduos.

**Estado:** memória episódica individual em SQLite, memória coletiva contextual em SQLite, evidências com origem/geração/episódio/tick, deduplicação por fase/revisão/contexto, estados de validação/refutação/disputa, busca contextual e importação/exportação JSON estão implementados. CP-103 endureceu a importação: status `validated` exige duas fontes distintas e evidência própria completa; a importação de dois candidatos agora combina evidências, recalcula a validação e cria uma única recompensa para a primeira evidência. A promoção também reconstrói payload incompleto a partir da primeira evidência independente. `EpisodeRunner` pode consultar o histórico episódico do próprio indivíduo, delegar a classificação à memória coletiva, despachar eventos explícitos sem perder pontuação e consultar apenas fatos validados no mesmo contexto; `EvolutionCoordinator` integra a classificação e persiste cada episódio imediatamente ao seu término, sem aguardar o restante da população. Conclusões de objetivos e da fase, coletas bem-sucedidas (`item.collected`), abertura de portas (`door.opened`) e ativação de entidades (`entity.activated`) pelo agente já são produtores automáticos de descobertas; cada interação registra estado, ação e consequência e passa pela classificação contextual da memória coletiva. Outros produtores semânticos ainda precisam ser ligados às entidades/regras do mundo. A consulta coletiva é somente de fatos e evidências contextualizados: `query_for_agent()` filtra estados/observações brutas, ações, vetores, coordenadas, posições, direções e rotas antes de entregar o conteúdo ao agente. O replay de ações coletivas foi desativado; a memória coletiva não escolhe nem executa comandos em nome do cérebro. O replay episódico, quando habilitado, consulta exclusivamente episódios do próprio indivíduo, mesmo ao restaurar configurações antigas que marcavam memória episódica como compartilhada. Transições próprias só podem ser reutilizadas quando vierem de episódios bem-sucedidos, com recompensa não negativa e contexto idêntico; tentativas malsucedidas continuam preservadas, mas não são reproduzidas. Quando a validação ocorre depois da seleção, o histórico é corrigido, mas a seleção passada não é refeita. A validação semântica continua explícita no produtor/revisor, não inferida pelo banco. Descobertas novas já validadas recebem +2; candidatos promovidos tardiamente geram reivindicação idempotente atribuída à primeira evidência, aplicada antes da avaliação/seleção quando ainda na geração. Após a seleção, o histórico é ajustado sem refazer a seleção passada. O Observatório espacial também pode ler o banco episódico `individual_episodes` em modo somente leitura e exibir cada vida com filtros por indivíduo/geração/episódio e linha do tempo completa de observações, ações, eventos, traces neurais, métricas, resultado e estados inicial/final. O registro original é persistido no término de cada episódio pelo `EpisodeMemoryRepository`; o HTML não injeta esse histórico nos agentes. A implementação e a cobertura de regressão foram escritas, mas os testes permanecem reservados à validação final. Validação final permanece pendente.

## CP-104: auditoria da Fase 16 e correções de curriculum (2026-12-04)

- Corrigida a perda de `skills`, `cohort` e metadados de transferência ao gerar variantes: a proveniência agora é mesclada.
- Corrigida a retenção: a agenda distingue demonstrador e descendente avaliado, usa o grafo completo de genealogia, associa apenas habilidades vencidas ao descendente correto e evita repetir uma demonstração já avaliada.
- Corrigido o checkpoint curricular final para persistir scheduler, ledger, retenção, transferência, coortes e fase efetiva após a última geração.
- Corrigido o split para rejeitar um mesmo `phase_id` ligado a fontes diferentes e duplicatas de fase/revisão.
- Flags serializadas de retenção/transferência agora exigem booleanos reais; identidade e geração são validadas.
- Testes de regressão adicionados, não executados. Nenhum build, benchmark ou experimento executado.
- Auditoria: [AUDIT_PHASE16_CURRICULUM_2026-12-04.md](AUDITS.md).
- Próximo: auditoria da Fase 17, desafios avançados e interações.

## Fase 16: curriculum e generalização

### Objetivo
Ensinar habilidades progressivamente sem transformar o sistema em memorizador de um único mapa.

- [~] Criar variações determinísticas de posição da chegada.
- [~] Criar variações determinísticas da geometria de obstáculos e elementos do mapa.
- [~] Introduzir variações de corredor por reposicionamento determinístico de obstáculos.
- [~] Gerar layouts inéditos de avaliação por reorganização determinística de obstáculos, preservando corredor direto livre.
- [~] Implementar scheduler de progressão gradual por taxa de sucesso em janela, com avanço/regressão configuráveis e estado serializável.
- [~] Integrar scheduler ao orquestrador evolutivo, trocando fases entre gerações e preservando os cérebros.
- [~] Reintroduzir fases antigas após novos aprendizados por agenda de retenção determinística.
- [~] Medir retenção de habilidades por objetivos explícitos após intervalo configurável.
- [~] Medir transferência entre fases usando evidência-fonte e objetivos-alvo explícitos.
- [~] Detectar dependência excessiva de mapas decorados comparando coortes de treino, avaliação e mapas inéditos.
- [~] Criar conjuntos separados de treino e avaliação, agrupando variantes pela fase-fonte para evitar vazamento.
- [~] Registrar quais habilidades foram demonstradas e em quais condições, usando objetivos explicitamente associados a cada habilidade.

**Estado:** `PhaseVariationGenerator`, `AlternativeRouteGenerator`, `NovelPhaseGenerator`, `PhaseDatasetSplitter` e `DifficultyScheduler` possuem implementação. `CurriculumTrainingOrchestrator` conecta o scheduler ao ciclo evolutivo: agrega sucesso por geração, solicita a próxima fase ao provedor, recria episódios e preserva os parâmetros neurais entre fases; estado, ledger de habilidades, retenção, transferência e coortes acompanham os metadados e checkpoints, inclusive no encerramento final. CP-104 preserva metadados de habilidades/coortes nas variações, atribui retenção aos descendentes atuais do demonstrador por meio da genealogia, evita cruzar habilidades entre membros, corrige o checkpoint curricular final e rejeita identidades duplicadas/inconsistentes no split. A configuração/curadoria dos metadados ainda depende das fases fornecidas; navegabilidade física e eficácia empírica permanecem sem validação.

**Entrega:** agentes que demonstram aprendizado transferível em mapas variados.

## CP-105: auditoria da Fase 17 e contrato de armadilha temporizada (2026-12-04)

- Confirmados loader/runtime de armadilhas, saúde, inventário, chaves/portas, teletransportadores, rotas, inimigos, CarrySystem, regras e grafo de objetivos.
- Confirmado contrato documentado: armadilhas de contato/proximidade rearmam após a zona esvaziar; armadilhas temporizadas são de disparo único nesta versão. Teste de regressão adicionado para impedir mudança acidental dessa semântica.
- Lacunas preservadas: interações manuais ainda dependem de regras; perseguição sem oclusão; patrulha/guarda cinemáticas; sem combate; mapas compostos e navegação ainda não executados.
- Nenhum teste, build, benchmark ou experimento executado. Auditoria: [AUDIT_PHASE17_ADVANCED_CHALLENGES_2026-12-04.md](AUDITS.md).
- Próximo: auditoria da Fase 18, editor avançado e experiência de criação.

## Fase 17: desafios avançados e interações

### Objetivo
Expandir a linguagem de desafios do editor e as capacidades exigidas do indivíduo.

- [~] Adicionar armadilhas com regras de contato, proximidade e temporização, dano e vida do indivíduo.
- [~] Adicionar obstáculos móveis com patrulha por rota.
- [~] Adicionar caminhos cíclicos que retornam ao primeiro ponto da rota.
- [~] Adicionar teletransportes seguros e perigosos, com cooldown e rearmamento.
- [~] Adicionar inimigos com patrulha e perseguição.
- [~] Adicionar inimigos com estados de cenário, guarda e objetivos.
- [~] Implementar interação com itens e inventário de chaves.
- [~] Implementar pegar, carregar, soltar e arrastar objetos por CarrySystem e regras.
- [~] Implementar empurrar objetos móveis com limite de impulso e proximidade.
- [~] Implementar portas condicionais ligadas a chaves e inventário.
- [~] Implementar enigmas simples com chave/porta e regras.
- [~] Implementar enigmas compostos com ObjectiveGraph, grupos e dependências.
- [~] Implementar neutralização de inimigos por regras de cenário.
- [~] Implementar transporte de objetos com soltura automática ao atingir destino.
- [~] Criar cenários de referência com objetivos distantes que exigem exploração e retorno.
- [~] Criar desafios com múltiplas etapas e dependências por grafo de objetivos.
- [~] Verificar que habilidades antigas continuam funcionando em fases combinadas na validação final. F17-A (2026-12-05): `tests/test_combined_skills_regression.py` conduz um agente roteirizado pela fase composta de referência e confirma as quatro habilidades declaradas (`key-and-door`, `enemy-neutralization`, `object-transport`, `compound-planning`), a entrega com soltura da caixa e o determinismo. Prova que o runtime permite cada habilidade combinada, não que um indivíduo a aprendeu.

**Estado:** CP-105 auditou o runtime e confirmou saúde/inventário persistíveis; armadilhas contact/proximity/timed (as temporizadas são deliberadamente de disparo único nesta versão); teletransportadores seguros/perigosos com cooldown/rearmamento; rotas cíclicas; inimigos patrol/pursue/guard; caixas carregáveis/empurráveis; regras de pickup/drop/push/neutralize; portas condicionais por chave; e ObjectiveGraph com dependências, grupos e detecção de ciclos. Foi adicionado teste de contrato para o ciclo de vida das armadilhas temporizadas, ainda não executado. Limites: interações manuais dependem de regras/coleta automática, perseguição não tem oclusão por paredes, patrulha/guarda são cinemáticas e não há sistema de combate. Mapas de referência para exploração/retorno e enigma composto existem, mas não foram executados; a validação combinada de habilidades antigas e navegabilidade física permanece pendente. Auditoria: [AUDIT_PHASE17_ADVANCED_CHALLENGES_2026-12-04.md](AUDITS.md).

**Entrega:** biblioteca de desafios que exige navegação, exploração, interação e planejamento.

## CP-106: hierarquia de entidades no editor Android (2026-12-04)

- Adicionada lista horizontal de blocos/entidades com seleção direta.
- Selecionar um item sincroniza seleção do canvas e carrega as propriedades do bloco no inspetor; itens ocultos/bloqueados permanecem indisponíveis.
- Adicionado contrato em `tests/test_android_ui_contract.py`, ainda não executado. Nenhum build ou validação em aparelho.
- Próximo: alinhamento/distribuição e operações de grupo.

## CP-107: alinhamento e distribuição de blocos (2026-12-04)

- `EditorDraft` agora alinha por esquerda/centro X/direita/topo/centro Y/base e distribui uniformemente na horizontal/vertical.
- As operações usam bounds físicos incluindo rotação e offsets; recusam colisões, saída da grade e cobertura de A/B sem alterar o rascunho.
- UI mostra os comandos em seleção múltipla; distribuição exige três ou mais itens.
- Corrigido argumento nomeado duplicado `targetEntityId` na atualização do bloco.
- Testes JUnit e contratos Python adicionados, não executados. Nenhum build ou teste físico.
- Auditoria: [AUDIT_PHASE18_ALIGNMENT_DISTRIBUTION_2026-12-04.md](AUDITS.md).
- Próximo: grupos persistentes e prefabs/modelos reutilizáveis.

## CP-108/109: grupos persistentes e rotação de grupos (2026-12-04)

- Adicionado `group_id` opcional a `GridBlock`; Android e `grid_phase.py` preservam a identidade no rascunho canônico e em `PhaseEntity.group_id`.
- Agrupar/desagrupar e seleção de grupo como unidade; duplicação de grupos cria IDs novos sem fundir cópias ao original.
- Rotação em grupo de 90° ao redor do centro comum, com validação de colisões, limites, camadas e A/B.
- Testes JUnit/Python e contratos adicionados, não executados. Nenhum build/teste físico.
- Auditoria: [AUDIT_PHASE18_GROUPS_2026-12-04.md](AUDITS.md).
- Próximo: biblioteca de prefabs/modelos reutilizáveis.

## CP-110: biblioteca de prefabs reutilizáveis (2026-12-04)

- Criado `FilePrefabRepository` em `prefabs/` com schema 1 e IDs seguros; operações `prefabs.list/get/save/delete` expostas pelo `CoreService`.
- Android permite salvar seleção, listar modelos, inserir por toque na âncora e excluir com confirmação.
- Geometria validada pelo serviço; grupos e pares de teletransportadores recebem IDs independentes ao inserir. Vínculos externos/incompletos são recusados.
- Backup e NLGBundle já incluem `prefabs/`.
- Testes Python/JUnit e contrato Android adicionados, não executados; sem build ou validação em aparelho.
- Auditoria: [AUDIT_PHASE18_PREFABS_2026-12-04.md](AUDITS.md).
- Próximo: desenho dedicado de caminhos/paredes e edição visual de sensores/áreas de percepção.

## CP-111: desenho contínuo de caminhos (2026-12-04)

- `EditorDraft.addPathSegment()` cria segmento entre centros de células, com ângulo, comprimento e offsets calculados; suporta diagonais.
- Ferramenta Caminho: toque cria segmento curto, arraste desenha entre células; espessura configurável. Ferramenta Parede já cria retângulos por arraste.
- Validação de camada, espessura, limites físicos, A/B e colisões.
- Testes JUnit e contrato Python adicionados, não executados. Sem build.
- Auditoria: [AUDIT_PHASE18_PATH_DRAWING_2026-12-04.md](AUDITS.md).
- Próximo: edição visual de rotas de patrulha.

## CP-112: edição visual de rotas de patrulha (2026-12-04)

- Adicionado modo contextual para obstáculo móvel/inimigo: pontos por toque, prévia em tempo real, desfazer último, limpar, cancelar e aplicar.
- O commit da rota passa por `EditorDraft.updateBlock()` e mantém validação de pontos distintos/limites.
- Testes JUnit e contrato Python adicionados, não executados. Sem build.
- Auditoria: [AUDIT_PHASE18_ROUTE_EDITOR_2026-12-04.md](AUDITS.md).
- Próximo: edição visual de sensores e áreas de percepção.

## CP-113: edição visual de sensores e percepção (2026-12-04)

- Inimigos oferecem modo Sensor visual: raio de detecção e cone FOV são desenhados no canvas.
- Arraste ajusta raio ou ângulo; aplicar salva `detection_range`/`fov_degrees`, cancelar descarta a prévia.
- Testes JUnit e contrato Python adicionados, não executados. Sem build.
- Auditoria: [AUDIT_PHASE18_SENSOR_EDITOR_2026-12-04.md](AUDITS.md).
- Próximo: editor visual de gatilhos e conexões entre eventos.

## CP-114: gatilhos visuais e conexões entre eventos (2026-12-04)

- Adicionados modelos e round-trip de regras no `EditorDraft`; inspetor permite criar/editar/remover regras por entidade.
- Condições: proximidade, posse de item e evento recebido. Ações: estado, emissão de evento, porta, ativação, coleta, soltar, empurrar e neutralizar.
- `grid_phase.py` propaga regras para todos os tipos de entidade. Canvas desenha conexões tracejadas entre eventos emitidos e recebidos, respeitando origem explícita.
- Testes JUnit/Python e contrato adicionados, não executados. Sem build.
- Limites: ação principal editável; ações adicionais são preservadas; grafo não é arrastável e não há análise de ciclos. Auditoria: [AUDIT_PHASE18_EVENT_RULE_EDITOR_2026-12-04.md](AUDITS.md).
- Próximo: ferramenta de teste da fase dentro do editor, com pausa, reinício e inspeção.

## CP-115: playtest manual dentro do editor (2026-12-04)

- `phases.test.start/move/step/restart/inspect/stop` criam e controlam sessão temporária a partir do rascunho atual.
- Núcleo usa PhaseLoader, ManualPhaseSession, física, cenário e objetivos.
- Android mostra grade/entidades, executar/pausar, +1 tick, reiniciar, D-pad discreto, inspeção de componentes/colisores e objetivos.
- Testes Python de API e contrato Android adicionados, não executados. Sem build.
- Limites: sessão volátil, sem joystick contínuo e sem edição de componentes durante runtime. Auditoria: [AUDIT_PHASE18_PLAYTEST_2026-12-04.md](AUDITS.md).
- Próximo: hierarquia em árvore, reorganização de camadas e referências após exclusão.

## CP-116: hierarquia, camadas e referências (2026-12-04)

- Lista de entidades agora é árvore expansível por grupo, com seleção de grupo em unidade.
- Camadas podem subir/descer; excluir camada move blocos para Principal e exige confirmação. Principal protegida.
- Excluir blocos remapeia referências válidas e marca alvos removidos com sentinelas; a hierarquia exibe alertas, incluindo pares de teletransportadores incompletos.
- Testes JUnit e contrato Python adicionados, não executados. Sem build.
- Limites: sem subgrupos aninhados e sem escolha de camada de destino. Auditoria: [AUDIT_PHASE18_HIERARCHY_LAYERS_2026-12-04.md](AUDITS.md).
- Próximo: ajuda contextual, documentação navegável e revisão final da Fase 18.

## Fase 18: editor avançado e experiência de criação

### Objetivo
Transformar o editor em uma ferramenta completa para construir, testar e organizar cenários.

- [~] Criar hierarquia/lista de entidades da fase (CP-106: lista sincronizada; CP-116: árvore expansível por grupos com seleção em unidade; subgrupos aninhados ainda pendentes).
- [~] Criar painel de camadas (camada ativa, visibilidade, bloqueio, criação, reordenação e exclusão com migração de blocos para Principal; escolha de destino e painel dedicado ainda pendentes).
- [~] Criar painel de propriedades contextual (inspetor por tipo de bloco existente; cobertura do catálogo completo e edição contextual avançada ainda pendentes).
- [~] Criar ferramenta de seleção, alinhamento e distribuição (CP-106/107: hierarquia selecionável, alinhamento por seis âncoras físicas e distribuição horizontal/vertical com validação de colisão/limites).
- [~] Criar grupos e prefabs/modelos reutilizáveis (CP-108/109: grupos persistentes por `group_id`, seleção em unidade, agrupar/desagrupar, duplicação com identidade independente e rotação; CP-110: biblioteca de prefabs do projeto com salvar/inserir/excluir).
- [~] Criar duplicação e rotação de grupos (CP-108/109: duplicação preserva composição com novos IDs de grupo; rotação em torno do centro comum com validação geométrica).
- [~] Criar ferramentas de desenho de caminhos e paredes (CP-111: segmento reto contínuo horizontal/vertical/diagonal por arraste, espessura configurável; paredes já aceitam retângulo por arraste).
- [~] Criar edição de rotas de patrulha visualmente (CP-112: adicionar pontos por toque, prévia no canvas, desfazer/limpar/cancelar/aplicar; arrastar/reordenar pontos e validação física pendentes).
- [~] Criar edição de sensores e áreas de percepção de entidades (CP-113: raio de detecção e cone FOV de inimigos com prévia/ajuste por arraste; outras entidades e oclusão ainda pendentes).
- [~] Criar edição visual de gatilhos e conexões entre eventos (CP-114: condições proximity/has_item/event, ações de cenário e conexões tracejadas por evento no canvas; grafo arrastável/ciclo ainda pendente).
- [~] Criar ferramenta de teste da fase dentro do editor (CP-115: sessão temporária baseada no rascunho atual).
- [~] Permitir pausar, reiniciar e inspecionar entidades durante o teste (CP-115: play/pause, +1 tick, reinício, controle discreto e inspeção de componentes/colisores).
- [~] Exibir erros de configuração e referências quebradas.
- [~] Criar templates de fases.
- [~] Criar miniaturas e metadados das fases.
- [~] Criar organização por projetos, pastas e categorias.
- [~] Criar importação/exportação de fases.
- [~] Criar compatibilidade entre versões do formato de fase por registry de migrações.
- [~] Criar documentação e ajuda contextual do editor. Verificado em 2026-12-05 (F19-H): botão Ajuda com texto por ferramenta (`editorToolHelp`, as 22 ferramentas) e orientações gerais (CP-117), guia em `docs/EDITOR.md` e teste de contrato em `tests/test_android_ui_contract.py`; a marcação `[ ]` estava desatualizada. Falta validar em aparelho.

**Estado:** CP-106 adicionou a hierarquia/lista plana de blocos, sincronizada com canvas e inspetor. CP-107 adicionou alinhamento por seis âncoras físicas e distribuição horizontal/vertical. CP-108/109 adicionaram grupos persistentes, seleção como unidade, agrupar/desagrupar, duplicação com IDs independentes e rotação de grupo. CP-110 adicionou biblioteca de prefabs de projeto com persistência em `prefabs/`, API de listar/obter/salvar/excluir e fluxo Android de salvar seleção/inserir por toque/excluir com confirmação. CP-111 adicionou desenho de caminhos retos contínuos por arraste, incluindo diagonais e espessura configurável; paredes já são desenhadas como retângulos por arraste. CP-112 adicionou edição visual de rotas de patrulha com pontos por toque e prévia no canvas. CP-113 adicionou edição visual do raio de detecção e cone FOV dos inimigos, com ajuste por arraste e prévia em tempo real. CP-114 adicionou construtor visual de regras (proximity/has_item/event e ações de cenário) e conexões tracejadas entre emissores/receptores no canvas. CP-115 adicionou playtest manual temporário a partir do rascunho, com execução/pausa, avanço de tick, reinício, deslocamento discreto e inspeção de entidades/objetivos. CP-116 adicionou árvore expansível por grupos, reordenação/exclusão de camadas e remapeamento/alerta de referências quebradas após exclusão de entidades. Testes JUnit/Python e contratos foram adicionados, não executados. Ainda faltam subgrupos aninhados, sensores de outras entidades/oclusão, grafo de eventos arrastável e análise de ciclos, joystick contínuo/inspeção editável em runtime e ajuda contextual. Auditorias: [AUDIT_PHASE18_EDITOR_2026-12-04.md](AUDITS.md), [AUDIT_PHASE18_ALIGNMENT_DISTRIBUTION_2026-12-04.md](AUDITS.md), [AUDIT_PHASE18_GROUPS_2026-12-04.md](AUDITS.md) e [AUDIT_PHASE18_PREFABS_2026-12-04.md](AUDITS.md) e [AUDIT_PHASE18_PATH_DRAWING_2026-12-04.md](AUDITS.md) e [AUDIT_PHASE18_ROUTE_EDITOR_2026-12-04.md](AUDITS.md) e [AUDIT_PHASE18_SENSOR_EDITOR_2026-12-04.md](AUDITS.md) e [AUDIT_PHASE18_EVENT_RULE_EDITOR_2026-12-04.md](AUDITS.md) e [AUDIT_PHASE18_PLAYTEST_2026-12-04.md](AUDITS.md) e [AUDIT_PHASE18_HIERARCHY_LAYERS_2026-12-04.md](AUDITS.md). Validação Android permanece pendente.

**Entrega:** editor completo o suficiente para criar e manter uma biblioteca de fases sem programação.

## Fase 19: laboratório, métricas e observabilidade

### Objetivo
Tornar o aprendizado compreensível, comparável, reproduzível e auditável.

- [~] Criar painel geral de experimentos.
- [~] Mostrar geração e população atual.
- [~] Mostrar score e métricas por indivíduo.
- [~] Mostrar taxa de conclusão.
- [~] Mostrar tempo e quantidade de ações.
- [~] Mostrar erros, colisões e mortes.
- [~] Mostrar descobertas novas e reutilizadas.
- [~] Mostrar trajetórias percorridas.
- [~] Mostrar sensores e observações (F19-A, 2026-12-05: `lab/observability.episode_observations` e `experiments.observations`, com janela de ticks; escrito, não executado; tela Android pendente na Fase 24).
- [~] Mostrar entradas, saídas e ativações neurais (F19-A: `neural_activity` e `experiments.neural_activity`, com resumo por camada; escrito, não executado; tela Android pendente).
- [~] Mostrar pesos e mudanças entre gerações (F19-A: `weight_changes`, `brain_diff` e `experiments.weight_changes`/`brain_diff`; escrito, não executado; tela Android pendente).
- [~] Mostrar memória coletiva e origem das descobertas (`ExperimentDashboard.discovery_origins` já existia; F19-A inclui as origens em `experiments.report`; sem consulta própria no serviço nem tela Android).
- [~] Permitir comparar experimentos com configurações diferentes. F19-B: `experiments.compare` no serviço; F19-G: `ui/ComparisonSection.kt` (séries sobrepostas e diferenças de configuração) e três testes JUnit; Kotlin escrito, sem build nem teste em aparelho.
- [~] Criar gráficos históricos de evolução. `LabScreen` já desenha pontuação, taxas, diversidade e descobertas por geração com `LineChart`, e F19-G sobrepõe experimentos; Kotlin sem build e sem validação visual em aparelho.
- [~] Permitir exportar relatórios e dados brutos (`export_json`/`export_raw_csv` já existiam no repositório; F19-A: `export_report` e `experiments.export_report` gravam em `exports/` do projeto; não executado).
- [~] Permitir reproduzir episódios por seed e revisão exata da fase (`EpisodeReplay` já existia; F19-A: `replay_spec` e `experiments.replay_spec` informam seed, fase, sha256 e se o registro é reproduzível; F19-B: `experiments.replay` e `run_replay` reexecutam o episódio com a fase carregada do repositório; não executado).
- [~] Registrar parâmetros, versão do código e versão do conhecimento (`ExperimentMetadataBuilder` já gravava; F19-A: `provenance` e `experiments.provenance` consultam o registro por experimento e por geração; não executado).

**Estado:** criado o pacote `lab` com repositório de experimentos, metadata reprodutível, gravação por geração, métricas individuais, trajetórias, registros brutos, traces neurais por tick, snapshots de pesos, deltas entre descendentes/progenitores, snapshots da memória coletiva, comparação, séries históricas, exportação JSON/CSV e replay por ações/seed/fingerprint da fase. O painel do laboratório será feito na interface Android (Fase 24). Os módulos estão escritos e integrados ao coordenador, mas não foram executados; todos os itens seguem parciais até a validação final.

**Entrega:** laboratório que explica o comportamento e a evolução da rede neural.

## Fase 20: novos corpos, sensores e capacidades

### Objetivo
Comprovar que a arquitetura modular permite trocar o corpo sem reconstruir os sistemas centrais.

- [~] Definir contrato descritivo de perfil corporal (BodyProfile) e assinatura sensório-motora.
- [~] Criar segundo corpo experimental retangular (RectangleVisual + RectangleCollider).
- [~] Criar colisor correspondente e integrá-lo à física com colisões retângulo-retângulo, retângulo-círculo e limites do mundo.
- [~] Definir ação específica por corpo: direção XY para círculo e direção diferencial (rodas esquerda/direita) para retângulo.
- [~] Definir sensores disponíveis por corpo; o retângulo inclui sensor de dimensões e suite própria de raios.
- [~] Definir como a rede recebe observações por vetores de dimensão declarada e estável.
- [~] Adaptar a topologia neural às dimensões de entrada/saída declaradas pelo indivíduo e registrar a interface no perfil da população.
- [~] Criar testes de compatibilidade entre corpo, colisor, sensores, cérebro, snapshots e física (escritos, ainda não executados).
- [~] Avaliação de robôs/humanoides/animais explicitamente adiada até que a validação final comprove estabilidade dos fundamentos; não ampliar os formatos durante a Fase 20.
- [~] Registrar evidências com perfil corporal de origem e avaliar compatibilidade de habilidades entre corpos por SkillTransferRegistry (sem copiar pesos automaticamente).

**Estado:** primeira integração retangular escrita: factory de corpo, perfil, ação diferencial, sensor de dimensões, seleção por metadata de fase, adaptação automática da entrada da MLP, persistência versionada compatível com snapshots circulares antigos, renderização já suportada e colisões mistas no motor. Testes de compatibilidade foram adicionados como código, mas não executados. SkillTransferRegistry agora avalia elegibilidade de navegação, prevenção de perigos e aproximação de itens a partir de evidências e perfis sensório-motores; transferência de pesos/políticas entre topologias permanece fora do escopo implementado. Novos tipos de corpo permanecem pendentes. A fase continua parcial.

**Entrega:** prova de que o sistema modular aceita novas formas físicas sem reescrever população, gerações e memória.

## Fase 21: robustez, desempenho e segurança dos dados

### Objetivo
Preparar o laboratório para experimentos longos e projetos de fases maiores.

- [~] Expor contadores da broad phase física (pares possíveis versus candidatos) e harness de benchmark para física/renderização; executar e comparar resultados somente na validação final.
- [~] Otimizar colisões com sweep-and-prune por AABB antes da narrow phase.
- [~] Adicionar orçamento configurável de passos de população, tempo de parede e workers; benchmark de execução em lote permanece pendente.
- [~] Implementar limites operacionais de tempo, passos, paralelismo, tamanho da população, entidades por mundo e teto de memória residente amostrado por tick. Limite rígido imposto pelo sistema operacional: `hard_memory_limit_bytes` (RLIMIT_AS no Android; ambientes sem o mecanismo são recusados), escrito e não validado.
- [~] Salvamento automático de checkpoints nas fronteiras de cada geração via EvolutionCoordinator + FileGenerationCheckpointRepository.
- [~] Recuperar simulação após encerramento inesperado a partir do checkpoint íntegro anterior via RunRecoveryJournal.
- [~] Implementar scanner somente leitura para integridade sintática de JSON de fases, gerações, conhecimento e experimentos e verificador de artefatos binários por manifesto SHA-256.
- [~] Validar integridade semântica dos arquivos de fase via PhaseValidator.
- [~] Validar integridade estrutural dos bancos SQLite via PRAGMA integrity_check e foreign_key_check (a integridade lógica do grafo de conhecimento ainda requer verificações específicas).
- [~] Implementar migrações explícitas e não destrutivas para checkpoints v1→v2 e snapshots de indivíduos v1→v2; memória coletiva SQLite já migra schema 1→2. Outros formatos legados só devem ser adicionados com fixtures e transformação definida.
- [~] Evitar perda de dados por backup portátil com manifesto, SHA-256 e restauração conservadora.
- [~] Criar ferramentas de backup e restauração para JSONs das áreas de dados.
- [~] Registrar eventos de início, conclusão e falha de geração no diário durável de execução.
- [~] Documentar requisitos provisórios de hardware e plano de benchmarks; medições reais continuam pendentes.

**Estado:** scanner somente leitura para JSON, validação semântica de fases e auditoria estrutural/lógica de SQLite foram implementados. ProjectBackup usa manifesto/checksums, snapshot consistente de SQLite, limites configuráveis por arquivo e totais e rejeita entradas symlink no arquivo compactado. RunRecoveryJournal registra início/falha/conclusão, e EvolutionCoordinator retoma da fronteira íntegra, inclusive reconciliando crash entre salvar checkpoint e atualizar o diário. A física usa sweep-and-prune por AABB; ExecutionBudget limita passos, tempo, workers, tamanho da população, entidades por mundo e memória residente amostrada antes/depois de cada tick. Se o teto é excedido, a geração parcial não é avaliada/reproduzida. O limite rígido do sistema operacional existe como `hard_memory_limit_bytes` (`core/hard_memory_limit.py`), com semântica diferente (espaço virtual/commit) e sem validação em execução. Migrações explícitas não destrutivas cobrem checkpoint v1→v2 e snapshot individual v1→v2; a memória coletiva possui migração SQLite v1→v2. Harness de benchmark foi criado, mas não executado. A memória coletiva usa conexão persistente, `synchronous=NORMAL` e uma transação por rodada (CP-041), com contadores de tempo/operações e `lab/storage_benchmark.py`; a medição em aparelho Android continua pendente. Benchmark real, validação do limite rígido nas plataformas e migrações para outros formatos continuam pendentes. O verificador binário por manifesto explícito já está implementado, com limites de quantidade/tamanho e detecção de symlinks, arquivos ausentes, divergência de tamanho e hash. Testes escritos, não executados.

**Entrega:** sistema estável para execuções longas, com recuperação e preservação dos dados.

## Fase 22: cooperação, topologias e pesquisa experimental

### Objetivo
Investigar extensões avançadas sem comprometer o núcleo já validado.

- [~] Criar infraestrutura experimental de mensagens entre indivíduos com destinatário/canal, TTL, ordenação determinística, capacidade limitada, métricas e snapshot/restauração; codec de observação/ação integrado à MLP, PopulationFactory, PopulationBreeder, EvolutionCoordinator e PopulationRunner com execução síncrona em duas fases.
- [~] Integrar quadro de objetivos compartilhados ao ObjectiveSystem: claims/leases impedem execução duplicada, conclusão de um membro sincroniza o objetivo para a equipe e falhas liberam claims.
- [~] Definir papéis por membro, codificar papel como vetor one-hot de entrada neural, preservar atribuições entre gerações/checkpoints e medir resultados por papel; especialização causal ainda depende de experimentos.
- [~] Criar mutação topológica experimental integrada ao breeder: adicionar/remover neurônios e podar/reativar conexões, com preservação de caminhos até todas as saídas.
- [~] Suportar indivíduos com topologias heterogêneas em avaliação, diversidade genética e checkpoints; a qualidade da métrica heurística e a estabilidade evolutiva ainda precisam de experimentos.
- [~] Instrumentar avaliação descritiva por papel e permitir condicionamento one-hot da MLP; a avaliação causal de especialização exige executar e analisar experimentos.
- [~] Criar ObservationMask determinística por membro/tick, com sensores fixos visíveis ou dropout probabilístico, aplicada dentro do EpisodeRunner e configurável por variante experimental.
- [~] Permitir variantes com replay episódico e/ou memória coletiva persistente via factories isoladas por variante/seed; executar comparações ainda pendente.
- [~] Manter memória episódica/coletiva entre gerações em protocolos controlados; política de retenção não destrutiva já filtra replay por idade, confiança e quantidade por contexto, sem apagar dados. Consolidação e esquecimento físico permanecem fora do escopo até política explícita e auditável.
- [~] Criar SkillTransferMatrixEvaluator para medir compatibilidade de evidências e interfaces entre famílias de desafios; transferência efetiva de pesos/políticas não é automática.
- [~] Criar ResearchMatrixRunner para comparar variantes com mesmos seeds, fase, população, gerações e execução sequencial; resultados só existem quando o usuário executar explicitamente o protocolo.
- [~] Registrar resultados negativos, taxas de sucesso, scores, diversidade, assinaturas topológicas e limitações em JSON versionado; comparação pareada agora inclui bootstrap 95% e teste bilateral de permutação por inversão de sinais, sem correção múltipla; nenhum experimento foi executado.

**Estado:** submódulo inicial de cooperação implementado em cooperation/team.py e cooperation/codec.py. A pesquisa de topologia agora inclui EvolvableTopologyMutator opcional no PopulationBreeder, com mutações determinísticas de neurônios/conexões e métricas/checkpoints capazes de carregar topologias heterogêneas. Bus limitado/thread-safe, quadro de objetivos com leases, papéis one-hot, codec neural e mutação topológica estão integrados opcionalmente ao ciclo evolutivo. PopulationFactory amplia a interface neural, PopulationBreeder preserva papéis/dimensões e PopulationRunner faz lockstep em duas fases; conclusões de objetivos compartilhados são confirmadas somente na fronteira do tick, evitando vazamento temporal. ObjectiveSystem usa claims e sincroniza conclusão entre episódios. ObservationMask, replay episódico/coletivo, política de retenção não destrutiva e matriz de compatibilidade entre famílias estão disponíveis para protocolos controlados. ResearchMatrixRunner registra resultados negativos/limitações. Especialização causal, validação empírica da política de retenção e transferência efetiva ainda dependem de experimentos. A análise estatística pareada foi implementada (bootstrap 95% e permutação exata/Monte Carlo), mas nenhum experimento foi executado; resultados e interpretação permanecem pendentes. Nenhum teste/experimento foi executado.

**Entrega:** linha de pesquisa avançada baseada em experimentos reproduzíveis.

## Fase 23: distribuição e ecossistema de fases

### Objetivo
Organizar o projeto para uso contínuo e compartilhamento de experimentos.

- [x] Definir identidade visual e nome das ferramentas. Nome NeuralLinkGame, nomes das ferramentas, direção visual/paleta e símbolo vetorial SVG `src/neural_link_game/assets/brand.svg` estão definidos em `docs/PROJECT.md`; a aplicação no tema Compose está pendente.
- [x] Criar fluxo de inicialização. `pyproject.toml` declara entry points, incluindo `nlg` (uso no Termux/validação do núcleo); CLI e `ProjectInitializer` não destrutivo estão documentados. O APK/AAB pertence à preparação de release.
- [x] Criar pacote de exemplo com fases demonstrativas. `python -m neural_link_game.examples` ou `neural-link-game examples` instala quatro mapas de referência sem sobrescrever arquivos existentes.
- [x] Criar documentação de usuário em `docs/EDITOR.md`.
- [x] Criar documentação técnica para extensões em `docs/EDITOR.md`.
- [x] Criar exemplos de entidades e componentes. Quatro mapas demonstrativos exercitam paredes, obstáculos, zonas de dano, itens/chaves, portas condicionais, inimigos, caixas transportáveis, regras e grafos de objetivos.
- [x] Criar galeria local de fases. `PhaseGallery` e o comando `gallery` adicionam listagem/validação somente leitura; a galeria visual será feita na interface Android.
- [~] Criar exportação de fase e experimento em pacote portátil. `PortableBundleManager` cria/importa/verifica ZIP versionado com manifesto, SHA-256, validação semântica de fases, validação dos manifestos de experimentos, caminhos seguros, limites de tamanho e recusa de sobrescrita. Inclui `generations/`, `knowledge/` e `checkpoints/` quando presentes; bancos SQLite são copiados por snapshot consistente e WALs auxiliares não são transportados separadamente. Bases configuradas fora dessas áreas podem ser transportadas por seleção explícita de arquivos via `--external-file NOME=CAMINHO`, mapeados para `knowledge/external/`; diretórios externos não são varridos automaticamente.
- [x] Definir política de compatibilidade entre versões em `docs/OPERATIONS.md`: versão do bundle independente dos schemas internos, recusa de versões desconhecidas e migrações explícitas.
- [x] Definir licença do próprio projeto após análise: MIT, registrada em `LICENSE`. A licença não altera as licenças das dependências.
- [~] Verificar licenças de todas as dependências. Runtime usa biblioteca padrão; setuptools (build) é MIT; o Python embarcado vem do Chaquopy. `scripts/create_sbom.py` gera SPDX 2.3 das declarações diretas e componentes externos conhecidos e possui modo `--include-installed` para inventariar versões, PURLs e licenças disponíveis das distribuições Python no ambiente de build. O inventário de bibliotecas nativas por ABI Android agora tem script (`scripts/inventory_native_libraries.py`), integração opcional ao SBOM (`--native-inventory`, licença NOASSERTION) e guia (`docs/OPERATIONS.md`); falta executá-lo em cada ABI e confirmar licenças/avisos.
- [~] Preparar versão experimental distribuível. Núcleo Python, entry points, CLI de validação e verificação de bundle estão definidos; `scripts/create_sbom.py` gera SBOM SPDX e `scripts/create_release_manifest.py` gera manifesto/checksums após o build. APK/AAB assinado e publicação permanecem pendentes da validação final.
- [x] Criar processo de atualização e migração. `update-check` planeja migrações sem alterar dados; `migrate` cria cópias de documentos selecionados em `.neural_link_game/migrations/`; backup completo inclui snapshot SQLite e `restore-backup` restaura em nova pasta sem sobrescrever. Atualização automática da aplicação não faz parte do fluxo experimental; migrações de dados são copy-on-write e reversíveis pela restauração do backup em uma nova pasta.

**Estado:** a Fase 23 avançou com CLI unificado (`nlg`/`neural-link-game` para init, exemplos, galeria, validação de fase e operações de bundle), entry points instaláveis, inicializador não destrutivo de projeto, instalador idempotente de quatro fases demonstrativas, galeria somente leitura, documentação de usuário/extensões/distribuição, direção visual inicial e licença MIT. O pacote portátil NLGBundle preserva arquivos de fases, experimentos, gerações, conhecimento e checkpoints, registra tamanho e SHA-256, cria snapshots consistentes de SQLite, permite verificação sem extração, valida fases e manifestos, rejeita traversal, symlinks, entradas duplicadas, arquivos excessivos e colisões; importação não sobrescreve dados. Inventário de bibliotecas nativas: ferramenta escrita, execução por ABI pendente. Validação final, artefatos de release e publicação permanecem pendentes. Arquivos externos individuais podem ser incluídos por seleção explícita para `knowledge/external/`, sem varredura automática de diretórios. O SBOM pode capturar as distribuições Python instaladas no ambiente virtual isolado de build, e o manifesto de release agora exige pacote Android (APK/AAB) e SBOM. O fluxo de migração/backup/recuperação não destrutiva foi implementado como ferramenta explícita; atualização automática da aplicação permanece fora do escopo experimental. Testes foram escritos, mas não executados conforme a regra de validação final.

**Entrega:** versão utilizável por outras pessoas, com documentação e exemplos.

---

## Fase 24: Android (núcleo Python, interface Kotlin)

### Objetivo
Executar o laboratório no Android, preservando o núcleo autoral e permitindo evoluir a interface e os trechos críticos de desempenho sem reescrever o projeto. Decisão em `docs/DECISIONS.md`; resumo em `docs/OPERATIONS.md`.

- [x] Registrar a decisão arquitetural (ADR-012) e o guia `docs/OPERATIONS.md`.
- [~] Reconhecer `sys.platform == "android"` nos medidores de memória e na aplicação de `RLIMIT_AS` (escrito, não executado em Android).
- [x] Garantir que não existam pacotes de interface no núcleo; verificação estática em `scripts/check_core_boundaries.py` (AST), sem exceções declaradas. `phase_codec` vive em `persistence`. Os pacotes `rendering` e `editor` foram removidos (CP-026).
- [~] Definir a fachada de serviço do núcleo (`service.CoreService`, API v1): experimentos (criar/retomar, uma geração por chamada, status, histórico, finalização), fases (galeria, leitura, validação, salvamento sem sobrescrita implícita) e bundles (exportar/verificar/importar em `exports/` e `inbox/`), com respostas JSON e erros estruturados. Pendem a ponte do editor por toque, pausa cooperativa dentro de uma geração e execução em Android.
- [~] Criar o projeto Android (módulo Gradle) integrando o núcleo Python: `android/` com catálogo de versões, módulo `app`, Chaquopy 17.0.0 (MIT nos POMs; Python 3.13; ABIs arm64-v8a e x86_64), tarefa `syncNlgPython`, `CoreBridge` e `service/android_entry.py`. Escrito sem compilar (sem Android SDK/Gradle aqui); versões do catálogo não confirmadas por build; faltam `gradle-wrapper.jar`/`gradlew`, confirmar a disponibilidade da Chaquopy 17.2 e o primeiro build.
- [~] Criar a interface Compose: biblioteca de fases, painel de população/experimentos e painel do laboratório escritos (CP-033, sem build); falta o visualizador de episódio, que exige método novo na fachada de serviço. Refinamento visual e de acessibilidade escrito no CP-034 (tema claro/escuro, gráficos, seleção no mapa), também sem build.
- [~] Tela de configuração e indicadores no app (CP-042, sem build): o diálogo “Novo experimento” ganhou o interruptor “Decisão por chat” (`chat_decision`), o cartão do experimento mostra o estado vindo do núcleo e o Laboratório consome `experiments.learning` (veredito de tendência, métricas, gráficos, canais de conhecimento, filhos contra pais). `life_policy` também está no diálogo (CP-043). Faltam compilar e validar em aparelho.
- [~] Custo por tick e chat por rodada (CP-044/CP-045, escrito, não executado): V1 observação reaproveitada no `step`, V2 uma leitura do chat por tick, V3 uma consulta de chat por rodada, V4 evidência de transição em lote. Pendente: V5 e a medição antes/depois.
- [~] Ciclo de vida da mensagem e histórico do chat (CP-046, escrito, não executado): C3 (remetente guarda antes de publicar; descoberta do serviço ao vivo chega ao banco geral pelo classificador), C1 (TTL de 2 rodadas com arquivamento antes de apagar, no serviço e no exemplo 2+X), C2 (2+X em `continuous` com sobreposição somente leitura) e C4 (histórico devolve as mensagens mais recentes). Pendente: executar `tests/test_message_lifecycle.py`, medir (M1) e conferir o efeito do recebimento por rodada no 2+X.
- [~] Criar editor de fases por toque (arrastar, pinça, rotação, seleção múltipla) sobre o mesmo formato de fase. CP-035: editor de grade (tamanho, A, B, paredes/obstáculos/perigos, zoom, desfazer) via `phases.create_from_grid`. CP-049: seleção visual de blocos, movimentação por arraste, duplicação e exclusão. CP-050: rotação de 90° integrada ao transform físico e à ocupação da grade. CP-051: seleção múltipla e operações em grupo. CP-052: copiar/colar de conjuntos com validação. CP-053: painel contextual de propriedades para tipo/dimensões dos blocos. Faltam edição abrangente de fases existentes, mais elementos, ângulos arbitrários, propriedades avançadas e camadas. Testes escritos, sem build/execução.
- [~] Definir armazenamento no Android: diretório privado do app já é usado; importação/exportação de NLGBundle pelo seletor de arquivos do sistema implementadas em CP-074; build e validação em aparelho pendentes.
- [~] Executar experimentos longos em serviço em primeiro plano, com retomada por checkpoint após encerramento pelo sistema (CP-075: serviço, notificação e ação Segundo plano escritos; validação final pendente).
- [~] Definir perfis de recursos móveis (workers, população, memória, energia/temperatura) e mapeá-los para `ExecutionBudget` (CP-076: três presets adaptativos implementados; calibração em aparelhos pendente).
- [~] Preparar medição de desempenho em dispositivos reais: protocolo reprodutível definido em `docs/OPERATIONS.md`; executar MLP, raios, física e geração completa em três classes de aparelho e registrar hotspots ainda pendente (CP-077).
- [ ] Portar para Kotlin, de forma autoral, somente os hotspots comprovados, mantendo a implementação Python como referência.
- [~] Criar testes de paridade numérica e determinismo por seed entre Python e Kotlin. F24-A (2026-12-05): lado Python pronto: `scripts/generate_parity_vectors.py` gera `tests/fixtures/parity/mlp_vectors.json` (12 casos MLP, 4 ativações, 3 topologias, pesos explícitos, tolerância 1e-12) e `tests/test_parity_vectors.py` reproduz os vetores e detecta divergência do arquivo. F24-B: `tests/fixtures/parity/ray_vectors.json` (40 casos raio-círculo e 40 raio-retângulo, com acertos e erros) e teste correspondente. Pendente: consumidor Kotlin (depende do port, que exige medição física) e paridade de física/colisões. Determinismo por seed entre linguagens exigirá um PRNG portável; `random.Random` não é reproduzível em Kotlin.
- [~] Preparar APK/AAB assinado e estender SBOM/inventário nativo: CP-078 mantém seleção de ABIs por `nlgAbis`/`ndk.abiFilters` e assinatura por variáveis de ambiente. O bloco `splits.abi` foi removido por conflito com Chaquopy; a configuração atual não gera APKs separados por ABI. CI #267–#270 compilou somente APK debug. Keystore, build release, assinatura, SBOM/inventário real e validação dos artefatos continuam pendentes.
- [~] Verificar licenças de Kotlin, Jetpack/AndroidX, Chaquopy (ou alternativa) e demais componentes: licenças diretas documentadas em `docs/OPERATIONS.md`; transitivas e componentes realmente empacotados pendentes do grafo Gradle/SBOM final.
- [ ] Validar em aparelho físico (com autorização), incluindo rotação, tamanhos de tela, acessibilidade e consumo de energia.

**Estado:** foram escritos o projeto Gradle (sem build), a decisão, o guia, o reconhecimento de plataforma, a verificação de fronteira sem exceções e a fachada de serviço v1 com experimentos, fases e bundles (sem execução). O restante depende de ambiente Android, medições reais e validação final.

**Entrega:** aplicativo Android capaz de criar/importar fases, executar e acompanhar evolução e retomar experimentos longos, com o núcleo reaproveitado.

---

## Critérios gerais de conclusão

O NeuralLinkGame não será considerado completo apenas porque o círculo consegue chegar ao destino. O projeto deverá demonstrar:

1. O usuário consegue criar uma fase no editor, posicionar e girar elementos, configurar propriedades e salvar o resultado.
2. O motor executa a fase sem depender do editor estar aberto.
3. Entidades do cenário possuem regras e objetivos próprios, separados do indivíduo neural.
4. O indivíduo tem corpo, colisor, sensores, movimento e cérebro modulares.
5. O cérebro pertence ao indivíduo e não é confundido com a lógica do cenário.
6. A população consegue executar tentativas e evoluir entre gerações.
7. Uma descoberta válida é preservada mesmo quando seu autor tem saldo negativo, morre ou é eliminado.
8. Outros indivíduos conseguem consultar e aproveitar conhecimento coletivo dentro das regras definidas.
9. O sistema mede conclusão, eficiência, exploração e sobrevivência sem confundir essas métricas.
10. Os resultados podem ser reproduzidos e comparados.
11. O projeto consegue adicionar novos elementos, entidades e corpos sem reescrever o núcleo.
12. Fases, experimentos, parâmetros e descobertas podem ser salvos, carregados e versionados.

## Regras permanentes de desenvolvimento

- Desenvolver o núcleo do projeto de forma autoral.
- Não copiar nem adaptar código de outros repositórios.
- Estudar ideias, conceitos e fundamentos sem incorporar implementações de terceiros.
- Avaliar e documentar licenças das dependências utilizadas.
- Não usar bibliotecas prontas para substituir a rede neural, o aprendizado ou a evolução que o projeto pretende implementar.
- Manter editor, motor, cérebro, evolução e memória desacoplados.
- Não misturar entidades do cenário com indivíduos da população.
- Não apagar uma descoberta válida porque o indivíduo que a encontrou foi eliminado.
- Não marcar planejamento como implementação concluída.
- Registrar decisões arquiteturais e motivos de mudanças.
- Preservar dados, fases, experimentos e descobertas durante migrações.
- Implementar primeiro uma versão pequena e verificável de cada sistema, expandindo após validar seus fundamentos.
- Toda funcionalidade nova deve ser demonstrável no editor, no motor ou no laboratório, conforme seu papel.

## Ordem macro recomendada

1. Especificação e arquitetura.
2. Motor 2D e sistema de componentes.
3. Editor de fases básico.
4. Física, colisores e entidades simples.
5. Sensores e interface de ações.
6. Cérebro neural autoral.
7. Aprendizado individual.
8. População e evolução.
9. Memória coletiva.
10. Editor avançado, objetivos compostos e entidades complexas.
11. Curriculum, generalização e desafios avançados.
12. Laboratório, robustez, novos corpos e distribuição.
13. Android: núcleo Python, interface Kotlin, medições em aparelho e portabilidade de hotspots.

- Benchmark multi-seed: harness e teste smoke aprovados no CI #273; workflow manual `.github/workflows/learning-benchmark.yml` disponível para produzir relatório JSON. O experimento de referência completo ainda não foi executado; aprendizagem continua não comprovada. Guia: [LEARNING_BENCHMARK.md](OPERATIONS.md).

---

## Fonte consolidada: `DESIGN_NOTES.md`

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

## Processo de decisões arquiteturais

Decisões técnicas relevantes serão registradas como ADRs em `docs/DECISIONS.md`, com contexto, estado, alternativas, decisão, consequências, riscos e impactos em dados persistidos. Estados possíveis: proposta, aceita, substituída ou rejeitada. Uma proposta não é tratada como decisão aprovada. A especificação de perfis, vocabulário, critérios de aceite e persistência está em `docs/PROJECT.md`.


## Implementação modular do indivíduo

A composição inicial foi registrada em ADR-002. `WorldEntity` possui `ComponentHost`; `ModularIndividual` combina corpo visual, colisor, sensores, movimento e cérebro por interfaces independentes. O cérebro recebe somente observações e não acessa a geometria do corpo.


## Física inicial

A primeira física usa passo fixo e integração semi-implícita, corpos físicos separados dos colisores e colisões círculo-círculo, círculo-retângulo orientado e limites do mundo. Zonas circulares emitem eventos de perigo e chegada. ADR-003 registra o modelo e suas limitações.


## Formato de fase

O schema JSON inicial e o repositório atômico foram definidos em ADR-004 e documentados em `docs/EDITOR.md`. O modelo de edição é independente da UI e mantém histórico de undo/redo por snapshots.


## Catálogo de elementos e carregamento

O catálogo declarativo e a validação foram movidos para o domínio para impedir dependência da engine em relação ao editor. ADR-005 define que a UI consulta o catálogo e `PhaseLoader` converte fases validadas em entidades/componentes do mundo. Comportamentos ativos de entidades continuam nas fases seguintes.


## Entidades e comportamentos do cenário

Entidades de cenário usam `ScenarioEntity`, estado/objetivos próprios e `ScenarioSystem`; indivíduos neurais continuam em `ModularIndividual`. Comportamentos iniciais incluem patrulha, perseguição e guarda. Regras declarativas usam condições de proximidade/evento e ações de estado, evento, porta e ativação. Limites estão em docs/EDITOR.md.


## Grafo de objetivos

Objetivos são definidos em `ObjectiveGraph`, persistidos na fase e avaliados por `ObjectiveSystem`. Grupos all/any, dependências, condições e eventos de fase são documentados em ADR-006 e `docs/EDITOR.md`. A sessão manual permite avaliar a lógica sem população neural.


## Primeiro ambiente de treinamento

Os mapas de referência e o `EpisodeRunner` permitem executar episódios headless antes de conectar o cérebro. A observação inicial contém apenas estado próprio, sem revelar a posição da chegada. Controlador aleatório e controle manual são referências; o registro captura trajetória, observações, ações e eventos.


## Sensores e observação

O indivíduo recebe uma suite de sensores com dimensões fixas e descriptors. A suite padrão do círculo produz 26 valores e não entrega rota; fornece apenas estado próprio, raios, contato, proximidade e vetor relativo da chegada dentro do alcance. Detalhes em `docs/ENGINE.md`.


## Cérebro neural inicial

A primeira rede é MLP feedforward autoral em Python padrão, com entradas dimensionadas pela SensorSuite, camadas 16/12, duas saídas tanh e inicialização Xavier. O aprendizado escolhido é evolução populacional dos pesos; mutação/cruzamento serão implementados na Fase 14. ADR-007 documenta a decisão.


## Aprendizado individual

O `EpisodeRunner` conecta SensorSuite, BrainPort, ações, eventos, pontuação e experiência. A pontuação de erro de caminho depende de evento explícito; colisões permanecem métricas separadas. Estados inicial/final são registrados e o estado do indivíduo pode ser persistido em JSON versionado. Detalhes em `docs/ENGINE.md`.


## Evolução inicial

A política inicial de seleção, elitismo, mutação, cruzamento desativado, diversidade e retomada está registrada em [ADR-008](DECISIONS.md). O score é primário; métricas complementares e novidade genética são desempates. A diversidade é medida, mas sua preservação ativa ainda está em aberto.

## Memória individual e coletiva

A memória episódica preserva transições e registros completos por indivíduo/episódio. A memória coletiva compartilha descobertas factuais validadas por fase, revisão e contexto, com proveniência e histórico de refutação. A consulta é disponível dentro da geração para consumidores do episódio. Parâmetros neurais não são compartilhados pela memória coletiva. A validação semântica permanece responsabilidade explícita do produtor/revisor; o sistema não infere que uma passagem é segura apenas por uma colisão ou movimento.


## Memória contextual

A separação entre memória episódica individual e memória coletiva contextual, os critérios mínimos de evidência, a deduplicação por fase/revisão/contexto e o compartilhamento imediato de fatos validados estão registrados em [ADR-009](DECISIONS.md). O replay coletivo exato e o replay de transições bem-sucedidas da memória episódica estão integrados; generalização para estados próximos e recompensa retroativa para validações tardias continuam pendentes.

---

## Fonte consolidada: `FUTURAS_IDEIAS.md`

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


## 1.1. Pontuação de perfis por ações demonstradas

Uma possibilidade é desenvolver pontuações de especialização com base nas ações que cada agente realmente executa e na evidência produzida por elas. Os pontos seriam indicadores de competências demonstradas, não rótulos atribuídos previamente nem instruções obrigatórias de comportamento.

Exemplos ilustrativos:

- **Explorador:** encontrar células livres ainda não conhecidas, revelar regiões novas ou descobrir oportunidades de exploração. Evitar premiar deslocamento repetitivo ou revisitas sem informação nova.
- **Curioso:** investigar objetos, eventos ou propriedades desconhecidas e formular perguntas ou experimentos úteis.
- **Matemático:** descobrir relações numéricas, fórmulas, regularidades ou padrões que possam ser confirmados.
- **Calculista:** realizar cálculos e previsões corretos, com precisão verificável.
- **Analista:** comparar observações e identificar relações sustentadas por evidências.
- **Estrategista:** encontrar sequências de ações eficientes e considerar consequências futuras.
- **Adaptável:** ajustar uma abordagem quando as condições mudam e demonstrar melhora ou recuperação.
- **Especialista:** acumular conhecimento confiável em um domínio e aplicá-lo corretamente em situações pertinentes.

A lista não é fechada. Novas especializações podem ser reconhecidas quando aparecerem comportamentos consistentes que justifiquem uma competência ainda não prevista.

### Regras para pontuação

1. Pontuar a ação junto com sua qualidade, consequência e evidência, não apenas sua ocorrência.
2. Evitar recompensar repetição mecânica, exploração sem descoberta ou cálculos sem precisão.
3. Permitir que um mesmo agente desenvolva várias competências e que seus níveis mudem com a experiência.
4. Manter inicialmente essas pontuações como métricas de observação. Não transformá-las automaticamente em recompensas de sobrevivência, fitness ou seleção genética.
5. Registrar amostra, confiança e evidência junto à pontuação, para não confundir poucos casos com competência consolidada.

## 6. Chat dos agentes como canal de inteligência coletiva

Estudar o chat dos agentes como um mecanismo de comunicação e aprendizagem coletiva. A finalidade não seria apenas conversar ou copiar ações: agentes poderiam compartilhar perguntas, observações, descobertas, explicações e conhecimentos úteis para resolver objetivos.

### Exemplo conceitual

Em um futuro ambiente de jogo, um agente encontra um personagem na área 87 que solicita uma Pokébola. O agente ainda não sabe o que é uma Pokébola e pergunta no chat. Outro agente responde que Pokébola corresponde ao item 32 e explica para que serve. O primeiro agente então:

1. interpreta a informação recebida;
2. consulta seu próprio inventário para verificar se possui o item 32;
3. caso não possua, investiga como obter o item;
4. decide como prosseguir com o pedido do personagem;
5. compartilha novas descobertas que possam ajudar os demais.

O agente que respondeu fornece conhecimento, mas não controla as decisões do agente que perguntou. O receptor continua responsável por avaliar a informação, consultar seu contexto e descobrir como agir.

### Aprendizagem por todos que recebem a conversa

A proposta é que a informação compartilhada possa beneficiar **todos os agentes que captarem a conversa**, não somente quem perguntou ou respondeu. Um agente não precisaria ter vivido pessoalmente uma experiência para aprender algo sobre ela.

A recepção deve permitir que cada agente incorpore a informação ao seu repertório e possa recuperá-la em situações futuras. Isso não significa obrigar todos a executar a mesma ação nem presumir que toda mensagem seja verdadeira.

É importante distinguir:

- **Exposição:** o agente recebeu a mensagem.
- **Assimilação:** a informação foi interpretada e incorporada ao conhecimento disponível.
- **Confiança:** a informação possui determinado grau de credibilidade, considerando origem, evidências e confirmações.
- **Aplicação:** o agente recuperou e utilizou o conhecimento em uma situação pertinente.
- **Validação:** o resultado da aplicação confirmou, corrigiu ou refutou a informação.

### Procedência e confiabilidade

Para evitar que erros se espalhem como fatos, estudar o registro de:

- conteúdo da informação;
- agente que descobriu originalmente;
- agentes que retransmitiram e receberam;
- contexto, ambiente, episódio e momento da descoberta;
- evidências, confirmações, contradições e grau de confiança;
- aplicações realizadas e respectivos resultados.

Uma informação ainda não confirmada pode circular como hipótese ou relato, sem ser tratada como verdade garantida. Quando um agente testa a informação, o resultado pode atualizar a confiança e ser compartilhado com os demais.

### Conhecimento coletivo sem comportamento obrigatório

O chat deve permitir que o conhecimento circule e seja reutilizado, mas não deve impor uma estratégia coletiva única. Cada agente interpreta o que recebeu, considera sua situação atual e toma suas próprias decisões.

O objetivo é que experiências individuais possam produzir conhecimento acessível à comunidade de agentes. Assim, um agente pode aprender sobre algo que nunca encontrou pessoalmente, e a comunidade pode combinar descobertas de vários agentes para resolver problemas que seriam difíceis para cada um isoladamente.

Esse mecanismo deve ser avaliado por retenção, recuperação, uso correto, transferência para novos contextos e correção de informações, e não apenas pelo número de mensagens ou de agentes que receberam uma conversa.

### Relação com os sistemas existentes

Antes de criar uma infraestrutura nova, auditar o chat, WorldKnowledgeMemory, mensagens coletivas e canais de conhecimento já existentes. Verificar se uma conversa captada realmente chega à memória dos agentes, se pode ser recuperada depois e se influencia suas decisões. Preferir ampliar e integrar mecanismos existentes a duplicá-los.

---

## Fonte consolidada: `BRAND.md`

# Identidade do NeuralLinkGame

## Nome e posicionamento

- **Nome do projeto:** NeuralLinkGame.
- **Nome curto:** NLG, apenas em nomes técnicos e identificadores compactos.
- **Descrição:** laboratório autoral de aprendizado neural e evolução artificial por meio de jogos.
- **Ferramentas:** NeuralLinkGame Studio (editor de fases por toque), NeuralLinkGame Lab e NeuralLinkGame CLI (Termux/validação do núcleo).

O nome do produto permanece estável. A identidade gráfica abaixo é a direção visual inicial, não uma alegação de que todos os componentes da interface já foram redesenhados.

## Direção visual

A identidade deve comunicar experimentação, sistemas conectados, observabilidade e engenharia. Evitar mascotes infantis ou estética de jogo comercial; o produto é um laboratório de pesquisa e criação.

### Paleta proposta

| Token | Cor | Uso |
|---|---|---|
| `nlg-ink` | `#171B21` | Fundo escuro e superfícies principais |
| `nlg-panel` | `#222A33` | Painéis e áreas de trabalho |
| `nlg-grid` | `#394553` | Grades, divisores e contornos |
| `nlg-signal` | `#48A878` | Estados positivos e objetivos |
| `nlg-neural` | `#4389C5` | Agentes, seleção e elementos interativos |
| `nlg-warning` | `#C58A43` | Alertas e estados de atenção |
| `nlg-danger` | `#A94343` | Perigos e falhas |

A paleta é uma referência para a evolução da UI. Cores de estado devem manter contraste suficiente e não ser o único meio de comunicar significado.

## Marca gráfica

A proposta de símbolo é uma malha de nós conectados formando um percurso que converge para um ponto de objetivo. O símbolo deve funcionar em monocromia e em tamanhos pequenos. O wordmark usa o texto **NeuralLinkGame**, sem abreviações no cabeçalho principal.

O símbolo vetorial inicial está em `src/neural_link_game/assets/brand.svg` e é incluído como package data. Os tokens da paleta deverão ser aplicados no tema Compose do app Android (ainda não implementado). Refinamento visual final permanece pendente.

## Tipografia e interface

- Preferir fontes sem serifa de alta legibilidade.
- Reservar fontes monoespaçadas para IDs, seeds, métricas, logs e dados técnicos.
- Priorizar hierarquia, alinhamento e densidade legível em painéis de laboratório.
- Usar animações apenas quando explicarem estado ou movimento do sistema.
- Manter controles operacionais previsíveis, com alvos de toque adequados e compatíveis com os recursos de acessibilidade do Android.

## Tom da documentação

A documentação deve ser técnica, direta e explícita sobre o estado de validação. Distinguir sempre implementação escrita, integração executada e resultado experimental observado.


## Adendo de status — 2026-12-03

A documentação original dizia que os tokens de marca ainda não haviam sido aplicados ao tema Compose. A interface Android foi incluída nos builds debug aprovados pelos CI #267–#270, mas o workflow não executa testes visuais ou JUnit. A consistência visual e a experiência em aparelho continuam sem validação específica; não tratar a compilação como aprovação visual.

---

## Fonte consolidada: `BRAND_IDENTITY.md`

# Identidade visual e nomenclatura

## Nome e produtos

- **NeuralLinkGame**: nome do projeto e do motor.
- **NeuralLinkGame Studio**: editor de fases por toque (Android).
- **NeuralLinkGame Lab**: treinamento, evolução, memória e análise de experimentos.
- **NLG CLI**: ferramenta de linha de comando; executável `nlg`.

## Símbolo e significado

O símbolo combina uma malha de nós, uma linha de percurso e uma marca de chegada. Representa a ligação entre percepção, decisão e aprendizado no ambiente de jogo. O arquivo vetorial oficial está em `src/neural_link_game/assets/brand.svg`.

## Paleta

| Uso | Cor | Hex |
|---|---|---|
| Fundo escuro | Slate profundo | `#101820` |
| Superfície | Slate | `#1E293B` |
| Texto principal | Branco frio | `#F1F5F9` |
| Cor de ação | Verde neural | `#46C2A5` |
| Destaque secundário | Azul sinal | `#4D9DE0` |
| Aviso | Âmbar | `#E3A64B` |
| Erro | Coral | `#D96C6C` |

## Tipografia

Preferir Inter ou Segoe UI em interfaces; usar fontes de sistema como fallback. Documentação usa fontes padrão do leitor Markdown. Não incorporar fontes de terceiros no pacote nesta versão.

## Tom de interface

Claro, técnico e exploratório. Usar “fase”, “indivíduo”, “geração”, “descoberta” e “experimento” com significado consistente. Evitar sugerir que agentes são inteligentes ou que resultados foram validados sem evidência.

---

## Fonte consolidada: `CONSOLIDACAO-PRE-EXP005.md`

# Consolidação da arquitetura antes do EXP-005: relatório de implementação

**Status (CP-032, 2026-11-30):** todos os pacotes (1 a 8) estão escritos em código. **Nenhum teste da consolidação foi executado após o CP-029**, e os testes de integração (CP-030/031) nunca foram executados. A validação real fica para a etapa final. O EXP-005 não foi iniciado e só será liberado pelo usuário.

Este documento fecha o pacote 9 do plano (`PLANO-CONSOLIDACAO-PRE-EXP005.md`). Experimentos existem só em documentos: nada de EXP-xxx entra em `src/`, `tests/`, `scripts/` ou `android/` (`scripts/check_code_docs_separation.py`).

## 1. Decisões × implementação

| Decisão | Resultado | Onde | Checkpoint | Testes |
|---|---|---|---|---|
| D1 publicação separada de recebimento | `collective_publish_enabled` e `collective_receive_mode` (`off`/`continuous`/`batch`); atalho antigo mantido | `engine/episode.py` | CP-023 | `test_collective_flags.py` |
| D2 depósito durável | `CollectiveExperienceDeposit`, arquivamento idempotente com cursor | `memory/experience_deposit.py` | CP-024 | `test_experience_deposit.py` |
| D3 ciclo arquivar → processar → limpar; linha de base no nascimento | `_archive_collective_chat`, `_lineage_sender_ids`, `collective_baseline` | `examples/run_a_to_b_population.py` | CP-024 | `test_experience_deposit.py`, integração 2 |
| D4 overlay somente leitura | `SemanticMemory.add_collective_overlay`, `load_collective_baseline` | `memory/semantic_memory.py` | CP-025 | `test_collective_overlay.py` |
| D5 filtro de publicação | só recompensa ≠ 0 ou consequência relevante; `discovery.known` e penalidades antigas excluídas no regime contextual | `engine/episode.py` | CP-023 | `test_collective_flags.py` |
| D6 sensor de mapa individual | 20 entradas, sem SQL por passo | `engine/individual_map.py` | CP-021 | `test_individual_map.py`, integração 6 |
| D7 decisão enriquecida sobre ofertas | 5 entradas extras, escolha sobre a oferta em vista | `engine/episode.py` | CP-022 | `test_individual_map.py`, integração 5 |
| D8 planejamento integrado | saída `plan_mode`, janela de 10 passos, replanejamento livre | `engine/individual_planning.py` | CP-028 | `test_individual_planning.py`, integração 7 |
| D9 repetição improdutiva comprovada | módulo puro ligado ao runner; penalidade −1 | `evolution/repetition.py`, `evolution/planning.py` | CP-015, CP-028 | `test_repetition.py`, `test_contextual_planning.py`, integração 8 |
| D10 `penalty_regime` | `legacy` (padrão) e `contextual` | `engine/episode.py`, executor | CP-018 | `test_penalty_regime.py`, integração 8 |
| D11 identidade do experimento | descartada; executor só aceita `--experiment-id` genérico | executor | CP-019/020 | `test_code_docs_separation.py` |

Observabilidade (pacote 7, CP-029): `EpisodeRunner.individual_diagnostics()` e origem das células conhecidas, sem tocar no mapa global (`test_individual_diagnostics.py`).

## 2. Matriz de integração (seção 4 do plano)

Arquivo: `tests/test_integration_consolidation.py` (14 testes, escritos, não executados).

| # | Verifica | Teste |
|---|---|---|
| 1 | Publicação no 2+X com recebimento em lote | `test_life_in_2plusx_publishes_evidence_and_receives_in_batch` |
| 2 | Experiência de morto chega a recém-nascido sem pai | `test_newborn_without_parent_sees_experience_of_a_dead_life` |
| 3 | Ofertas espaciais fora do depósito e do mapa do recém-nascido | `test_spatial_offers_do_not_enter_the_deposit_or_the_newborn_map` |
| 4 | Herança avô → pai → filho | `test_child_knows_cells_of_the_whole_lineage` |
| 5 | Aceitar entra no mapa; ignorar o preserva | `test_accept_enters_the_map_and_ignore_leaves_it_intact` |
| 6 | Cérebro segue o mapa individual, não o global | `test_brain_inputs_and_output_follow_the_individual_map_not_the_global_one` |
| 7 | Planos a cada 10 passos; replanejar é livre | `test_real_life_declares_plans_every_ten_steps_and_replanning_is_free` |
| 8 | −1 só após 10 repetições; não pune exploração, retorno nem região só nova para o indivíduo | `test_contextual_penalty_*` (2 testes) |
| 9 | Posição de B não altera nenhuma entrada | `test_hidden_goal_position_never_reaches_the_neural_inputs` |
| 10 | +2 só na primeira descoberta global | `test_new_discovery_scores_only_for_the_first_individual_globally` |
| + | Smoke: 3 indivíduos, 100 rodadas | `test_runner_smoke_with_three_individuals_and_hundred_rounds` |

## 3. Riscos e limitações registrados

- A contagem coletiva só de eventos relevantes não é igual à estimativa de `semantic-context` (conta todos os passos): há viés a considerar na análise.
- Mudar o número de entradas/saídas da rede quebra compatibilidade com cérebros de experimentos anteriores; o EXP-005 começa do zero.
- Custo por passo do sensor de mapa e do depósito não foi medido (exige execução).
- Os testes de integração assumem comportamentos lidos no código (por exemplo, `plans_declared >= 3` em 30 passos e retorno por caminho conhecido sem penalidade); só a execução confirma.
- `git fetch` contra a `main` remota não foi feito (sem acesso ao GitHub neste ambiente). O repositório local está na branch `feature/consolidacao-pre-exp005`.
- O commit `6066cd0` (CP-030) agrupou 86 arquivos pendentes de CP-026 a CP-029 além dos testes novos.

## 4. Pendências para a validação final

1. Executar a suíte completa (`PYTHONPATH=src pytest`) e registrar o resultado real; a falha anterior conhecida é `test_contextual_planning::test_replanning_is_allowed_mid_window_and_does_not_itself_penalize`.
2. Corrigir falhas dos 14 testes de integração e repetir os afetados.
3. Medir o custo por passo (sensor de mapa e depósito) com um smoke curto.
4. Comparar com a `main` remota (`git fetch`) e conferir divergências.
5. Auditoria final; só depois o usuário libera o EXP-005.


## Adendo de validação — 2026-12-03

O registro original dizia que os 14 testes de integração estavam escritos, mas ainda não executados. Essa afirmação foi superada: o CI #270 executou a suíte Python completa e concluiu com 491 aprovados, 2 ignorados, 1 aviso e 9 subtests aprovados ([execução](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47005266940)). Isso não substitui auditoria manual das oito seções nem validação em aparelho.

---

## Fonte consolidada: `PLANO-CONSOLIDACAO-PRE-EXP005.md`

# Plano: consolidação da arquitetura antes do EXP-005

**Status:** somente plano. Nenhuma linha de código foi alterada. O EXP-005 NÃO foi iniciado.
**Base analisada:** conteúdo do zip `NeuralLinkGame-main (1).zip`.

## 0. Limites da auditoria (o que não pude verificar)

- O zip não tem `.git`: não foi possível atualizar referências remotas, confirmar o commit `b3832925...` nem detectar alterações posteriores. O `RESUME_SESSION.md` cita outro commit (`10ff74aa...`). **Antes de implementar, é preciso rodar `git fetch` e comparar com a `main` real.**
- Sem rede e sem `pytest` no ambiente. Para a linha de base usei um executor próprio compatível com a suíte: **264 testes passam, 0 falham** (não é o pytest real; reexecutar no Termux com `PYTHONPATH=src pytest`).
- Não há testes do runner `run_a_to_b_population.py`; a integração real hoje não é coberta por nenhum teste.

## 1. Achados da auditoria (código atual)

### 1.1 Memória coletiva 2+X
1. `run_a_to_b_population.py`: no modo 2+X, `collective_communication_enabled = (population_memory is None)` fica **False**. Em `episode.py` (`step`), a publicação de `transition-evidence` e `interaction-result` depende dessa flag, então **no 2+X elas nunca são publicadas**. Só saem `area-discovery`, `repeated-cell-warning` e `inactivity-warning`.
2. A mesma flag liga publicação e recebimento. Falta separar os dois.
3. A cada 100 rodadas o runner lê o chat dos vivos e chama `clear_messages`: tudo é **apagado**, inclusive o que ninguém leu e o que vem de mortos. Não existe depósito durável de experiências coletivas.
4. Recém-nascido: `_collective_message_cursor = latest_message_id(...)` pula todo o histórico. `load_inheritance` só liga o filho aos registros do **pai**; indivíduo sem pai não recebe nada. Logo, não há acesso a experiências coletivas anteriores ao nascimento.
5. `transition-evidence` recebida vai para `_collective_context_evidence`, mas **nenhum sensor lê isso**: o cérebro não usa essa evidência. `SemanticMemory` só considera os próprios resultados e `semantic-context` herdado.
6. Duplicação: cada receptor grava a mesma mensagem na própria memória (hash de evidência inclui o receptor) e depois consolida; N receptores = N contagens do mesmo fato.
7. Publicação quase indiscriminada: `discovery.known` (recompensa 0) conta como consequência e gera mensagem em praticamente toda entrada em célula nova.
8. Mensagens espaciais pendentes vivem só no dict do episódio e não são consolidadas (correto: não são herdadas). Mensagem aceita vira `spatial-cell` na memória individual e é herdada (correto).

### 1.2 Mapa espacial e cérebro
1. O mapa individual existe (`spatial_map_knowledge`: herança + próprio + chat aceito), mas é recalculado por consulta SQL e **não vira entrada neural**. Não há sensor equivalente.
2. A única entrada espacial é de chat: 3 valores da 1ª mensagem pendente (presença, dx, dy) + 1 saída de aceitar/ignorar. Faltam informações para decidir (já conheço a célula? distância? idade? quantas pendentes?).
3. Herança espacial: o filho recebe os registros da linhagem consolidados; confirmar com teste que a cadeia completa de ancestrais chega.
4. O mapa global (`WorldKnowledgeMemory`) já é isolado dos cérebros (`query_world_cell_knowledge` usa só o mapa individual). Preservar.

### 1.3 Planejamento contextual
- `evolution/planning.py` + `docs/ENGINE.md` + testes próprios existem, mas **nada em `src/` importa `ContextualPlanning`** (só o próprio módulo). Está isolado.
- Em `ContextualPlanning.assess`, ação neutra (sem prova de repetição) **não zera** a sequência: a regra "10 ações consecutivas comprovadamente repetitivas" exige decisão sobre isso.

### 1.4 Penalidades antigas (em `episode.py`)
- Terceira entrada na mesma célula: **-30** + alerta coletivo.
- Inatividade (10 passos parado e sem comando): **-50** + alerta.
- `ExplorationPressureTracker`: **-10** por intervalo sem descoberta global (pressão por verde global).
- Com piso de eliminação em -30, a regra de repetição de célula sozinha elimina o indivíduo: incompatível com o EXP-005.

### 1.5 Identificação do experimento
- `run_a_to_b_population.py` fixa `"EXP-003-a-to-b-2plusx"` em metadados do episódio, no resumo e nos diretórios padrão (`artifacts/exp-003-...`); mensagens impressas citam regras antigas. Não há configuração/documentação do EXP-005 (só menção em `SPATIAL_MAP_OBSERVATORY.md`).

### 1.6 B oculto
- O runner remove `GoalVectorSensor`, ignora `goal` no `RaySensor` e no `ProximitySensor`. `GOAL` é usado só no relatório. `progress_feedback_target` fica `None`. Falta **teste de invariância** provando que mudar B não altera nenhuma entrada neural.

## 2. Decisões de projeto propostas

| # | Decisão | Motivo |
|---|---|---|
| D1 | Separar flags: publicação (`collective_publish_enabled`) e recebimento (`collective_receive_mode`: off / continuous / batch). A propriedade antiga `collective_communication_enabled` continua como atalho (testes atuais intactos). | Item 3 do pedido. |
| D2 | Novo **depósito durável de experiências** no banco de herança, alimentado a partir do chat **antes** de qualquer `clear_messages`, de forma idempotente (cursor persistido). Guarda agregados por contexto (não cada movimento) e eventos discretos (interações, propriedades, diálogos). Exclui ofertas espaciais e avisos de penalidade. | Sobrevivência de experiências de mortos; sem armazenar cada passo. |
| D3 | Ordem do ciclo de 100 rodadas: **arquivar → vivos processam em lote → apagar chat**. Nascimento: arquivar (flush) → carregar linha de base do depósito → cursor do chat no fim. | Sem perda, sem sobreposição. |
| D4 | Experiência recebida **não** é gravada na memória individual no 2+X; vira overlay somente-leitura (SemanticMemory / SemanticKnowledge). Remetentes da própria linhagem são excluídos do overlay. | Evitar contagem duplicada com a herança. |
| D5 | Filtro de publicação: só recompensa ≠ 0 ou consequências relevantes (colisão, item, porta, ativação); `discovery.known` e consequências de penalidades antigas deixam de gerar mensagem. | Evidência relevante, não movimento. |
| D6 | **Sensor de mapa individual** (20 entradas, derivado só do mapa individual): posição própria, extensão conhecida em 8 direções, densidade em 8 setores, visitas à célula atual, tamanho do mapa. Cache incremental, sem SQL por passo. | O cérebro passa a usar o próprio mapa. |
| D7 | Decisão sobre ofertas espaciais ganha entradas: presença, dx, dy, distância, "já conheço esta célula", fração de vizinhos desconhecidos, idade da oferta, nº de pendentes. A decisão é sobre a oferta que estava em vista (id guardado). Nenhum dado do mapa global. | Item 4. |
| D8 | **Planejamento integrado por intenção declarada pelo cérebro:** 1 saída neural `plan_mode` (explorar / seguir caminho conhecido-verificar / livre) + rumo da ação definem alvo e conhecimento do alvo **segundo o mapa individual**. Janela de 10 passos, replanejamento livre a qualquer momento. Avaliação por passo só com conhecimento do momento. | Item 5; não vira lista de tarefas. |
| D9 | Repetição improdutiva = ação sem célula inédita **para o indivíduo**, sem nova informação, sem coerência com plano de destino conhecido, e (a) parado sem comando ou (b) reentrada em célula visitada nos últimos 10 passos. Exploração de alvo desconhecido só vale se não for laço. Ação neutra/obstruída **zera** a sequência (exige 10 consecutivas comprovadas). Penalidade **-1**. | Item 6. |
| D10 | `penalty_regime`: `legacy` (padrão, preserva EXP-002/003/004 e testes) e `contextual` (EXP-005: sem -30 de repetição, sem -50, sem pressão de exploração, sem avisos coletivos correspondentes). +2 só na primeira descoberta global permanece. | Reprodutibilidade histórica + requisito. |
| D11 | **Descartada por decisão do usuário (2026-11-29):** EXP-003, EXP-004 e EXP-005 são apenas documentais e não existem no código. O executor não tem perfil de experimento; o usuário inicia o novo experimento por conta própria. Mantido apenas `main(argv)` e `--experiment-id` genérico (sem "EXP-003" fixo). | Item 7. |

## 3. Pacotes de trabalho (ordem de execução, um commit cada)

0. **Sincronizar:** `git fetch`, confirmar `main`, listar commits após `b3832925`, reexecutar auditoria dos arquivos listados acima; criar branch `feature/consolidacao-pre-exp005`.
1. **Identidade do experimento (reduzido):** runner com `main(argv)` e `--experiment-id`, sem referências a EXP-003/004/005 no código. Perfil EXP-005 descartado (D11).
2. **Penalidades contextuais** (`penalty_regime`, desligar regras antigas no regime contextual, ajuste da sequência neutra em `planning.py`).
3. **[CONCLUÍDO, CP-021] Mapa individual + sensor** (`engine/individual_map.py`, entradas no `observe`, tamanho de entrada/saída parametrizado, runner, `reset()`).
4. **[CONCLUÍDO, CP-022] Chat espacial enriquecido** (D7).
5. **[CONCLUÍDO em código, CP-023 a CP-025] Memória coletiva 2+X** (D1–D5: flags, depósito durável, ciclo arquivar→processar→limpar, linha de base no nascimento, overlays, hash estável).
6. **[CONCLUÍDO, CP-028] Planejamento contextual integrado** (D8–D9, resumo de planejamento no log de fim de vida).
7. **[CONCLUÍDO, CP-029] Observabilidade:** confirmar que o mapa global continua intacto; adicionar só diagnóstico individual complementar (células conhecidas por origem, penalidades contextuais) sem alterar a visualização da população.
8. **[CONCLUÍDO em código, CP-030 e CP-031] Testes de integração** (seção 4): todos os itens e o smoke escritos; execução real reservada à validação final.
9. **[CONCLUÍDO, CP-032] Documentação:** `docs/PROJECT.md` escrito; auditoria final com execução real segue para a validação final. Escopo original: `docs/PROJECT.md`, CHANGELOG, README, RESUME_SESSION, ROADMAP; relatório final com as 8 seções pedidas.

## 4. Matriz de testes de integração (usando `_make_life` e funções reais do runner)

| # | Verifica | Como |
|---|---|---|
| 1 | Publicação no 2+X | vida real em 2+X publica `transition-evidence`/`interaction-result` com recebimento em lote ativo |
| 2 | Antigas para recém-nascidos | morto publica → ciclo fecha (chat apagado) → recém-nascido sem pai vê a experiência |
| 3 | Coletivo × ofertas pendentes | oferta espacial não entra no depósito; pendente não é herdada nem consolidada |
| 4 | Herança espacial completa | avô → pai → filho: filho conhece células de toda a linhagem |
| 5 | Aceitar/ignorar | aceita: entra no mapa e é herdada; ignora: mapa intacto |
| 6 | Cérebro usa o mapa | entradas mudam com o mapa individual; saída muda; mapa global não é consultado |
| 7 | Planejamento na execução | vida real declara planos a cada 10 passos e avalia; replanejar é livre |
| 8 | Penalidade contextual | -1 só após 10 repetitivas; não pune revisita para verificar, retorno, região nova só para o indivíduo, troca de plano |
| 9 | B oculto | mudar B não altera nenhuma entrada neural; nenhum sensor de B |
| 10 | +2 só na 1ª descoberta global | dois indivíduos, mesma célula: +2 e depois 0 |
| + | Smoke do runner | 3 indivíduos, ≥100 rodadas, ID de teste (nunca o perfil EXP-005) |

Meta: os 264 testes atuais continuam passando; novos testes executados e registrados com o resultado real.

## 5. Riscos e pontos em aberto

- Contagem coletiva só de eventos relevantes não é igual à estimativa de `semantic-context` (que conta todos os passos): documentar o viés.
- Mudar o número de entradas/saídas da rede altera a compatibilidade com cérebros de experimentos anteriores (aceitável: EXP-005 começa do zero).
- Heurística de "repetição comprovada" (D9): aprovada pelo usuário em 2026-11-29 e implementada como módulo puro (`evolution/repetition.py`, CP-015). Falta ligá-la ao `EpisodeRunner` (pacote 6) e ao `penalty_regime` (D10).
- Custo por passo do sensor de mapa e do depósito: medir com um smoke curto (sem executar o EXP-005).
- Não há PR possível sem acesso ao GitHub: a entrega será branch + commits + patch/zip.

## 6. Critério de conclusão

Os 11 critérios do pedido original, mais: testes novos executados com resultado real, `git fetch` feito e comparado, e auditoria final sem pendências. O EXP-005 só será liberado por você.

---

## Fonte consolidada: `INTEGRACAO_PR17.md`

# Integração da PR #17

## Identificação

- Repositório: `Kyra2214/NeuralLinkGame`
- Pull request: [#17](https://github.com/Kyra2214/NeuralLinkGame/pull/17)
- Título: `feat: consolidate roadmap phases F1-F6`
- Branch de origem: `roadmap/f1-f6-implementation`
- Data da integração: 2026-12-05
- Estado integrado: o conteúdo existente da PR, sem implementar as melhorias ainda pendentes do roadmap

## Procedimento executado

1. Foi criada uma cópia limpa do repositório em `/home/ubuntu/neutrallinkgame-pr17`.
2. A PR #17 foi inspecionada quanto a estado, base, mergeabilidade, arquivos, commits e checks.
3. A suíte Python foi executada na cópia clonada antes da integração.
4. A PR, que estava como draft, foi marcada como pronta para revisão.
5. A PR foi mesclada na `main` usando merge commit, sem apagar a branch de origem.
6. Este registro foi adicionado depois da mesclagem para documentar o procedimento e o escopo.

## Conteúdo integrado

A PR consolida o estado atual das fases F1-F6, incluindo:

- resolução de contatos simultâneos nos limites do mundo e respectiva cobertura de testes;
- ajustes na física de colisões e na geometria de contato;
- câmera 2D para a visualização do mundo no Android;
- ajustes das telas de execução ao vivo e de teste de fases;
- contratos de componentes do indivíduo e auditoria do catálogo embutido;
- atualização do roadmap, da documentação de física e do ADR-002;
- testes Python e Android correspondentes às alterações.

## Validação

- Suíte Python local na cópia da PR: `648 passed, 14 subtests passed`.
- Check do GitHub Actions da PR: `Testes e APK debug` concluído com sucesso.
- Nenhuma melhoria adicional fora do estado atual da PR foi aplicada durante a integração.
