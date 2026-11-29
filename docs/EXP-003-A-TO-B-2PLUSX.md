# EXP-003: A → B com arquitetura 2+X

## Finalidade

Registro documental do terceiro experimento A→B. Este documento preserva apenas observações e conclusões úteis para comparação e planejamento. **Nenhum banco, habilidade, descoberta, evidência, mensagem ou memória deste experimento deve ser carregado em experimentos futuros.**

## Configuração

- Objetivo: encontrar B partindo de A.
- Arquitetura de memória: 2+X.
- População ativa: 5 indivíduos.
- Limite global: 5.000 rodadas da população.
- Limite de vida: 400 passos por indivíduo.
- Limite de pontuação para eliminação: -30.
- Ambiente: mapa A→B de 400 × 400.
- Resultado: B não foi encontrado durante esta execução.

## Resultado observado

- 5.000 rodadas globais concluídas.
- 81 vidas criadas.
- 76 vidas encerradas.
- 5 indivíduos ainda ativos no encerramento da execução.
- Houve indivíduos com exploração e pontuações elevadas, enquanto outros permaneceram com pouca descoberta pontuável.
- O comportamento foi heterogêneo entre indivíduos e linhagens.

Os valores de descobertas apresentados nos relatórios eram incrementos por intervalo, não necessariamente totais acumulados. Pontuação, células novas, descobertas e deslocamento são métricas diferentes e não devem ser tratadas como equivalentes.

## Observações sobre a memória

A inspeção do banco durante a análise identificou registros de consolidação das vidas encerradas e dados locais nos bancos dos cinco indivíduos ativos. A integridade SQLite foi reportada como íntegra na inspeção.

O mecanismo `LearningMemoryRepository` registra associações entre contexto sensorial, vetor de ação e consequências/recompensas. Contextos são assinados após arredondamento dos valores sensoriais; ações são registradas com duas casas decimais. Padrões podem ser validados após pelo menos três sucessos e mais sucessos que falhas.

O sensor de habilidades consulta padrões validados e fornece sinais relacionados à confiança e à ação ao sistema sensorial do indivíduo. Isso estabelece um caminho de informação entre memória e rede neural, mas não demonstra, por si só, quanto esses sinais influenciaram as decisões ou o resultado global.

Um padrão observado no banco possuía 258 registros positivos e nenhuma falha. Esses registros não devem ser interpretados automaticamente como 258 experimentos independentes: podem representar ocorrências repetidas do mesmo contexto e ação.

## Hipóteses e limites

- A diferença de comportamento entre indivíduos pode estar relacionada a oportunidades de exploração, contexto inicial, memória e variação das redes. A causa não foi isolada.
- Foi relatada percepção de execução significativamente mais rápida em relação a uma execução anterior, mas não houve benchmark controlado. Não atribuir o ganho exclusivamente à arquitetura 2+X.
- A ausência de descoberta de B não permite concluir que indivíduos estavam tomando decisões erradas com base na posição oculta de B. A posição e a direção de B não fazem parte do conhecimento disponível aos indivíduos.
- Este experimento não demonstra, isoladamente, aprendizagem geral, superioridade de uma linhagem ou eficácia causal da memória de habilidades.

## Uso como referência

Este documento pode orientar perguntas, métricas e desenho de experimentos posteriores. Não é uma fonte de memória para os agentes.

**Regra de isolamento:** cada experimento novo começa com bancos e memória vazios. Não importar bancos SQLite, heranças, habilidades, descobertas, evidências, mensagens, logs de execução ou estados individuais de EXP-003. Somente documentação humana de observações pode servir como referência de planejamento.

## Encerramento

EXP-003 cumpriu sua função exploratória: permitiu observar a arquitetura 2+X com cinco indivíduos e identificar aspectos do mecanismo de memória que merecem avaliação futura. O objetivo A→B não foi concluído nesta execução.
