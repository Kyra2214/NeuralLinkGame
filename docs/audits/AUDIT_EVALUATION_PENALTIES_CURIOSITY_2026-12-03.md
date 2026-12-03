# Auditoria de avaliação, penalidades e curiosidade

**Data:** 2026-12-03  
**Escopo:** leitura estática da branch `main`; nenhuma alteração no comportamento do produto foi feita.  
**Objetivo:** entender o que influencia a seleção evolutiva e se curiosidade, missão e ações intencionais são avaliadas de forma coerente.

## 1. Resultado da avaliação evolutiva

Arquivo: `src/neural_link_game/evolution/evaluation.py`

O `PopulationEvaluator` monta o `fitness_key` nesta ordem:

1. `score`;
2. conclusão da missão (`completed`);
3. sobrevivência;
4. menos mortes;
5. menos caminhos errados;
6. menos passos;
7. novidade genética.

O ranking é ordenado por essa tupla em ordem decrescente. Portanto, **score é o critério primário**. Conclusão e sobrevivência não superam uma diferença de score; funcionam como desempate.

O `SelectionOperator` conserva a fração superior do ranking. O padrão atual preserva também um genoma de elite sem mutação, mas isso protege o melhor colocado pelo ranking existente, não necessariamente o melhor aprendiz.

## 2. Como o score é formado

Arquivo: `src/neural_link_game/domain/scoring.py`

Política padrão do `ScoreTracker`:

| Evento | Variação |
|---|---:|
| Descoberta inédita | +2 |
| Descoberta já conhecida | 0 |
| Caminho explicitamente errado | -1 |
| Morte | -1 |
| Terceira entrada na mesma célula (regime legacy) | -30 |
| Penalidade de progresso, quando chamada explicitamente | +1 ou -1 |

O score é um acumulador de eventos. As métricas de passos, tempo, distância, colisões, caminhos errados, mortes e conclusão são armazenadas separadamente.

## 3. Penalidades e intenção

Arquivos: `src/neural_link_game/engine/episode.py`, `src/neural_link_game/evolution/exploration.py`, `src/neural_link_game/evolution/planning.py`.

Há dois regimes distintos:

### Regime legacy

É o padrão do `EpisodeRunner` e também o padrão definido pelo CLI do experimento A→B quando `--penalty-regime` não é informado.

- Terceira entrada na mesma célula: -30.
- Dez passos consecutivos sem comando de ação e sem deslocamento: -50.
- Pressão por ausência de descoberta espacial própria: começa após 150 passos e depois se repete pelo intervalo calculado a partir da distância da última descoberta (ou 50 passos na janela inicial).

Essas condições são verificadas no fluxo de passos. Na implementação examinada, não encontrei uma condição explícita que suspenda essas penalidades apenas porque o agente está cumprindo uma missão ou declarou uma intenção. A penalidade de inatividade exige ausência de comando e movimento; já a pressão de exploração considera descoberta espacial própria, não toda forma possível de investigação.

### Regime contextual

Desliga as três penalidades legacy acima: -30 por terceira entrada, -50 por inatividade e pressão de exploração.

A penalidade contextual de repetição improdutiva é um mecanismo separado: depende de `contextual_planning_enabled`, que é uma opção independente e vem desativada por padrão no exemplo A→B. Quando ativada, o agente declara um plano e o resultado é avaliado após a ação. O planejador usa novidade individual, informação produzida, coerência do plano e padrões de repetição; um obstáculo com comando de movimento é neutro, e a penalidade só é aplicada quando a repetição improdutiva é comprovada.

**Ponto que exige confirmação da configuração usada nas execuções do usuário:** o exemplo A→B define `legacy` como padrão. Para afirmar que uma execução específica não pune investigação intencional, precisamos conferir os metadados/argumentos dessa execução: regime de penalidade e ativação do planejamento contextual. Não se deve inferir o regime apenas pelo fato de existir uma missão.

## 4. CuriosityArchive: integração encontrada

Arquivos: `src/neural_link_game/evolution/curiosity.py` e `src/neural_link_game/examples/run_a_to_b_population.py`.

O `CuriosityArchive` é usado pelo executor específico do experimento A→B:

- observa observação atual, ação e próxima observação;
- calcula novidade de estado e de transição com base na frequência de assinaturas;
- reduz o sinal conforme estados/transições são revisitados;
- mantém arquivo coletivo persistente e limitado por quantidade de assinaturas.

O sinal de recompensa intrínseca é acumulado por agente no executor A→B. Contudo:

