# Ciclo de vida do experimento A-B

A implementação do experimento está sendo dividida em etapas para manter a
semântica das regras verificável.

## Regras confirmadas

- Cinco indivíduos ativos em paralelo.
- Cada vida começa com pontuação de sobrevivência 0.
- A vida termina quando a pontuação chega a -30 ou menos, ou quando completa
  1.000 passos individuais, o que ocorrer primeiro.
- A chegada ao ponto B prevalece sobre uma condição de morte ocorrida no mesmo
  passo.
- Um substituto deve nascer no ponto A e consultar a memória coletiva acumulada.
- O experimento só termina quando um indivíduo alcançar B.
- 300 passos retos é a referência geométrica ideal, não uma rota ensinada.

## Etapa 1: política de encerramento

O módulo `neural_link_game.evolution.lifecycle` define uma política pura e
determinística para avaliar as condições de fim de vida. Ela distingue
pontuação, passos individuais e vitória, e prioriza a vitória quando eventos
coincidem.

Esta etapa **não implementa ainda** o despachante contínuo de cinco indivíduos,
o renascimento automático, nem a gravação de toda transição na memória
coletiva. Esses componentes precisam ser integrados nas próximas etapas antes
de executar o experimento completo.

## Próximas etapas

1. Integrar a política ao avanço individual em `PopulationRunner`.
2. Ao morrer, finalizar e persistir a experiência completa sem apagar registros.
3. Criar substituto em A e manter cinco indivíduos ativos.
4. Garantir que os substitutos consultem a memória coletiva e episódica anterior.
5. Interromper globalmente a população quando qualquer indivíduo alcançar B.
6. Testar a integração e executar o experimento no Termux.

## Validação

Os testes unitários da política estão em
`tests/test_individual_lifecycle.py`. Ainda precisam ser executados no ambiente
local do projeto; nenhum resultado de teste é declarado nesta etapa.
