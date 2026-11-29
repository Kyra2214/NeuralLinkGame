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


## Primeira execução observada: cinco indivíduos, mortes e renascimentos

**Data/hora reportada:** 2026-11-29 02:49:35Z  
**Executor:** execução local reportada pelo usuário no Termux; não é CI.  
**Escopo:** observação do executor contínuo, sem relato de vitória ou encerramento do experimento.

O usuário reportou 28 marcos, da rodada 100 até a rodada 2.800, mantendo cinco indivíduos ativos. O contador de vidas criadas passou de 8 na rodada 100 para 25 na rodada 2.800. Os vetores de passos e pontuações foram exibidos separadamente, confirmando que idade da vida e pontuação são grandezas independentes.

### Marcos observados

| Rodada | Vidas criadas | Passos das cinco vidas | Pontuações das cinco vidas |
|---:|---:|---|---|
| 100 | 8 | [100, 100, 28, 28, 58] | [56, 282, 54, -16, 100] |
| 200 | 9 | [200, 200, 128, 80, 158] | [68, 566, 316, 166, 282] |
| 300 | 9 | [300, 300, 228, 180, 258] | [78, 850, 584, 438, 464] |
| 400 | 9 | [400, 400, 328, 280, 358] | [134, 978, 846, 710, 652] |
| 500 | 9 | [500, 500, 428, 380, 458] | [276, 972, 962, 808, 836] |
| 600 | 9 | [600, 600, 528, 480, 558] | [416, 898, 1022, 876, 1020] |
| 700 | 9 | [700, 700, 628, 580, 658] | [556, 824, 1122, 876, 1208] |
| 800 | 9 | [800, 800, 728, 680, 758] | [698, 750, 1224, 826, 1300] |
| 900 | 9 | [900, 900, 828, 780, 858] | [838, 676, 1324, 776, 1288] |
| 1.000 | 11 | [0, 0, 928, 880, 958] | [0, 0, 1426, 726, 1270] |
| 1.100 | 13 | [100, 100, 28, 980, 58] | [160, 154, -20, 676, 134] |
| 1.200 | 16 | [200, 200, 90, 30, 158] | [376, 298, 234, -28, 414] |
| 1.300 | 17 | [300, 300, 190, 98, 258] | [646, 466, 478, -20, 596] |
| 1.400 | 17 | [400, 400, 290, 198, 358] | [728, 644, 552, -18, 802] |
| 1.500 | 17 | [500, 500, 390, 298, 458] | [756, 810, 738, -14, 990] |
| 1.600 | 17 | [600, 600, 490, 398, 558] | [680, 984, 876, -12, 890] |
| 1.700 | 17 | [700, 700, 590, 498, 658] | [648, 1158, 976, -12, 866] |
| 1.800 | 17 | [800, 800, 690, 598, 758] | [616, 1166, 1008, -12, 866] |
| 1.900 | 17 | [900, 900, 790, 698, 858] | [580, 1144, 908, -12, 866] |
| 2.000 | 19 | [0, 0, 890, 798, 958] | [0, 0, 832, -12, 866] |
| 2.100 | 21 | [100, 100, 990, 898, 20] | [216, 268, 832, -12, 20] |
| 2.200 | 22 | [200, 200, 90, 998, 120] | [434, 552, 58, -12, 250] |
| 2.300 | 23 | [300, 300, 190, 98, 220] | [482, 724, -12, 162, 486] |
| 2.400 | 25 | [400, 400, 48, 198, 320] | [502, 808, 44, 354, 716] |
| 2.500 | 25 | [500, 500, 148, 298, 420] | [602, 710, 144, 552, 866] |
| 2.600 | 25 | [600, 600, 248, 398, 520] | [702, 662, 244, 740, 908] |
| 2.700 | 25 | [700, 700, 348, 498, 620] | [802, 662, 344, 934, 1008] |
| 2.800 | 25 | [800, 800, 448, 598, 720] | [902, 662, 444, 1132, 994] |

### Interpretação e limites

- O aumento do contador de vidas e os retornos a zero passos/zero pontuação mostram que houve renascimentos enquanto a população continuou com cinco vagas ocupadas.
- Na rodada 1.000, duas posições aparecem com vida recém-iniciada (0 passos, 0 pontos), compatível com encerramentos pelo limite de 1.000 passos.
- Foram observadas pontuações próximas do piso, como -28 na rodada 1.200. Esse indivíduo ainda estava ativo nos marcos seguintes e sua pontuação melhorou; portanto, estar próximo de -30 não significa morte automática.
- A sequência também contém uma pontuação de -20 na rodada 1.100 que depois aparece como uma nova vida com 234 pontos e 90 passos na rodada 1.200. Os marcos espaçados não mostram o instante exato do encerramento, mas são compatíveis com eliminação por pontuação e renascimento nesse intervalo.
- Não houve relato de chegada a B até a rodada 2.800. A execução, portanto, demonstra ciclo de vida/renascimento, mas ainda não demonstra conclusão do objetivo nem aprendizado dos pesos neurais.
- Pontuações superiores a 1.000 são possíveis porque o score acumula feedback ao longo dos passos; não é um contador de idade nem está limitado a 1.000.

Este registro reproduz os marcos informados pelo usuário. Não foram reportados comandos de teste automatizado nesta execução.
