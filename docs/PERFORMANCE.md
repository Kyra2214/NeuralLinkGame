# Desempenho e perfil de sensores

## Objetivo

Melhorar o custo por passo de simulação sem alterar a semântica da simulação. Otimizações não podem reduzir silenciosamente quantidade de raios, alcance, campo de visão, precisão geométrica, frequência de observação ou determinismo.

## Baseline reportado em 2026-11-28

Ambiente: Termux / Android, Python 3.14.10, aarch64. Execução reportada pelo usuário com:

```bash
python -m neural_link_game.lab.episode_benchmarks --individuals 20 --steps 300 --output ~/bench_episode.json
```

Resultados reportados:

- Fase: `simple`
- Rede: 26→16→12→2, 662 parâmetros
- Custo mediano: 2,708 ms por passo de indivíduo
- Vazão: 369,23 passos de indivíduo/s
- Estimativa: 6 indivíduos por quadro a 60 fps
- RaySensor: 2,1624 ms por passo, 90,42% do custo medido dentro dos sensores, 3 chamadas por passo
- Sensores: 2,3916 ms por passo, 76,53% do custo instrumentado por passo
- Física: 0,2872 ms por passo, 9,19%
- Rede neural: 0,1940 ms por passo, 6,21%

Os valores acima são uma medição histórica fornecida pelo usuário, não uma medição reproduzida neste commit.

## Plano de investigação

1. Reproduzir o benchmark nas quatro fases de referência: `simple`, `alternative`, `exploration` e `compound`.
2. Registrar versão do Python, aparelho/ABI, carga, mediana, vazão e decomposição por sensor.
3. Inspecionar o custo de `RaySensor.trace` e `RaySensor._cast`, incluindo a varredura de entidades e as transformações de retângulos.
4. Criar testes de equivalência geométrica antes de qualquer refatoração.
5. Otimizar preparação/reutilização de dados geométricos por observação, mantendo exatamente os mesmos alvos, categorias e distâncias.
6. Comparar antes/depois nas mesmas condições. Rejeitar mudanças que alterem resultados geométricos, determinismo ou contratos.

## Protocolo de benchmark no Termux

Após sincronizar a branch principal, executar os comandos da seção de validação abaixo. Os JSONs são artefatos locais de comparação e podem ser anexados ao relatório de teste.

## Critérios de aceitação

- Suíte completa sem regressões.
- Testes de sensores cobrindo círculos, zonas, retângulos, rotação/escala, origem dentro do colisor, empate e ausência de colisão.
- Saídas de leitura e rastreamento preservadas para cenários determinísticos equivalentes.
- Ganho medido em mais de uma fase, sem reduzir precisão ou carga de trabalho.
- Relatório registra ambiente, comandos, resultados e commit testado.

## Validação de referência

```bash
export PYTHONPATH=src
python -m pytest -q
python -m neural_link_game.lab.episode_benchmarks --phase simple --individuals 20 --steps 300 --output ~/bench_simple.json
python -m neural_link_game.lab.episode_benchmarks --phase alternative --individuals 20 --steps 300 --output ~/bench_alternative.json
python -m neural_link_game.lab.episode_benchmarks --phase exploration --individuals 20 --steps 300 --output ~/bench_exploration.json
python -m neural_link_game.lab.episode_benchmarks --phase compound --individuals 20 --steps 300 --output ~/bench_compound.json
```


## Resultados de referência reproduzidos em 2026-11-29

**Ambiente:** Termux, Android aarch64, Python 3.14.10.  
**Carga:** 20 indivíduos, 300 passos por indivíduo, 3 repetições, rede 26→16→12→2 (662 parâmetros).  
**Suíte antes dos benchmarks:** 171 passed, 2 skipped, 0 failed, 4 subtests passed, 2 warnings, em 10,04 s.

| Fase | Mediana (ms/passo) | Passos/s | Sensores (ms/passo) | RaySensor (ms/passo) | RaySensor / sensores |
|---|---:|---:|---:|---:|---:|
| simple | 2,765 | 361,68 | 2,3746 | 2,1436 | 90,27% |
| alternative | 1,587 | 630,30 | 1,2985 | 1,1111 | 85,56% |
| exploration | 2,737 | 365,38 | 2,3696 | 2,1163 | 89,31% |
| compound | 2,707 | 369,38 | 2,1047 | 1,8791 | 89,28% |

A estimativa de capacidade a 60 fps foi de 6 indivíduos por quadro nas fases simple, exploration e compound, e 10 na alternative.

### Interpretação

