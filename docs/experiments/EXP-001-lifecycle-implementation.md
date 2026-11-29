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

## Continuação da execução observacional: rodadas 2.900 a 5.100

**Data/hora da mensagem:** 2026-11-29 03:13:37Z.  
**Executor:** execução local reportada pelo usuário no Termux; não é CI.  
**Escopo:** continuação dos mesmos registros observacionais da execução A-B. Não foram reportados testes automatizados nem chegada ao ponto B.

| Rodada | Vidas criadas | Passos das cinco vidas | Pontuações das cinco vidas |
|---:|---:|---|---|
| 2.900 | 25 | [900, 900, 548, 698, 820] | [1002, 662, 544, 1314, 894] |
| 3.000 | 27 | [0, 0, 648, 798, 920] | [0, 0, 640, 1308, 836] |
| 3.100 | 29 | [56, 100, 748, 898, 20] | [72, 250, 540, 1306, 22] |
| 3.200 | 29 | [156, 200, 848, 998, 120] | [356, 518, 440, 1276, 182] |
| 3.300 | 32 | [256, 300, 948, 0, 220] | [596, 602, 340, 0, 368] |
| 3.400 | 33 | [356, 400, 48, 100, 320] | [684, 702, 48, 150, 502] |
| 3.500 | 33 | [456, 500, 148, 200, 420] | [784, 802, 224, 308, 482] |
| 3.600 | 33 | [556, 600, 248, 300, 520] | [754, 780, 436, 472, 464] |
| 3.700 | 33 | [656, 700, 348, 400, 620] | [668, 688, 650, 630, 460] |
| 3.800 | 33 | [756, 800, 448, 500, 720] | [668, 688, 856, 792, 560] |
| 3.900 | 33 | [856, 900, 548, 600, 820] | [668, 688, 968, 950, 660] |
| 4.000 | 34 | [956, 0, 648, 700, 920] | [668, 0, 978, 1110, 760] |
| 4.100 | 39 | [24, 12, 748, 800, 20] | [-22, 12, 1050, 1268, 0] |
| 4.200 | 41 | [92, 112, 848, 900, 70] | [184, 228, 1150, 1430, 162] |
| 4.300 | 42 | [192, 212, 948, 0, 170] | [428, 468, 1188, 0, 412] |
| 4.400 | 44 | [292, 312, 16, 100, 270] | [668, 708, -14, 104, 662] |
| 4.500 | 47 | [392, 412, 18, 200, 370] | [914, 948, -6, 276, 906] |
| 4.600 | 48 | [492, 512, 76, 300, 470] | [998, 1006, 156, 524, 964] |
| 4.700 | 48 | [592, 612, 176, 400, 570] | [1042, 1040, 380, 658, 1016] |
| 4.800 | 48 | [692, 712, 276, 500, 670] | [1050, 1068, 598, 722, 1024] |
| 4.900 | 48 | [792, 812, 376, 600, 770] | [1004, 1068, 816, 774, 968] |
| 5.000 | 48 | [892, 912, 476, 700, 870] | [1004, 1068, 1034, 674, 912] |
| 5.100 | 49 | [992, 12, 576, 800, 970] | [1004, 14, 1148, 656, 856] |

### Leitura dos novos marcos

- O contador de vidas criadas passou de 25 na rodada 2.900 para **49 na rodada 5.100**. Os registros continuam mostrando cinco posições ativas.
- Há novos renascimentos visíveis nos marcos: duas vidas com 0 passos na rodada 3.000; uma com 0 passos na rodada 3.300; uma com 0 passos na rodada 4.000; e uma com 0 passos na rodada 4.300. Os aumentos do contador entre checkpoints também mostram que ocorreram outras substituições entre as amostras.
- Na rodada 4.100, uma vida aparece com -22 pontos e continua ativa; na rodada 4.400, outra aparece com -14 e também continua ativa. Isso é compatível com o limite de eliminação definido como pontuação **menor ou igual a -30**, e não simplesmente pontuação negativa.
- Na rodada 5.100, uma vida tem 992 passos e 1004 pontos, enquanto outra tem 970 passos e 856 pontos. O limite de 1.000 passos continua sendo independente da pontuação positiva.
- Pontuação máxima observada nesta continuação: **1430** na rodada 4.200. Esse valor ultrapassa o máximo que seria possível acumular em 1.000 passos se a pontuação viesse exclusivamente de +1/-1 por passo.

### Inconsistência de pontuação a resolver antes de interpretar desempenho

