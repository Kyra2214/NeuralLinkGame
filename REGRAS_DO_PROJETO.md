# Regras do Projeto NeuralLinkGame

Este documento define as regras fundamentais que orientam o comportamento dos indivíduos, a avaliação de desempenho e a evolução do NeuralLinkGame.

Estas regras são permanentes e devem ser respeitadas em todos os cenários, experimentos, implementações, testes e futuras alterações. Nenhuma otimização ou mecanismo auxiliar pode contradizê-las.

## 1. Missão sem pistas

- O indivíduo recebe uma missão ou objetivo, mas a missão não define nem limita o processo de exploração.
- **A exploração é o eixo central do comportamento do indivíduo.** É explorando, investigando e produzindo conhecimento que ele amplia a compreensão do mundo e pode descobrir como cumprir a missão.
- No cenário A→B, B continua sendo a missão principal e o objetivo final, mas não é o foco usado para orientar, medir ou julgar cada ação exploratória. B só pode aparecer como consequência do processo de exploração, nunca como uma pista que conduza esse processo.
- Nunca fornecer ao indivíduo pistas sobre onde encontrar o objetivo, sua direção, distância, rota, posição, localização provável ou caminho correto.
- Não entregar mapas com a localização do objetivo, trajetórias prontas, coordenadas ocultas ou informações equivalentes.
- O indivíduo precisa descobrir por conta própria como cumprir a missão, usando suas capacidades, experiências e conhecimentos legitimamente disponíveis.
- Uma rota não é considerada errada apenas porque não levou diretamente ao objetivo. Como o indivíduo não conhece a localização do objetivo, explorar caminhos diferentes faz parte da busca.

## 2. Punições

As punições existem para desestimular comportamento improdutivo, não para impedir exploração legítima nem para ensinar uma rota.

### 2.1 Terceira entrada na mesma célula: penalidade suspensa

A penalidade histórica de **-30** pela terceira entrada na mesma célula está suspensa definitivamente. A terceira entrada, por si só, nunca gera `-30`, em nenhum regime atual.

Reentradas e ciclos podem ser observados como evidência para a avaliação contextual D9, mas não substituem essa avaliação. Contagem de visitas, repetição de célula ou saldo de pontuação, isoladamente, não provam comportamento improdutivo.

### 2.2 Inatividade: -50

No regime em que essa penalidade está habilitada, aplicar **-50** quando o indivíduo completar **10 passos consecutivos sem movimento e sem ação relevante**. A implementação mede o deslocamento efetivo e a ação física; uma saída pequena só conta como inatividade quando permanece dentro dos limiares operacionais do executor.

Movimento válido interrompe a sequência. Também interrompem a sequência, mesmo sem deslocamento, ações relevantes atribuídas ao próprio indivíduo, incluindo `item.collected`, `door.opened`, `entity.activated` e `objective.completed`. Não classificar espera necessária, interação ou execução de ação válida como inatividade.

### 2.3 Repetição improdutiva contextual (D9): -1

Aplicar **-1 após 10 repetições improdutivas consecutivas comprovadas**, conforme a avaliação contextual do planejamento e do histórico recente.

- A avaliação deve considerar o que o indivíduo estava tentando fazer e o resultado das ações.
- Trocar de plano não transforma automaticamente uma sequência em comportamento produtivo nem apaga evidências de repetição improdutiva.
- Uma ação nova, descoberta, interação útil ou progresso coerente deve ser considerada na avaliação.
- Nunca punir apenas por explorar uma região, escolher uma direção diferente ou não encontrar imediatamente a missão.

### 2.4 Pressão por ausência de descoberta global: -10

No regime em que essa pressão está habilitada, o executor A→B tolera os primeiros **100 passos** sem descoberta própria; sem uma nova descoberta global válida, a primeira cobrança ocorre no passo **150** e as seguintes a cada intervalo de **50 passos** por padrão, com **-10** por limiar. Uma descoberta própria reinicia o contador individual.

O indivíduo nasce com conhecimento espacial herdado. Visitar uma área já conhecida pela memória coletiva não é uma nova descoberta global. A pressão estimula novas descobertas para a população, sem revelar ao indivíduo onde elas estão. Ela é diferente da inatividade: pode ocorrer enquanto há movimento ou outras ações, e não prova que o indivíduo ficou parado ou agiu sem propósito. Exploração legítima, investigação e interações relevantes não recebem uma penalidade contextual D9 apenas por não produzirem uma descoberta global imediata; a aplicação desta pressão segue o regime explicitamente configurado.

### 2.5 Sensores e informações privilegiadas sobre B

