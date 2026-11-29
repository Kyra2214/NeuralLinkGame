# EXP-001: Um indivíduo, uma regra, A até B

- **Status:** cenário e executor criados; validação local pendente.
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

O indivíduo é criado no ponto A pelo carregador de fases. O cenário não contém rota, waypoints, instruções de direção ou objetivos intermediários.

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

## Critérios de observação

1. Confirmar que exatamente um indivíduo foi criado em A.
2. Confirmar que o mundo e o objetivo têm as coordenadas especificadas.
3. Observar se o indivíduo se desloca, fica parado, oscila ou percorre trajetórias repetitivas.
4. Verificar se os sensores fornecem informação útil quando o objetivo entra em alcance.
5. Registrar sucesso ou timeout sem alterar a regra durante a execução.
6. Preservar o registro para análise posterior.

## Interpretação

O sucesso neste primeiro ensaio demonstra que o indivíduo alcançou a região de objetivo dentro do limite configurado. Um timeout não prova incapacidade geral: a rede é aleatória e não recebe atualização de pesos neste executor. O resultado servirá como linha de base para a próxima etapa, na qual aprendizagem/adaptação e memória poderão ser avaliadas separadamente.

## Arquivos

- Cenário: `src/neural_link_game/examples/reference_maps.py`, função `create_single_goal_400_phase`.
- Executor: `src/neural_link_game/examples/run_single_goal.py`.
- Testes de configuração: `tests/test_single_goal_experiment.py`.
