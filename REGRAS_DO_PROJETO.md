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

## 4. Prioridade: exploração como processo central; missão como objetivo final

- **A exploração é a atividade central do sistema e o foco da avaliação do comportamento dos indivíduos.** O indivíduo deve explorar, investigar, testar possibilidades e produzir conhecimento.
- No cenário A→B, encontrar B continua sendo a missão principal e o resultado final desejado. Porém, B não é o centro da lógica de exploração nem uma referência para classificar trajetórias, escolhas ou ações como certas ou erradas.
- A descoberta de B deve emergir do conhecimento produzido pela exploração. Não orientar o indivíduo em direção a B, não fornecer pistas e não transformar a ausência de sucesso na missão em evidência de exploração improdutiva.
- A exploração pode ser válida mesmo quando não gera imediatamente uma descoberta global ou não aproxima o indivíduo de uma conclusão observável da missão.
- Como os indivíduos nascem com o mapa e o conhecimento espacial herdados, a avaliação deve considerar o que fazem com esse conhecimento e se suas ações constituem investigação, descoberta, teste ou contribuição exploratória. Não presumir que toda área visitada é nova, nem que a falta de descoberta imediata significa andar a esmo.
- O conhecimento produzido pela exploração deve ampliar a memória coletiva e estar disponível conforme as regras de herança e memória do projeto.
- Uma tentativa legítima de exploração nunca pode ser penalizada apenas porque não encontrou B. Comportamento improdutivo exige evidência própria e contextual, independente do sucesso da missão.

## 5. Nascimento escalonado e reposição de indivíduos

O nascimento dos indivíduos da população segue um escalonamento automático e obrigatório. O intervalo padrão é de **5 ticks globais** e não é configurável pelo usuário.

### 5.1 Nascimento da população inicial

- O primeiro indivíduo nasce no início da geração (tick 0).
- Os demais indivíduos da população inicial nascem em sequência, respeitando intervalos de 5 ticks globais entre nascimentos: por exemplo, ticks 0, 5, 10, 15 e assim por diante.
- O escalonamento pertence à geração inteira. Não usar o relógio individual de cada episódio para calcular os intervalos.

### 5.2 Reposição após morte

- Quando **um único indivíduo** morre em determinado tick, seu substituto deve nascer em seguida, sem aguardar o intervalo de 5 ticks.
- Quando **dois ou mais indivíduos morrem no mesmo tick**, as reposições entram no escalonamento: o primeiro substituto nasce em seguida e os demais nascem com intervalos de 5 ticks globais entre si.
- Exemplo: cinco mortes simultâneas geram cinco reposições. A primeira nasce imediatamente após o processamento das mortes; as quatro restantes são distribuídas, uma a cada 5 ticks.
- Mortes ocorridas em ticks diferentes são processadas como eventos distintos. Não agrupar mortes de ticks diferentes como se fossem simultâneas.

### 5.3 Integridade do ciclo de vida

- O sistema deve registrar mortes e agendar reposições sem duplicar vagas, perder indivíduos ou criar mais indivíduos que o tamanho definido para a população.
- Indivíduos aguardando nascimento são **pendentes**, não indivíduos ativos, mortos ou episódios concluídos.
- A geração não pode ser encerrada enquanto houver indivíduos ativos ou nascimentos/reposições pendentes.
- O escalonador deve usar um único relógio global de ticks da geração e processar deterministicamente mortes, reposições imediatas e fila de nascimentos.
- O nascimento não pode conceder ao indivíduo informação privilegiada sobre a missão, o objetivo ou o caminho até ele. As regras de percepção, memória e herança continuam integralmente válidas.
- O intervalo de 5 ticks é uma regra padrão do sistema, não um parâmetro de configuração da fase ou do experimento.

## 6. Regra de obediência permanente

As cinco regras anteriores são obrigatórias em todo o projeto:

1. Missão sem pistas.
2. Punições somente para comportamentos improdutivos comprovados e com as proteções contextuais descritas.
3. Bônus de descoberta global concedidos uma única vez ao primeiro descobridor.
4. Exploração como processo central, mantendo a missão principal como objetivo final sem usá-la para julgar a exploração.
5. Nascimento escalonado e reposição de indivíduos conforme a regra da seção 5.

Toda implementação, refatoração, experimento, teste, documentação e decisão técnica deve respeitar essas regras. Se o código atual, um teste ou uma proposta entrar em conflito com elas, o conflito deve ser registrado e corrigido. Não alterar silenciosamente as regras para acomodar uma implementação.

## Como usar este documento

Este arquivo é a referência normativa das regras fundamentais do NeuralLinkGame. Consulte-o antes de alterar pontuação, punições, bônus, planejamento, exploração, percepção, memória herdada, seleção ou avaliação dos indivíduos.

Quando uma regra precisar mudar, a mudança deve ser solicitada e aprovada explicitamente pelo responsável pelo projeto, registrada neste documento e acompanhada de testes e atualização do histórico.
