# EXP-001: Um indivíduo, uma regra, A até B

- **Status:** primeira execução local concluída; timeout após 10.000 passos.
- **Data:** 2026-11-29
- **Objetivo explícito:** "Saia do ponto A e chegue ao ponto B."

## Ambiente

| Parâmetro | Configuração |
|---|---:|
| Indivíduos | 1 |
| Mundo | 400 × 400 unidades |
| Ponto A | (0, 200) |
| Ponto B | (300, 200) |
| Distância geométrica A-B | 300 unidades |
| Passo fixo | 1/60 s |
| Velocidade máxima do corpo | 60 unidades/s |
| Deslocamento máximo nominal | 1 unidade por tick |
| Obstáculos | Nenhum |
| Objetivos | Um único objetivo REACH |

O indivíduo é criado no ponto A pelo carregador de fases. O cenário não contém rota, waypoints, instruções de direção ou objetivos intermediários. O espaço de movimento é o mapa, sem corredor ou trilha prescrita.

## O que o agente recebe

A única regra explícita do experimento é chegar ao ponto B. O indivíduo utiliza a suíte sensorial configurada pelo projeto e uma rede neural inicializada com pesos aleatórios reproduzíveis pela seed. O destino é uma entidade de objetivo do ambiente, não uma coordenada entregue diretamente como ação.

**Importante:** o executor atual não treina nem evolui os pesos da rede durante este ensaio. Esta primeira execução observa o comportamento de um indivíduo com cérebro inicializado, testa percepção, movimento, física, sensores, pontuação e detecção de chegada. Não deve ser interpretada como demonstração de aprendizado autônomo ou descoberta evolutiva.

## Execução

No clone atualizado:

```bash
cd ~/NeuralLinkGame-git
git pull --ff-only origin main
export PYTHONPATH=src

python -m neural_link_game.examples.run_single_goal \
  --seed 7 \
  --max-steps 10000 \
  --output artifacts/single-goal-a-to-b.json
```

O executor imprime status, motivo de encerramento, ticks, posições inicial/final, distância restante e pontuação. O registro episódico completo é salvo no caminho indicado.

## Primeira execução local reportada

**Ambiente:** Termux, Android aarch64, Python 3.14.10, pytest 9.2.0.  
**Seed:** 7.  
**Limite:** 10.000 passos.

### Testes de configuração

Comando:

```bash
python -m pytest tests/test_single_goal_experiment.py -v
```

Resultado: **2 passed, 0 failed**, em 0,38 s. Foi reportado um aviso de depreciação do alias `CallSpec2` importado pelo plugin AnyIO, previsto para remoção no pytest 10.

### Execução do indivíduo

| Medida | Resultado |
|---|---:|
| Status | timeout |
| Motivo | step_limit |
| Passos executados | 10.000 |
| Posição inicial | (0,000; 200,000) |
| Posição final | (399,500; 0,111) |
| Ponto B | (300,000; 200,000) |
| Distância restante | 223,284 |
| Pontuação final | 0 |

### Interpretação

O indivíduo percorreu o mapa e terminou próximo ao canto superior direito, em vez de permanecer no ponto inicial. Isso é compatível com a liberdade de deslocamento pelo espaço do cenário e confirma que o ensaio não o colocou em um corredor ou rota fixa.

O objetivo não foi alcançado. A distância final de 223,284 unidades mostra que a exploração aleatória não se converteu em navegação eficaz neste ensaio. Como os pesos da rede eram aleatórios e não foram atualizados, o resultado não mede capacidade de aprendizagem. Também não demonstra que o agente tenha aprendido ou descoberto uma estratégia.

A pontuação final foi zero. Não houve falha técnica reportada na execução; o episódio terminou pelo limite de passos.

## Critérios de observação

1. Confirmar que exatamente um indivíduo foi criado em A.
2. Confirmar que o mundo e o objetivo têm as coordenadas especificadas.
3. Observar se o indivíduo se desloca, fica parado, oscila ou percorre trajetórias repetitivas.
4. Verificar se os sensores fornecem informação útil quando o objetivo entra em alcance.
5. Registrar sucesso ou timeout sem alterar a regra durante a execução.
6. Preservar o registro para análise posterior.

## Próxima etapa

Antes de adicionar aprendizagem, inspecionar a trajetória e os dados sensoriais do episódio salvo. Determinar se o indivíduo teve oportunidade de perceber o objetivo, como suas ações se relacionaram com o deslocamento e por que a exploração terminou longe de B. Manter a regra única e não introduzir rota prescrita.

## Arquivos

- Cenário: `src/neural_link_game/examples/reference_maps.py`, função `create_single_goal_400_phase`.
- Executor: `src/neural_link_game/examples/run_single_goal.py`.
- Testes de configuração: `tests/test_single_goal_experiment.py`.
