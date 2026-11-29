# Comportamento do Indivíduo e Regras de Sobrevivência

## Propósito

Este documento registra a visão de comportamento autônomo do indivíduo no NeuralLinkGame e uma proposta de experimento futuro usando Pokémon FireRed como ambiente de avaliação.

A regra dada ao agente deve ser mínima: **alcance o objetivo final**. O agente não recebe um roteiro, uma lista de estratégias ou instruções específicas sobre como progredir. Ele precisa descobrir relações entre observações, ações e consequências por experiência própria.

Este documento é uma especificação conceitual. Os exemplos e regras abaixo **não significam que o experimento Pokémon ou todos esses mecanismos já estejam implementados**.

## 1. Princípio fundamental: uma única regra

No experimento Pokémon FireRed, a única instrução de objetivo será:

> Derrote a Elite dos 4 e conclua o jogo no menor tempo possível.

O agente não será instruído a:
- capturar Pokémon;
- treinar ou evoluir em locais específicos;
- escolher integrantes ou tipos para a equipe;
- comprar poções ou outros itens;
- seguir rotas determinadas;
- enfrentar ou evitar espécies específicas;
- usar uma sequência de golpes ou uma estratégia de batalha predefinida.

Essas possibilidades fazem parte do ambiente a ser descoberto. O agente deverá observar o estado do jogo, experimentar ações, registrar consequências e construir conhecimento útil para atingir o objetivo.

## 2. Pontuação e sobrevivência

A proposta estabelece um limite de sobrevivência:

- O indivíduo acompanha uma pontuação durante sua tentativa.
- Ao atingir **-30 pontos ou menos**, o indivíduo é eliminado.
- A eliminação encerra a vida daquele indivíduo, mas não apaga as experiências registradas.
- Um novo indivíduo nasce e continua o experimento com acesso ao conhecimento acumulado pelas gerações anteriores.

O valor -30 é o limite de eliminação definido para este experimento. A pontuação inicial e os valores exatos de cada evento deverão ser calibrados e documentados antes da implementação, sem inventar penalidades que distorçam o aprendizado.

## 3. Progresso real versus desperdício

A avaliação deve considerar as consequências observáveis das ações, e não classificar ações pelo nome ou por regras específicas de Pokémon.

Exemplos conceituais:

- Derrotar um Pokémon fraco pode ser útil no começo, se isso produzir experiência suficiente para o custo e o risco.
- Repetir muitas batalhas contra adversários que concedem pouca experiência, quando existem alternativas melhores já descobertas, pode indicar baixa eficiência.
- Andar repetidamente em círculos sem descobrir algo, aproximar-se do objetivo ou produzir outro progresso mensurável pode ser identificado como comportamento improdutivo.
- Repetir uma ação não é automaticamente ruim. Se ela continuar produzindo progresso relevante, como experiência necessária para evoluir, não deve receber penalidade apenas por ser repetida.
- Uma batalha mais difícil pode oferecer mais experiência, mas também pode consumir mais recursos ou aumentar o risco de derrota. O agente precisa aprender a avaliar o resultado completo.

A avaliação de eficiência pode considerar, quando o ambiente disponibilizar esses dados:
- progresso obtido;
- tempo ou quantidade de passos gastos;
- recursos consumidos;
- dano recebido e risco assumido;
- repetição de estados sem mudança relevante;
- proximidade do objetivo final.

Não se deve presumir que o agente conhece conceitos como nível, experiência, espécie, tipo ou eficiência. Esses são conceitos humanos para descrever os dados do ambiente. O agente deve poder descobrir regularidades a partir das observações e consequências disponíveis.

## 4. Aprendizado entre gerações

A morte do indivíduo não pode significar perda do aprendizado.

O novo indivíduo deve herdar acesso à memória acumulada, incluindo:

- experiências bem-sucedidas;
- tentativas malsucedidas;
- erros e suas consequências;
- ações improdutivas já identificadas;
- estratégias que produziram progresso;
- contextos em que uma descoberta foi observada;
- evidências que confirmem, contradigam ou limitem uma descoberta.