O perfil confirma RaySensor como gargalo dominante em todas as fases medidas. A proporção dentro do custo dos sensores varia de 85,56% a 90,27%. A etapa de sensores representa aproximadamente 71,49% a 76,25% do custo instrumentado total.

### Artefatos locais

O usuário gerou os relatórios JSON em:

- `~/bench_simple.json`
- `~/bench_alternative.json`
- `~/bench_exploration.json`
- `~/bench_compound.json`

Os arquivos não foram versionados porque permanecem no armazenamento local do Termux.

### Próxima etapa

Investigar e otimizar a varredura de entidades e os cálculos geométricos de `RaySensor.trace` / `RaySensor._cast`. Antes de alterar a implementação, criar testes de equivalência que cubram círculos, zonas, retângulos, transformações, origem dentro de colisor, empate e ausência de colisão. Preservar integralmente o contrato geométrico e comparar os quatro benchmarks sob a mesma carga.


## 2026-11-29 - Primeira otimização estrutural do RaySensor

**Commit de implementação:** `3e880c9126d6a8eda2ee8d3de8a55ed4763f0596`

### Alteração

`RaySensor.trace` agora prepara uma lista imutável de alvos geométricos uma vez por observação, antes de iterar pelos raios. A preparação resolve uma vez por entidade:

- Estado habilitado e exclusão do observador.
- Componentes de círculo, zona circular e retângulo.
- Centro e raio mundial dos círculos e zonas.
- Transformação e limites locais dos retângulos.
- Categoria semântica do alvo.

Cada raio reutiliza essa lista preparada. A chamada isolada de `_cast` continua disponível e mantém o comportamento anterior, preparando seus próprios alvos.

### Semântica preservada por construção

A ordem das entidades é mantida; a seleção continua usando distância estritamente menor, preservando a prioridade em empates. A prioridade de forma por entidade também permanece círculo, depois zona e depois retângulo. Não foram alterados número de raios, alcance, campo de visão ou fórmulas de interseção.

### Validação pendente

Esta alteração ainda não tem resultado de testes nem benchmark reportado. A próxima execução no Termux deve validar a suíte completa e repetir a mesma carga de benchmark das quatro fases, para medir o efeito real e verificar equivalência.


## 2026-11-29 - Resultado da primeira otimização estrutural do RaySensor

**Implementação medida:** `3e880c9126d6a8eda2ee8d3de8a55ed4763f0596`.  
**Ambiente:** Termux, Android aarch64, Python 3.14.10.  
**Carga:** 20 indivíduos, 300 passos por indivíduo, 3 repetições, rede 26→16→12→2 (662 parâmetros).  
**Validação funcional reportada:** 10 testes geométricos + 7 testes de depuração + suíte completa com 181 passed, 2 skipped, 0 failed e 4 subtests passed; 2 warnings; suíte em 10,75 s.

### Antes e depois

| Fase | Antes (ms/passo) | Depois (ms/passo) | Redução | Antes (passos/s) | Depois (passos/s) |
|---|---:|---:|---:|---:|---:|
| simple | 2,765 | 2,692 | 2,6% | 361,68 | 371,52 |
| alternative | 1,587 | 1,571 | 1,0% | 630,30 | 636,44 |
| exploration | 2,737 | 2,546 | 7,0% | 365,38 | 392,72 |
| compound | 2,707 | 2,454 | 9,3% | 369,38 | 407,56 |

### Custo do RaySensor

| Fase | Antes (ms/passo) | Depois (ms/passo) | Redução |
|---|---:|---:|---:|
| simple | 2,1436 | 1,9705 | 8,1% |
| alternative | 1,1111 | 1,1586 | -4,3% (regressão medida) |
| exploration | 2,1163 | 1,7865 | 15,6% |
| compound | 1,8791 | 1,4670 | 21,9% |

A fase alternative apresentou aumento medido no custo isolado do RaySensor, embora o custo total por passo tenha melhorado ligeiramente. Isso deve ser tratado como variação/regressão localizada a investigar, não escondida pelo resultado agregado.

### Interpretação

O custo total por passo caiu nas quatro fases. As maiores reduções ocorreram em compound e exploration. O RaySensor caiu em três das quatro fases, com exceção de alternative. A etapa de sensores continua sendo o principal gargalo, portanto há espaço para novas otimizações.