- não é adicionado ao `ScoreTracker.score`;
- não é uma dimensão do `fitness_key` do `PopulationEvaluator`;
- na ordenação de candidatos Alfa do executor A→B, curiosidade só desempata depois do score;
- no `BehaviorArchive`, entra na qualidade como fração limitada a menos de 1 ponto, depois de descobertas e score;
- o arquivo comportamental pode fornecer pais em uma fração dos renascimentos por piso de score.

Assim, existe uma influência real, mas secundária e específica do executor A→B. Não é uma competência de curiosidade integrada de forma geral ao `EvolutionCoordinator`.

A novidade observada é novidade estatística de estados/transições, não validação de que a informação descoberta seja útil, verdadeira, retida ou reutilizada. Uma transição nova não prova aprendizagem.

## 5. O que já está instrumentado

- `individual_diagnostics()` agrega penalidades por tipo.
- `lab/learning_analysis.py` mede score, progresso espacial, células distintas, repetição, eficiência exploratória, descobertas, perdas e sinais de memória/chat.
- O relatório de aprendizagem é somente leitura e não prova causalidade.
- Os testes existentes cobrem partes do regime de penalidades, pressão de exploração, repetição contextual, análise de aprendizagem e progressão multi-geração.

## 6. Testes adicionados e resultados

Foram adicionados dois arquivos de teste, sem alterar o código de produção:

- `tests/test_evaluation_ranking.py`: dois testes confirmam que score domina métricas de missão quando há diferença de score e que conclusão/sobrevivência funcionam como desempate.
- `tests/test_curiosity_archive.py`: três testes cobrem novidade inicial, redução do sinal em revisitas, persistência dos contadores e limite de assinaturas.

**CI [47016910963](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47016910963): sucesso.** A suíte executou `502 passed, 9 subtests passed`; o APK debug foi compilado/publicado e um APK antigo foi removido. Isso valida os testes automatizados adicionados, mas não comprova aprendizagem comportamental nem validação em aparelho físico.

## 7. Lacunas e próximos testes recomendados

As seguintes lacunas permanecem abertas:

1. **Matriz de penalidades:** testar legacy e contextual com os mesmos episódios e ações; confirmar precisamente quais penalidades entram em cada regime.
2. **Intenção versus improdutividade:** com planejamento contextual ativado, testar exploração declarada que produz informação, investigação sem deslocamento, obstáculo, repetição sem informação e laço real. Confirmar que apenas repetição improdutiva comprovada é penalizada pelo mecanismo contextual.
3. **Configuração real do A→B:** preservar no artefato do experimento os argumentos efetivos `penalty_regime` e `contextual_planning`; não depender apenas de defaults.
4. **Influência evolutiva da curiosidade:** comparar, com seeds e condições iguais, execução com curiosidade habilitada/desabilitada e medir se o desempate/arquivo muda escolhas de pais e resultados comportamentais.
5. **Aprendizagem útil:** medir se novidades recompensadas são retidas, recuperadas e reutilizadas em situações novas. Não usar número bruto de estados novos como prova de inteligência.

## 7. Conclusão

O projeto já separa parcialmente score, métricas de missão e sinal de curiosidade. Entretanto, a seleção continua score-first; curiosidade é um sinal auxiliar no executor A→B; e os regimes de penalidade dependem de configuração explícita.

A principal questão em aberto não é adicionar mais pontos: é verificar se a avaliação atual distingue progresso, investigação intencional, repetição improdutiva e aprendizagem demonstrada.

**Decisão desta auditoria: não alterar fitness, penalidades ou comportamento. Primeiro confirmar a configuração das execuções e adicionar testes controlados para as lacunas acima.**


## 8. Verificação adicional: os dois controles são independentes

A leitura de `run_a_to_b_population.py` e `EpisodeRunner.step()` confirmou uma distinção importante:

- `--penalty-regime` controla as penalidades legacy de -30 por terceira entrada, -50 por inatividade e pressão de exploração. O padrão é `legacy`.
- `--contextual-planning` ativa a saída neural `plan_mode` e o planejador individual D8/D9. O padrão é desligado.
- Esses parâmetros são independentes. Ativar `--contextual-planning` sem selecionar `--penalty-regime contextual` pode deixar as penalidades legacy ativas ao mesmo tempo que o planejador contextual.
- A avaliação D8/D9 é executada quando `contextual_planning_enabled` está ativo; ela não desliga por si só as penalidades legacy.
- Os dois valores são gravados nos metadados e no resumo do experimento, permitindo auditar a configuração real de cada execução.

### Consequência para os próximos testes

Não basta testar isoladamente que o D8/D9 reconhece exploração intencional. A matriz precisa cobrir as combinações dos dois controles:

| Regime de penalidade | Planejamento contextual | O que precisa ser verificado |
|---|---|---|
| legacy | desligado | comportamento histórico e penalidades brutas |
| legacy | ligado | coexistência das penalidades legacy com D8/D9 |
| contextual | desligado | ausência das penalidades legacy, sem proteção D8/D9 ativa |
| contextual | ligado | exploração contextual e repetição improdutiva comprovada |

A matriz e a persistência dos parâmetros efetivos foram implementadas e aprovadas nos CIs [47018454242](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47018454242) e [47018466991](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47018466991). O executor A→B grava `penalty_regime` e `contextual_planning_enabled` nos metadados do episódio e nos registros individuais de vida encerrada (`completed_lives` e `life_ended`). A segunda execução também validou diretamente o contrato desses metadados.

A matriz automatizada passou nas quatro combinações. Resultado: 509 testes + 9 subtests no primeiro CI; 510 testes + 9 subtests no segundo. Ambos compilaram o APK debug e removeram um APK antigo.

**Limite:** a matriz valida a aplicação das regras em episódios controlados. Ela não demonstra que toda investigação intencional será sempre produtiva nem que o agente aprendeu a investigar. Nenhuma alteração foi feita no fitness ou nas regras de penalidade.


## 9. Fechamento da matriz e rastreabilidade por vida

- `tests/test_contextual_planning_configuration.py` cobre as quatro combinações entre regime de penalidade e planejamento contextual.
- `test_contextual_planning_episode.py` já verifica um caso de exploração declarada de célula desconhecida sem penalidade contextual.
- O executor registra `penalty_regime` e `contextual_planning_enabled` no episódio e em cada vida encerrada, incluindo o histórico JSON `life_ended`.
- CI [47018454242](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47018454242): 509 testes + 9 subtests aprovados.
- CI [47018466991](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47018466991): 510 testes + 9 subtests aprovados.

### Estado desta frente

**Concluído:** independência dos controles, matriz de configuração, registro por vida e exploração declarada básica.

**Não ampliar em dezenas de testes unitários:** a próxima etapa será um experimento comportamental integrado e pequeno, comparando investigação declarada, repetição sem informação e obstáculo. O objetivo é observar o comportamento completo e recolher evidências, não multiplicar testes artificiais.


## 10. Preparação para comparação A/B da curiosidade

A auditoria confirmou que o sinal de curiosidade tem dois pontos de influência no executor A→B: desempate auxiliar entre candidatos Alfa após o score e contribuição limitada à qualidade do `BehaviorArchive`. Para medir se isso ajuda, foi adicionado o controle `--no-curiosity`; o padrão permanece `--curiosity` (ativado).

O controle desativa a observação/acumulação de novidade. Quando desligado, os scores de curiosidade permanecem zerados, portanto não influenciam o desempate nem a pontuação do arquivo comportamental. As descobertas e o restante do experimento continuam ativos. O modo é registrado no resumo e em cada vida encerrada.

Validação do controle: CIs [47018984864](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47018984864), [47019019908](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47019019908) e [47019221556](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47019221556) passaram com 510 testes e 9 subtests cada. A falha intermediária [47019100492](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47019100492) foi causada por expectativa incompleta no teste de metadados e corrigida em seguida.

### Protocolo A/B proposto (ainda não executado)

Usar os mesmos valores de seed, população, limite de rodadas, arquitetura de memória, regime de penalidade e planejamento contextual. Separar diretórios de resultado e bancos de memória para evitar contaminação entre condições. Exemplo de execução controlada:

```bash
PYTHONPATH=src python -m neural_link_game.examples.run_a_to_b_population \
  --seed 11 --population-size 5 --max-population-steps 5000 \
  --memory-architecture legacy --penalty-regime contextual \
  --experiment-id curiosity-on \
  --output artifacts/curiosity-on/result.json \
  --memory-dir artifacts/curiosity-on/memory

PYTHONPATH=src python -m neural_link_game.examples.run_a_to_b_population \
  --seed 11 --population-size 5 --max-population-steps 5000 \
  --memory-architecture legacy --penalty-regime contextual \
  --no-curiosity --experiment-id curiosity-off \
  --output artifacts/curiosity-off/result.json \
  --memory-dir artifacts/curiosity-off/memory
```

Uma seed isolada é apenas smoke comparativo. Para conclusão, repetir pares de condições com múltiplas seeds e comparar seleção de progenitores, progresso espacial, score, taxa de conclusão, retenção e reutilização. O experimento remoto separado não foi iniciado.