O experimento foi descrito para a primeira fase com feedback de movimento: +1 quando a distância até B diminui e -1 caso contrário. Entretanto, os valores observados acima de 1.000 indicam que outras recompensas, em particular a recompensa de descoberta espacial (+2), continuam entrando no score do executor.

Portanto, esses scores não podem ser interpretados como resultado exclusivo do feedback de movimento. A memória ainda pode registrar descobertas espaciais, mas a regra da primeira fase precisa separar registro de descoberta de recompensa: **descobrir/registrar uma célula deve permanecer na memória coletiva, sem adicionar +2 à pontuação desta fase**, caso se mantenha a regra de feedback +1/-1 já definida. Essa correção de implementação ainda não foi aplicada nesta atualização.

Nenhuma chegada a B foi informada até a rodada 5.100. Os dados são observacionais e não demonstram, por si só, que os indivíduos aprenderam uma rota ou que o mecanismo de memória está produzindo melhoria causal.



## Memória espacial coletiva: primeira implementação

**Implementação:** banco SQLite `world-knowledge.sqlite3`, separado do histórico episódico e da memória de descobertas.

- Cada fato fica associado a mapa/revisão, camada e coordenada inteira (x, y).
- Atributos são extensíveis: cor, terreno, perigo, recurso, obstáculo, entidade observada e outros dados serializáveis em JSON.
- Cada evidência preserva indivíduo, geração, episódio, tick, confiança e horário.
- Os registros são append-only. Uma nova observação não apaga a anterior.
- A consulta retorna a visão mais recente por atributo e, opcionalmente, todo o histórico, permitindo identificar divergências.
- O executor A-B conecta o mesmo banco às cinco vidas e aos renascimentos.
- `EpisodeRunner.record_world_observation` grava observações; `query_world_cell_knowledge` permite a qualquer vida consultar uma célula conhecida.

### Exemplo de herança

I1 observa a célula (200, 0) e registra `color=green`. I1 morre. I2 nasce e consulta a mesma coordenada: recebe `green`, com I1 identificado como fonte. Se I2 encontrar `blue`, a visão atual passa a mostrar `blue`, mas o histórico mantém tanto o registro verde de I1 quanto o azul de I2.

**Limitação explícita:** a fase A-B atual não contém células coloridas ou terreno variável. A infraestrutura de memória e consulta foi conectada e possui testes automatizados adicionados, mas ainda não foi executada localmente pelo usuário. A captura automática de observações depende do sensor/adaptador de cada ambiente; a conversão desse conhecimento simbólico em entradas utilizáveis pela rede neural é a próxima etapa. Não afirmar que os indivíduos já mudaram o comportamento por causa dessa memória.


### Histórico de experiências por célula

A memória espacial agora pode associar a cada observação um resultado de experiência (por exemplo, +2 por descoberta ou -2 por não descoberta), direção de entrada e nota contextual. O resultado fica ligado à vida que o produziu e é consultável pelos herdeiros, mas não é aplicado automaticamente à pontuação deles. O histórico mantém resultados positivos e negativos para que cada indivíduo avalie autonomamente se deve seguir, evitar ou reexaminar uma rota.


### Comunicação ativa entre as cinco vidas

O runner A-B agora habilita `collective_communication_enabled`. Cada indivíduo publica a experiência de cada passo no banco coletivo e consulta mensagens novas antes de decidir. A evidência é indexada localmente por célula de origem e ação; ações com recompensa média positiva podem ser reutilizadas por outros indivíduos na mesma célula. Resultados negativos também são ingeridos e reduzem a média. A mensagem não transfere pontuação e não obriga a população a seguir uma rota. Como o escalonamento é sequencial, indivíduos posteriores na ordem da rodada podem receber uma experiência imediatamente; os anteriores a recebem na consulta seguinte. A implementação é uma política explícita de reutilização de ação, não aprendizado dos pesos da rede neural.


## Regra de pontuação revisada: descoberta e repetição de célula

Regra confirmada pelo usuário em 2026-11-29 e aplicada ao executor A-B:

- Cada indivíduo nasce com **0 pontos**.
- Entrar pela primeira vez em uma célula ainda desconhecida pela população registra uma descoberta global e concede **+2** somente ao primeiro descobridor.
- Se a célula já foi descoberta por qualquer indivíduo ou geração, entrar nela vale **0**. Não existe desconto automático de -1 por revisitar uma área conhecida.
- A contagem de passagens é individual e por célula. A terceira entrada do mesmo indivíduo na mesma célula aplica **-30**, uma única vez naquela vida/célula.
- Permanecer dentro da célula não aumenta a contagem: conta-se a entrada/transição entre células, não cada tick.
- A posição ou distância até B não participa da pontuação. B é consultado somente pelo sistema de objetivos para detectar a vitória.
- A descoberta fica na memória coletiva, portanto a próxima vida não recebe novamente os +2 pela mesma célula.