Os benchmarks são medições locais reportadas pelo usuário; diferenças pequenas podem refletir ruído do dispositivo e do runtime. Os dados não demonstram, por si só, ganho estatisticamente significativo. Os JSONs estão no Termux em `~/bench_simple_new.json`, `~/bench_alternative_new.json`, `~/bench_exploration_new.json` e `~/bench_compound_new.json`, não versionados.

### Próxima investigação

1. Examinar a variação do RaySensor na fase alternative.
2. Identificar oportunidades adicionais de reduzir custo de sensores sem alterar geometria, número de raios, alcance, FOV, ordem de colisão ou determinismo.
3. Manter os quatro benchmarks e os testes de contrato como comparação obrigatória para cada otimização.


## Segunda otimização estrutural do RaySensor - validação pendente

**Commit de implementação:** `5fbffc774c509e49870798d355fd9032267b9136`  
**Commit de teste:** `ecf84c3847e9a4fb52e4f59f3931639102510699`

A preparação de alvos circulares agora calcula uma vez por observação o vetor entre a origem do raio e o centro do círculo, além do termo constante da equação de interseção. Os raios reutilizam esses valores e calculam apenas o produto escalar dependente da direção e a interseção resultante.

A função geométrica original `_ray_circle` foi mantida. Foi acrescentado teste comparativo entre a nova rotina preparada e a rotina direta para acerto, tangência, ausência de colisão, origem dentro do círculo e círculo atrás do raio.

**Ainda não há resultado de execução de testes ou benchmark para esta segunda otimização.** Após sincronizar `main`, validar os testes direcionados, a suíte completa e os quatro benchmarks sob a mesma carga.


## 2026-11-29 - Benchmark da segunda otimização do RaySensor

**Implementação medida:** `5fbffc774c509e49870798d355fd9032267b9136`.  
**Ambiente:** Termux, Android aarch64, Python 3.14.10.  
**Carga:** 20 indivíduos, 300 passos por indivíduo, 3 repetições, rede 26→16→12→2 (662 parâmetros).  
**Executor:** execução local reportada pelo usuário.  
**Suíte antes dos benchmarks:** 182 passed, 2 skipped, 0 failed, 9 subtests passed, 2 warnings, em 9,67 s.

### Resultados medidos

| Fase | Mediana (ms/passo) | Passos/s | Sensores (ms/passo) | RaySensor (ms/passo) |
|---|---:|---:|---:|---:|
| simple | 2,500 | 400,07 | 2,2801 | 1,9962 |
| alternative | 2,003 | 499,30 | 1,6323 | 1,2643 |
| exploration | 2,570 | 389,14 | 2,0326 | 1,7873 |
| compound | 2,213 | 451,81 | 1,5584 | 1,3271 |

### Comparação do custo total por passo

| Fase | Baseline (ms) | Primeira otimização (ms) | Segunda otimização (ms) | Variação vs. primeira |
|---|---:|---:|---:|---:|
| simple | 2,765 | 2,692 | 2,500 | 7,1% mais rápido |
| alternative | 1,587 | 1,571 | 2,003 | 27,5% mais lento |
| exploration | 2,737 | 2,546 | 2,570 | 0,9% mais lento |
| compound | 2,707 | 2,454 | 2,213 | 9,8% mais rápido |

### Comparação do RaySensor isolado

| Fase | Baseline (ms) | Primeira otimização (ms) | Segunda otimização (ms) |
|---|---:|---:|---:|
| simple | 2,1436 | 1,9705 | 1,9962 |
| alternative | 1,1111 | 1,1586 | 1,2643 |
| exploration | 2,1163 | 1,7865 | 1,7873 |
| compound | 1,8791 | 1,4670 | 1,3271 |

### Interpretação e decisão

O resultado é misto, não uma melhoria geral:

- `simple`: custo total caiu 7,1% em relação à primeira otimização; o RaySensor isolado ficou 1,3% mais caro que na primeira medição, mas ainda abaixo do baseline.
- `alternative`: regressão clara, com custo total 27,5% maior que na primeira otimização e RaySensor isolado também mais caro. A mediana foi calculada a partir de `[3,960406; 1,765836; 2,002791]` ms, indicando dispersão elevada entre rodadas; repetir essa medição é importante antes de atribuir toda a diferença ao código.
- `exploration`: custo total praticamente estável, 0,9% maior que na primeira otimização; RaySensor isolado também praticamente estável.
- `compound`: melhor resultado, com redução de 9,8% no custo total e 9,5% no custo isolado do RaySensor em relação à primeira otimização.

A segunda otimização não deve ser declarada vencedora global. A regressão em `alternative` precisa ser investigada, e a medição dessa fase deve ser repetida para separar ruído de regressão real. Não alterar geometria, quantidade de raios, alcance, FOV ou determinismo para obter ganho artificial.

