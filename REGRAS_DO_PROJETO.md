# Regras do Projeto NeuralLinkGame

Este documento define as regras fundamentais que orientam o comportamento dos indivíduos, a avaliação de desempenho e a evolução do NeuralLinkGame.

Estas regras são permanentes e devem ser respeitadas em todos os cenários, experimentos, implementações, testes e futuras alterações. Nenhuma otimização ou mecanismo auxiliar pode contradizê-las.

## 1. Missão sem pistas

- O indivíduo recebe uma missão ou objetivo. Ele deve concentrar seus esforços em encontrá-lo ou concluí-lo.
- Nunca fornecer ao indivíduo pistas sobre onde encontrar o objetivo, sua direção, distância, rota, posição, localização provável ou caminho correto.
- Não entregar mapas com a localização do objetivo, trajetórias prontas, coordenadas ocultas ou informações equivalentes.
- O indivíduo precisa descobrir por conta própria como cumprir a missão, usando suas capacidades, experiências e conhecimentos legitimamente disponíveis.
- Uma rota não é considerada errada apenas porque não levou diretamente ao objetivo. Como o indivíduo não conhece a localização do objetivo, explorar caminhos diferentes faz parte da busca.

## 2. Punições

As punições existem para desestimular comportamento improdutivo, não para impedir exploração legítima nem para ensinar uma rota.

### 2.1 Repetição improdutiva de célula: -30

A terceira entrada na mesma célula pode gerar a penalidade de **-30**, desde que o contexto confirme repetição improdutiva ou comportamento sem propósito.

**Proteção obrigatória:** não aplicar essa punição quando a repetição fizer parte de uma missão, plano coerente, tentativa legítima, desvio necessário, interação ou outra ação com finalidade identificável. A contagem de visitas, sozinha, não prova que o indivíduo está andando a esmo.

### 2.2 Inatividade: -50

Aplicar **-50** quando o indivíduo completar **10 passos consecutivos sem se movimentar e sem executar uma ação relevante**.

Movimento válido ou ação relevante interrompe a sequência. Não confundir espera necessária, interação ou execução de uma ação com inatividade improdutiva.

### 2.3 Repetição improdutiva contextual (D9): -1

Aplicar **-1 após 10 repetições improdutivas consecutivas comprovadas**, conforme a avaliação contextual do planejamento e do histórico recente.

- A avaliação deve considerar o que o indivíduo estava tentando fazer e o resultado das ações.
- Trocar de plano não transforma automaticamente uma sequência em comportamento produtivo nem apaga evidências de repetição improdutiva.
- Uma ação nova, descoberta, interação útil ou progresso coerente deve ser considerada na avaliação.
- Nunca punir apenas por explorar uma região, escolher uma direção diferente ou não encontrar imediatamente a missão.

### 2.4 Pressão por ausência de descoberta global: -10

A pressão de exploração aplica **-10 por intervalo configurado sem uma nova descoberta global válida**, respeitando a janela inicial de tolerância definida pelo mecanismo.

O indivíduo nasce com o conhecimento espacial herdado. Portanto, visitar uma área já conhecida pela memória coletiva não é uma descoberta global nova. A pressão serve para estimular novas descobertas para a população, sem revelar ao indivíduo onde elas estão.

### 2.5 Limites das punições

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

## 4. Prioridade: missão e pesquisa

- A missão principal é o foco prioritário do indivíduo. Ele deve concentrar seus esforços em cumpri-la.
- A pesquisa e a exploração não podem ser abandonadas. O indivíduo também deve produzir conhecimento e descobertas novas para si e para a população.
- Missão e pesquisa devem coexistir: pesquisar não pode apagar a missão principal, e perseguir a missão não deve bloquear toda exploração e produção de conhecimento.
- O equilíbrio entre as duas atividades deve surgir das capacidades de planejamento, decisão, aprendizagem e evolução do indivíduo, sem fornecer pistas sobre a localização do objetivo.
- Uma tentativa legítima de cumprir a missão não pode ser tratada automaticamente como andar a esmo só porque não gerou uma descoberta global naquele momento.

## 5. Regra de obediência permanente

As quatro regras anteriores são obrigatórias em todo o projeto:

1. Missão sem pistas.
2. Punições somente para comportamentos improdutivos comprovados e com as proteções contextuais descritas.
3. Bônus de descoberta global concedidos uma única vez ao primeiro descobridor.
4. Missão como prioridade, mantendo pesquisa e exploração ativas.

Toda implementação, refatoração, experimento, teste, documentação e decisão técnica deve respeitar essas regras. Se o código atual, um teste ou uma proposta entrar em conflito com elas, o conflito deve ser registrado e corrigido. Não alterar silenciosamente as regras para acomodar uma implementação.

## Como usar este documento

Este arquivo é a referência normativa das regras fundamentais do NeuralLinkGame. Consulte-o antes de alterar pontuação, punições, bônus, planejamento, exploração, percepção, memória herdada, seleção ou avaliação dos indivíduos.

Quando uma regra precisar mudar, a mudança deve ser solicitada e aprovada explicitamente pelo responsável pelo projeto, registrada neste documento e acompanhada de testes e atualização do histórico.