A implementação atual identifica descoberta espacial pela primeira entrada global na célula. O modelo de cores verde/vermelho como resultado explícito de exploração ainda será refinado quando o ambiente passar a produzir essas classificações; não se deve interpretar a cor como rota obrigatória.



### Penalidade severa e alerta coletivo por repetição

A terceira entrada do mesmo indivíduo na mesma célula aplica **-30 pontos** (antes -15), atingindo a magnitude do piso de sobrevivência. O evento é publicado no canal persistente como `repeated-cell-warning`, com coordenadas, número de entradas, penalidade, pontuação resultante e passo. Outros indivíduos podem ingerir o alerta e consultá-lo em `_collective_cell_warnings`; o aviso é evidência compartilhada, não uma ordem de movimento. A experiência também é refletida na mensagem `action-experience` do passo, permitindo que a comunicação coletiva deixe de recomendar ações associadas a recompensa negativa.

## EXP-001: pressão de exploração, seleção Alfa e mapas

Implementação adicionada em 2026-11-29 para a próxima execução do runner A-B.

### Pressão adaptativa por exploração

- Cada vida nasce no ponto A; a posição inicial de cada vida é guardada como origem.
- A cada checkpoint de 100 passos da vida, o tracker amostra a distância euclidiana entre A e a última célula verde conhecida. Não usa a posição final do turno.
- Se várias descobertas verdes ocorrerem no mesmo bloco, prevalece a última descoberta daquele bloco.
- Se não houver nova descoberta no bloco, o último ponto verde conhecido continua sendo a referência amostrada.
- O intervalo de pressão é a média das distâncias amostradas dividida por dois, arredondada para inteiro.
- A cada intervalo completo sem nova descoberta verde, aplica -10. No terceiro intervalo, o acumulado desta regra chega a -30 e a vida termina pelo piso de sobrevivência.
- Uma nova descoberta verde reinicia o contador sem descoberta e a sequência de penalidades.
- Antes da primeira descoberta verde não existe amostra individual; portanto, esta regra ainda não pune o indivíduo por ausência de histórico.

### Inatividade

Dez passos consecutivos sem deslocamento e com comando de ação nulo aplicam -50 uma única vez naquele período de inatividade. O piso de -30 encerra a vida no mesmo passo. A verificação exige simultaneamente ausência de movimento e ausência de comando para não confundir uma pausa isolada ou uma tentativa de movimento bloqueada com inatividade deliberada.

### Repetição e evidência coletiva

A terceira entrada na mesma célula durante uma vida, consecutiva ou não, aplica -30. O alerta coletivo inclui coordenadas, contagem, penalidade e um campo que informa se aquela vida observou ou não uma descoberta útil naquela célula. A conclusão é limitada à experiência daquela vida; não prova que a célula seja universalmente vazia.

### Seleção do Alfa

Quando uma vida termina pelo piso de pontuação, o runner escolhe entre os outros indivíduos vivos o de maior pontuação; em empate, prefere quem usou menos passos na vida atual. O substituto recebe uma cópia exata dos pesos e biases do cérebro do Alfa. O identificador do progenitor é registrado nos metadados do episódio. A memória coletiva e episódica continua compartilhada. Não há mutação genética nesta etapa.

### Mapas e logs

A cada 100 rodadas da população, o runner grava:
- `maps/timeline.jsonl`: fotografias históricas do mapa e posições;
- `maps/latest-observer-map.json` e `maps/latest-observer-map.svg`: mapa diagnóstico com A e B azuis, células de descoberta verdes, passagens vermelhas e identificadores dos indivíduos;
- `maps/latest-individual-maps.json` e `maps/individuals/*.svg`: mapas de passagem sem marcadores de A/B;
- `individual-logs.jsonl`: posição, pontuação, passos, última descoberta, média/intervalo de pressão e linhagem.

Os mapas são artefatos de diagnóstico; não são adicionados às observações sensoriais nem revelam A/B aos agentes. Os mapas individuais registram apenas passagens e posição atual, sem objetivo ou marcadores de descoberta.

**Validação pendente:** os arquivos e testes foram atualizados, mas ainda não houve execução do pytest nem uma nova execução populacional com esta versão. A regra de inatividade usa a janela explícita de dez passos descrita acima. A seleção Alfa clona o cérebro, sem mutação ou evolução adicional.