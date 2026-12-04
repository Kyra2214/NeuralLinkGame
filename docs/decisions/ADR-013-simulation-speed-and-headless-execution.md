# ADR-013: Priorizar controle de velocidade e execução da simulação

- **Status:** Aceita
- **Data:** 2026-11-29
- **Contexto:** NeuralLinkGame
- **Decisores:** projeto NeuralLinkGame

## Contexto

As otimizações recentes do `RaySensor` reduziram o custo em várias fases sem alterar a geometria ou a quantidade de raios. A repetição do benchmark `alternative` na segunda otimização mediu 1,403 ms por passo (mediana de três rodadas), contra 1,587 ms no baseline. A medição anterior de 2,003 ms não foi reproduzida e foi tratada como provável variabilidade do ambiente, não como regressão confirmada.

O custo atual por decisão é considerado suficiente para avançar no desenvolvimento funcional. Reduzir microssegundos adicionais não é prioridade enquanto não houver um limite real de desempenho que bloqueie experimentos.

O projeto já prevê relógio de passo fixo, runner, pausa/avanço de passo, separação lógica entre simulação e renderização e execução headless. A existência desses módulos não significa que todos os fluxos estejam integrados ou validados.

## Decisão

1. **Congelar temporariamente novas otimizações de baixo nível do RaySensor.** Manter a implementação atual e seus contratos geométricos.
2. **Priorizar a capacidade de controlar a velocidade da simulação**, sem confundir velocidade lógica do mundo com velocidade de renderização.
3. **Separar a taxa de atualização visual da taxa de passos da simulação.** A renderização pode pular quadros ou atualizar em frequência menor, sem pular ticks lógicos nem alterar a ordem das decisões.
4. **Preservar o passo fixo e o determinismo.** Acelerar significa executar mais ticks lógicos por segundo de parede, não aumentar arbitrariamente o delta temporal de cada tick.
5. **Fortalecer a execução headless.** A simulação deve poder rodar sem janela, câmera, UI ou custo de desenho.
6. **Medir capacidade e escalabilidade**, incluindo passos lógicos por segundo, indivíduos simultâneos, custo por indivíduo, uso de memória e impacto de renderização.
7. **Retomar otimizações de sensores/física/rede somente quando medições representativas identificarem um gargalo que limite a carga desejada.**

## Distinções obrigatórias

- **Passo lógico:** unidade fixa de evolução do mundo, física, sensores, cérebro, ações e consequências.
- **Velocidade de execução:** quantidade de passos lógicos processados por segundo de tempo real.
- **Taxa de renderização:** frequência com que o estado visual é apresentado.
- **Aceleração da simulação:** executar mais passos lógicos por segundo, mantendo o mesmo delta fixo por passo e a mesma semântica.
- **Alterar o delta temporal:** muda a escala temporal da física e pode alterar resultados; não é o mecanismo padrão de aceleração.

## Plano de trabalho

1. Auditar o relógio, runner, pausa, passo único e limites de execução já existentes.
2. Auditar a separação entre engine e interface e os pontos que ainda importam UI no caminho de execução.
3. Confirmar que o modo headless não inicializa recursos gráficos.
4. Definir controle explícito de velocidade como orçamento de ticks por ciclo de coordenação, preservando o passo fixo.
5. Definir política de renderização desacoplada, incluindo descarte de quadros visuais atrasados sem descartar ticks.
6. Medir execução headless e visual sob a mesma seed/carga e comparar resultados.
7. Medir escalabilidade populacional e workers, respeitando determinismo e limites de memória.
8. Adicionar testes de pausa, retomada, passo único, velocidade acelerada, cancelamento e equivalência de estado lógico entre ritmos de apresentação.

## Implementação parcial — CP-079 (2026-12-04)

- `SimulationRunner.advance_ticks(tick_budget)` executa um orçamento explícito de ticks lógicos em um ciclo de coordenação do runner de mundo.
- Cada tick continua usando exatamente `clock.fixed_delta_seconds`; a aceleração não altera o delta temporal nem depende do tempo de parede.
- `advance_frame(elapsed_seconds)` permanece como caminho de tempo real com acumulador. O caminho populacional já possuía orçamento equivalente: `LiveRun.advance(steps)` e `experiments.live_step` limitam a quantidade de rodadas por chamada (máximo 500).
- No Android, `LiveSpeed` oferece lotes de 1, 5 e 25 ticks por chamada, com intervalos distintos; `LiveScreen` interpola a posição visual entre quadros. Portanto, o controle de velocidade e parte do desacoplamento visual já estavam integrados antes do CP-079.
- O modo headless usa somente engine/world e não importa componentes gráficos. A fronteira de imports também é protegida por `scripts/check_core_boundaries.py`.
- Foram adicionados testes de contrato para orçamento exato, pausa/retomada, orçamento zero e entradas inválidas. **Os testes não foram executados nesta missão** e ficam reservados à validação final.
- Ainda pendentes nesta ADR: benchmark comparável headless/visual em aparelho e comprovação de comportamento sob atraso de renderização; não há medição física nesta etapa.

## Critérios de aceitação

- Mesmo seed, mesma fase e mesma sequência de ticks produzem o mesmo estado lógico, independentemente da taxa de renderização.
- Velocidade acelerada aumenta passos lógicos por segundo de parede sem alterar o delta fixo por tick.
- Execução headless não importa nem instancia componentes gráficos.
- Pausa impede novos ticks; passo único executa exatamente um tick; retomada continua do estado correto.
- Limites de tempo, passos, workers e memória continuam aplicados em todas as velocidades.
- Resultados de benchmark registram carga, seed, número de indivíduos, ticks, workers, modo visual/headless, velocidade configurada, throughput e memória.
- Nenhum ganho é declarado sem medições repetíveis e comparáveis.

## Fora do escopo desta decisão

- Não reduzir raios, alcance, campo de visão, frequência de observação ou precisão geométrica.
- Não alterar a semântica do passo fixo para simular aceleração.
- Não introduzir paralelismo não determinístico apenas para aumentar throughput.
- Não declarar que o suporte atual a headless/velocidade está totalmente integrado ou validado antes da auditoria e dos testes.

## Consequências

O foco imediato sai da micro-otimização isolada do RaySensor e passa para a capacidade de executar mais experiência útil por unidade de tempo real. O desempenho continua sendo medido, mas a otimização passa a ser orientada por gargalos observados em cargas completas.
