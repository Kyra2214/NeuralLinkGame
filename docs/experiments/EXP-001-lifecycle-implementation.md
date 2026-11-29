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

A política foi integrada ao ciclo de passo de `EpisodeRunner`. O executor dedicado
mantém cinco vidas ativas, persiste cada episódio encerrado e cria um substituto
no ponto A. A primeira vitória encerra o experimento inteiro.

## Etapas seguintes

1. Validar os testes de feedback e consulta entre vidas no Termux.
2. Executar primeiro um diagnóstico com limite global para observar mortes,
   renascimentos e consulta da memória.
3. Depois executar sem limite global até a primeira vitória.
4. Analisar o número de vidas, os passos da vitória e a qualidade do replay.

## Validação

Os testes da política e do feedback estão em
`tests/test_individual_lifecycle.py` e `tests/test_progress_feedback.py`.
A validação da integração continua pendente no ambiente local do usuário.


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


## Regra confirmada: recompensa coletiva por descoberta inédita

A recompensa de descoberta pertence à população, não a cada indivíduo:

- Ao entrar em uma célula de 1×1 ainda não registrada, o indivíduo
  comunica a descoberta espacial à memória coletiva.
- A primeira vida que registra aquela célula no contexto do experimento recebe
  **+2**. A memória coletiva identifica a célula por suas coordenadas e deduplica
  usando fase, revisão e contexto.
- Qualquer outro indivíduo que encontrar a mesma descoberta recebe **0** por
  ela. O próprio descobridor também não pode receber os +2 novamente ao
  reencontrá-la.
- Cada indivíduo continua recebendo seu feedback de movimento separadamente:
  **+1** quando reduz a distância até B e **-1** quando não reduz.
- Descobertas diferentes continuam sendo avaliadas e registradas separadamente.

O teste de regressão
`test_spatial_discovery_reward_is_paid_only_once_across_individuals`
verifica que duas vidas que entram na mesma célula recebem o feedback de
movimento individual, mas somente a primeira recebe os +2 da descoberta.

### Reinício limpo do experimento

Para começar uma nova rodada sem apagar nem reutilizar a memória da execução
anterior, use novos caminhos para o banco coletivo, o banco episódico e o
resultado:

```bash
python -m pytest tests/test_progress_feedback.py tests/test_individual_lifecycle.py -v
python -m neural_link_game.examples.run_a_to_b_population \
  --seed 7 \
  --output artifacts/a-to-b-population-run-02.json \
  --memory-dir artifacts/a-to-b-memory-run-02
```

A execução continua com cinco indivíduos ativos e renascimento automático até
a primeira vitória. O limite opcional `--max-population-steps` permanece
disponível apenas para diagnósticos limitados.


## Esclarecimento: vida e pontuação são mecanismos independentes

Regra operacional reafirmada em 2026-11-29:

- **Vida** é o ciclo de existência de um indivíduo: nasce em A, conta seus
  próprios passos e termina ao completar 1.000 passos, mesmo que tenha pontuação
  muito positiva.
- **Pontuação** é o mecanismo de desempenho e eliminação antecipada: começa em
  zero, recebe o feedback definido pelo experimento e elimina o indivíduo ao
  chegar a -30 ou menos. Pontuação positiva não acrescenta passos à vida.
- As condições são independentes e ligadas por OU: 1.000 passos **ou** score
  menor ou igual a -30. A vitória em B prevalece se ocorrer no mesmo passo.
- O executor agora exibe separadamente os passos atuais de cada vida e sua
  pontuação, evitando confundir rodada global, idade da vida e score.

Foi acrescentado um teste de integração que começa com score +978, confirma que
a vida continua no passo 999 e encerra exatamente no passo 1.000 sem alterar a
pontuação. A execução dos testes no Termux ainda depende do usuário.
