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


## Etapa 2: feedback de progresso e executor contínuo

Implementação adicionada em 2026-11-29:

- Cada passo vale **+1** quando a distância euclidiana até B diminui; caso contrário,
  vale **-1**. A comparação usa a posição anterior e a posição resultante do passo.
- O feedback é registrado no histórico do `ScoreTracker` como
  `progress.feedback` e entra na recompensa da transição episódica.
- A política de vida encerra o episódio em `score_floor` ao chegar a -30 ou em
  `step_limit` ao completar 1.000 passos. A chegada continua tendo prioridade.
- O novo executor `run_a_to_b_population` mantém cinco vidas ativas. Quando uma
  termina, salva o episódio e cria imediatamente um substituto em A.
- O banco episódico é compartilhado entre as vidas. O replay pode consultar
  transições positivas de episódios encerrados por falha, sem exigir que o
  episódio anterior tenha vencido. Transições com recompensa negativa são
  preservadas no banco, mas não são reproduzidas como ações recomendadas.
- A memória coletiva e a memória episódica são persistidas em SQLite. Os bancos
  ficam no diretório local de artefatos, não dentro do repositório Git.
- O limite global de execução é opcional. Sem ele, o executor continua até a
  primeira vitória; pode ser interrompido manualmente.

### Comando de execução no Termux

```bash
cd ~/NeuralLinkGame-git
git pull --ff-only origin main
export PYTHONPATH=src
python -m pytest tests/test_progress_feedback.py tests/test_individual_lifecycle.py -v
python -m neural_link_game.examples.run_a_to_b_population --seed 7
```

Para uma execução limitada de diagnóstico, pode-se acrescentar
`--max-population-steps 10000`. Esse limite é externo e não substitui os limites
de vida de cada indivíduo.

### Limites conhecidos desta etapa

O replay episódico usa correspondência exata de observação por padrão
(`maximum_state_distance=0.0`). Isso é conservador e pode fazer com que poucas
transições sejam reutilizadas. O banco guarda experiências positivas e negativas;
o mecanismo atual só seleciona transições com recompensa não negativa para
reprodução. Isso não equivale ainda a aprendizado dos pesos da rede, reprodução
genética ou uma política geral capaz de abstrair estados semelhantes.

**Validação pendente:** os novos testes e a execução contínua ainda precisam ser
rodados no Termux. Nenhum resultado de execução é declarado nesta atualização.