Exemplos:
- Se uma geração andou em círculos e isso reduziu sua pontuação, a geração seguinte deve poder consultar essa experiência.
- Se uma geração repetiu batalhas de baixo retorno e gastou tempo sem progresso eficiente, esse histórico deve permanecer disponível.
- Se uma geração descobriu uma forma eficiente de obter experiência, a descoberta também deve ser preservada.
- Se uma estratégia funcionou em determinado contexto, mas falhou em outro, ambas as evidências devem permanecer registradas. Uma experiência não deve ser transformada automaticamente em regra universal.

A memória coletiva deve preservar a origem e o contexto das evidências. O conhecimento não deve ser apagado porque seu autor morreu, foi eliminado ou teve uma pontuação ruim.

## 5. O que é herdado

A herança entre gerações deve priorizar o **conhecimento adquirido**, e não apenas copiar cegamente o comportamento do indivíduo anterior.

O indivíduo recém-nascido deve ter acesso às memórias e evidências das gerações anteriores, inclusive as negativas. Assim, poderá reconhecer padrões de erro, reavaliar descobertas e testar alternativas.

A memória deve distinguir:
- observação: o que foi percebido;
- ação: o que o indivíduo fez;
- consequência: o que mudou depois da ação;
- contexto: em que situação ocorreu;
- avaliação: qual progresso, custo ou penalidade foi observado;
- confiança: quanta evidência sustenta aquela descoberta.

A herança não deve obrigar o novo indivíduo a repetir uma ação só porque ela foi registrada. O conhecimento serve para orientar novas experiências, não para retirar sua capacidade de experimentar.

## 6. Ciclo de vida das gerações

1. Um indivíduo nasce e recebe o objetivo único.
2. Observa o ambiente e escolhe ações usando suas capacidades disponíveis.
3. Recebe consequências e atualiza sua experiência e pontuação.
4. Registra sucessos, erros e descobertas com seus contextos.
5. Se alcançar o objetivo, o experimento registra a conclusão e o tempo/eficiência da tentativa.
6. Se atingir -30 pontos ou menos, o indivíduo é eliminado.
7. Um novo indivíduo nasce com acesso à memória coletiva preservada.
8. O ciclo continua até que o objetivo final seja alcançado ou o experimento seja encerrado por uma condição externa definida.

## 7. Critérios de avaliação do experimento Pokémon

O resultado principal será a conclusão do jogo, derrotando a Elite dos 4. Entre execuções bem-sucedidas, o tempo para concluir será usado para comparar eficiência.

Também devem ser registrados:
- número de gerações e indivíduos;
- pontuação e motivo de eliminação de cada indivíduo;
- progresso alcançado por geração;
- duração e quantidade de ações por tentativa;
- evolução do desempenho ao longo das gerações;
- descobertas herdadas e evidências que as sustentam;
- comportamentos improdutivos identificados;
- estratégias que foram revistas após evidências contrárias.

A avaliação não deve premiar simplesmente a repetição de ações, nem penalizar automaticamente atividades repetitivas que ainda gerem progresso útil.

## 8. Limites e decisões ainda pendentes

Antes da implementação, será necessário definir:
- como o ambiente de jogo será conectado e quais observações e ações estarão disponíveis;
- como medir progresso sem inserir conhecimento específico de Pokémon na inteligência;
- como detectar ciclos e repetição sem confundir exploração legítima com desperdício;
- como calcular recompensas e penalidades de forma proporcional às consequências;
- como persistir e consultar a memória coletiva entre indivíduos e execuções;
- como garantir que a comparação de tempo seja reproduzível e justa;
- como tratar situações em que o agente não consegue avançar ou o ambiente encerra a execução.

Os valores detalhados de recompensa e penalidade, além do limite de eliminação já definido de -30, permanecem decisões de projeto a validar. Não devem ser tratados como implementação existente.

## Princípio de encerramento

**O indivíduo pode morrer. A experiência não.**

O agente recebe um objetivo, interage com um mundo desconhecido e aprende com as consequências. Cada geração continua a exploração com acesso ao histórico completo, incluindo os erros que custaram pontos e as descobertas que aproximaram o grupo do objetivo.

## 9. Conhecimento coletivo com múltiplas soluções