### Artefatos locais

O usuário gerou os relatórios em `~/bench_simple_opt2.json`, `~/bench_alternative_opt2.json`, `~/bench_exploration_opt2.json` e `~/bench_compound_opt2.json`. Permanecem no Termux e não foram enviados ao repositório.



## 2026-11-29 - Repetição controlada do benchmark alternative após a segunda otimização

**Implementação medida:** segunda otimização do RaySensor, commit `5fbffc774c509e49870798d355fd9032267b9136`.  
**Ambiente:** Termux, Android aarch64, Python 3.14.10.  
**Carga:** fase `alternative`, 20 indivíduos, 300 passos por indivíduo, 3 repetições, rede 26→16→12→2 (662 parâmetros).  
**Executor:** execução local reportada pelo usuário.  
**Comando executado:** `python -m neural_link_game.lab.episode_benchmarks --phase alternative --individuals 20 --steps 300 --output ~/bench_alternative_opt2_repeat.json`.  
**Sincronização:** `git pull --ff-only origin main` retornou `Already up to date`.

### Resultado repetido

- Custo mediano: **1,403 ms por passo**.
- Rodadas: `[1,372579; 1,431935; 1,402615]` ms.
- Vazão: **712,95 passos de indivíduo/s**.
- Sensores: 1,1463 ms por passo (65,32% do custo instrumentado).
- RaySensor: 0,9386 ms por passo (81,88% do custo dos sensores; 3 chamadas por passo).
- GoalVectorSensor: 0,0470 ms; ProximitySensor: 0,0188 ms; SelfStateSensor: 0,0149 ms; ContactSensor: 0,0076 ms por passo.
- Razão instrumentado/sem instrumentação: 1,251.
- Reinícios de episódio: 0.
- Relatório JSON local: `~/bench_alternative_opt2_repeat.json` (não versionado).

### Comparação da fase alternative

| Medição | Custo (ms/passo) |
|---|---:|
| Baseline | 1,587 |
| Primeira otimização | 1,571 |
| Segunda otimização, primeira medição | 2,003 |
| Segunda otimização, repetição | **1,403** |

A repetição ficou aproximadamente 11,6% abaixo do baseline e 10,7% abaixo da primeira otimização. Em relação à primeira medição da segunda otimização, ficou aproximadamente 30,0% mais rápida. O RaySensor isolado caiu de 1,2643 ms na primeira medição para 0,9386 ms na repetição.

### Interpretação e decisão

A regressão anteriormente observada em `alternative` **não foi reproduzida**. A mediana de 1,403 ms e a faixa estreita das três rodadas indicam que a medição anterior de 2,003 ms foi provavelmente afetada por variabilidade do ambiente de execução. Isso não prova que toda a diferença seja ruído, mas impede classificar a segunda otimização como regressão confirmada nessa fase.

O resultado repetido é favorável: custo total e custo do RaySensor ficaram abaixo do baseline e da primeira otimização. Manter a implementação por enquanto e comparar com as demais fases sob a mesma revisão e carga. Não alterar geometria, quantidade de raios, alcance, FOV ou determinismo.


## Decisão de prioridade - 2026-11-29

Após a repetição do benchmark `alternative` (1,403 ms/passo, mediana de três rodadas), a regressão medida anteriormente não foi reproduzida. A segunda otimização do RaySensor permanece mantida. **Novas micro-otimizações do RaySensor ficam pausadas temporariamente**: o desempenho atual é suficiente para avançar na arquitetura e não há gargalo comprovado que justifique sacrificar tempo de desenvolvimento funcional.

A prioridade passa a ser aumentar a quantidade de experiência executada por segundo de tempo real:

- controle explícito da velocidade de execução por quantidade de ticks lógicos;
- passo temporal fixo preservado, sem aumentar o delta para "acelerar";
- renderização desacoplada da frequência de simulação;
- execução headless sem inicializar UI ou recursos gráficos;
- medição de throughput, população simultânea, memória e impacto da renderização.

O relógio fixo, o runner, o headless e a separação de pacotes já aparecem na implementação/documentação; não serão considerados concluídos apenas por existirem. O próximo trabalho é auditar sua integração e validar os contratos. Otimizações de sensores, física ou rede serão retomadas quando benchmarks de carga completa apontarem um limite concreto. Decisão detalhada: [ADR-013](decisions/ADR-013-simulation-speed-and-headless-execution.md).