A missão pode ser conhecida pelo motor para avaliar conclusão, mas o indivíduo não recebe direção, distância, posição, coordenadas ou rota para B. `goal_vector` não integra os sensores padrão do agente nem do corpo retangular. Uma fase pode configurar `goal_vector` explicitamente em `metadata.agent_sensors`; essa exceção precisa ser explícita e não altera o comportamento padrão. No executor A→B, sensores e raios também são sanitizados para não entregar B ao cérebro.

### 2.6 Ranking evolutivo

O modo histórico `ranking_mode="score"` continua sendo o padrão e usa o score acumulado como critério primário. O modo opt-in `ranking_mode="stable"` usa a chave reavaliável baseada em conclusão, evidências individuais, células distintas e custos locais; não usa proximidade espacial, distância, direção ou aproximação de B. O campo compatível `progress` nesse contrato representa somente a conclusão binária da missão (`0.0` ou `1.0`). Métricas espaciais de laboratório, quando exibidas como diagnóstico separado, não são critério automático de seleção.

### 2.7 Limites das punições

- Não existe punição por “caminho errado” quando o indivíduo não recebeu a localização do objetivo.
- Colisão física, por si só, não significa erro de caminho.
- Não aplicar punição por falta de descoberta global como se fosse prova de que o indivíduo ficou parado ou andou sem propósito. São avaliações diferentes.
- Não duplicar punições pelo mesmo comportamento sem uma justificativa independente e documentada.
- Nenhuma punição pode ser aplicada sem que sua condição e evidência estejam identificadas.

## 3. Bônus

### 3.1 Primeira descoberta global: +2

Conceder **+2** ao indivíduo responsável pela primeira descoberta global válida de uma informação ou célula ainda não registrada pela memória coletiva.

A recompensa pertence ao primeiro descobridor reconhecido pela classificação global.

### 3.2 Descoberta já conhecida: 0

Uma informação que já existe na memória coletiva concede **0** pontos de descoberta. O indivíduo pode utilizá-la como conhecimento herdado, mas não recebe novamente o bônus global por redescobri-la.

### 3.3 Conclusão da missão

Concluir a missão deve ser reconhecido como sucesso do objetivo e registrado nas métricas e no resultado do episódio. Não inventar uma quantidade adicional de pontos por conclusão: qualquer bônus numérico específico de conclusão precisa ser definido expressamente e documentado antes de ser implementado.

## 4. Prioridade: exploração como processo central; missão como objetivo final

- **A exploração é a atividade central do sistema e o foco da avaliação do comportamento dos indivíduos.** O indivíduo deve explorar, investigar, testar possibilidades e produzir conhecimento.
- No cenário A→B, encontrar B continua sendo a missão principal e o resultado final desejado. Porém, B não é o centro da lógica de exploração nem uma referência para classificar trajetórias, escolhas ou ações como certas ou erradas.
- A descoberta de B deve emergir do conhecimento produzido pela exploração. Não orientar o indivíduo em direção a B, não fornecer pistas e não transformar a ausência de sucesso na missão em evidência de exploração improdutiva.
- A exploração pode ser válida mesmo quando não gera imediatamente uma descoberta global ou não aproxima o indivíduo de uma conclusão observável da missão.
- Como os indivíduos nascem com o mapa e o conhecimento espacial herdados, a avaliação deve considerar o que fazem com esse conhecimento e se suas ações constituem investigação, descoberta, teste ou contribuição exploratória. Não presumir que toda área visitada é nova, nem que a falta de descoberta imediata significa andar a esmo.
- O conhecimento produzido pela exploração deve ampliar a memória coletiva e estar disponível conforme as regras de herança e memória do projeto.
- Uma tentativa legítima de exploração nunca pode ser penalizada apenas porque não encontrou B. Comportamento improdutivo exige evidência própria e contextual, independente do sucesso da missão.

## 5. Regra de obediência permanente

As quatro regras anteriores são obrigatórias em todo o projeto:

1. Missão sem pistas.
2. Punições somente para comportamentos improdutivos comprovados e com as proteções contextuais descritas.
3. Bônus de descoberta global concedidos uma única vez ao primeiro descobridor.
4. Exploração como processo central, mantendo a missão principal como objetivo final sem usá-la para julgar a exploração.

Toda implementação, refatoração, experimento, teste, documentação e decisão técnica deve respeitar essas regras. Se o código atual, um teste ou uma proposta entrar em conflito com elas, o conflito deve ser registrado e corrigido. Não alterar silenciosamente as regras para acomodar uma implementação.

## Como usar este documento

Este arquivo é a referência normativa das regras fundamentais do NeuralLinkGame. Consulte-o antes de alterar pontuação, punições, bônus, planejamento, exploração, percepção, memória herdada, seleção ou avaliação dos indivíduos.

Quando uma regra precisar mudar, a mudança deve ser solicitada e aprovada explicitamente pelo responsável pelo projeto, registrada neste documento e acompanhada de testes e atualização do histórico.