A memória coletiva não deve guardar apenas uma resposta ou uma estratégia obrigatória para cada desafio. **O mesmo objetivo pode ter várias soluções descobertas por indivíduos diferentes**, e todas devem poder coexistir no conhecimento da população.

### Exemplo conceitual: derrotar Brock em Pokémon FireRed

1. Um indivíduo chega ao ginásio de Brock e observa os Pokémon utilizados, seus níveis, tipos, golpes e o resultado dos combates.
2. Ele compartilha essas observações com a memória coletiva. Outros indivíduos podem consultar esse conhecimento antes de chegarem ao ginásio.
3. Um segundo indivíduo interpreta as informações, experimenta possibilidades por conta própria, captura um Mankey e descobre que consegue utilizá-lo para vencer Brock. Registra as ações, os golpes utilizados, o resultado, os custos e o contexto.
4. Um terceiro indivíduo descobre outra solução usando Squirtle e golpes de Água. Também registra e compartilha sua experiência.
5. A população passa a conhecer pelo menos dois caminhos possíveis para o mesmo objetivo: uma estratégia baseada em Mankey e outra baseada em Squirtle.

O objetivo continua sendo derrotar Brock. Nenhum indivíduo recebe a ordem de capturar Mankey ou escolher Squirtle. Essas estratégias são descobertas, não instruções pré-programadas.

### Regras para representar as descobertas

- **Várias soluções coexistem:** uma descoberta nova não substitui automaticamente uma estratégia anterior.
- **Origem preservada:** cada experiência mantém a identificação do indivíduo que a descobriu e sua linhagem.
- **Evidência, não slogan:** registrar somente "Mankey vence Brock" é insuficiente. A memória deve preservar o contexto, a equipe, os níveis observados, os golpes e as consequências relevantes.
- **Resultados podem divergir:** uma estratégia pode funcionar em uma situação e falhar em outra. As duas experiências permanecem disponíveis, com seus contextos.
- **Comparação sem imposição:** a população pode comparar tempo, risco, recursos consumidos, preparação e taxa de sucesso, mas a memória não deve transformar automaticamente a estratégia mais bem avaliada em uma ordem obrigatória.
- **Descoberta independente:** um indivíduo pode encontrar uma solução diferente mesmo quando já existem soluções conhecidas.
- **Revisão contínua:** novas evidências podem aumentar, reduzir ou limitar a confiança atribuída a uma estratégia, sem apagar seu histórico.
- **Compartilhamento não é recompensa repetida:** consultar ou reutilizar uma descoberta coletiva não deve conceder novamente a recompensa de descoberta ao indivíduo. O resultado da tentativa individual continua sendo avaliado separadamente.

### Estrutura conceitual de uma estratégia descoberta

Uma estratégia deve ser armazenada como uma experiência contextualizada, contendo, quando disponível:

- objetivo ou desafio ao qual se aplica;
- sequência de ações observadas, sem tratá-la como roteiro obrigatório;
- estado e contexto do ambiente;
- recursos, personagens, Pokémon, níveis e habilidades envolvidos;
- indivíduo e linhagem de origem;
- resultado: sucesso, falha ou resultado inconclusivo;
- tempo, passos, riscos e recursos consumidos;
- evidências que confirmam ou contradizem a estratégia;
- quantidade de tentativas e grau de confiança.

### Princípio de autonomia

A memória coletiva oferece possibilidades e evidências. Cada indivíduo interpreta essas informações e escolhe o que fazer. Ele pode seguir uma estratégia conhecida, combinar partes de estratégias diferentes, testar uma alternativa ou ignorar temporariamente uma recomendação.

**A população compartilha o que aprendeu; não compartilha uma obrigação de agir.**

Esse princípio deve valer não apenas para Pokémon ou para batalhas contra líderes de ginásio, mas também para mapas com bifurcações, obstáculos, recursos, inimigos, ferramentas, enigmas e objetivos dependentes de várias etapas. A arquitetura de memória deve ser independente do formato do ambiente e permitir múltiplas soluções para o mesmo objetivo.

Este mecanismo é uma especificação conceitual para evolução futura. Não significa que o compartilhamento completo de estratégias, sua avaliação comparativa ou a integração com Pokémon FireRed já estejam implementados.

