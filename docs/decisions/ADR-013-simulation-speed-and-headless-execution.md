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
2. Auditar a separação entre engine e rendering e os pontos que ainda importam UI no caminho de execução.
3. Confirmar que o modo headless não inicializa recursos gráficos.
4. Definir controle explícito de velocidade como orçamento de ticks por ciclo de coordenação, preservando o passo fixo.
5. Definir política de renderização desacoplada, incluindo descarte de quadros visuais atrasados sem descartar ticks.
6. Medir execução headless e visual sob a mesma seed/carga e comparar resultados.
7. Medir escalabilidade populacional e workers, respeitando determinismo e limites de memória.
8. Adicionar testes de pausa, retomada, passo único, velocidade acelerada, cancelamento e equivalência de estado lógico entre ritmos de apresentação.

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


## Auditoria inicial do código existente - 2026-11-29

Arquivos inspecionados na branch `main`:

- `engine/clock.py`: `SimulationClock` já mantém `fixed_delta_seconds` e acumulador, mas limita a atualização a `max_steps_per_frame` (padrão 8). Não há fator de velocidade configurável.
- `engine/runner.py`: `SimulationRunner` já oferece start, pause, resume, stop, avanço por frame e passo único. Não expõe controle de velocidade nem orçamento variável de ticks por ciclo.
- `engine/headless.py`: `run_headless` executa quantidade fixa de passos por `step_once`, sem importar rendering. É um caminho simples de execução offline, não um controlador de velocidade em tempo real.
- `engine/population_runner.py`: `PopulationRunner.step_all` avança a população em lockstep, com ordem estável ou pool de threads; `run_batch` executa até a população terminar ou um orçamento ser atingido. Não oferece ainda uma sessão contínua pausável com velocidade ajustável.
- `rendering/application.py`: a janela chama `advance_frame` e renderiza o mundo em cada callback visual. A frequência de desenho ainda não possui configuração independente explícita.

### Lacunas confirmadas pela leitura do código

1. Falta uma API explícita de velocidade que controle quantos ticks fixos são processados por unidade de tempo real.
2. O limite de 8 passos por frame pode impedir acompanhar velocidades altas e acumular atraso; simplesmente multiplicar o delta seria semanticamente incorreto.
3. O caminho headless existe e não depende da UI, mas é orientado a quantidade fixa de passos, não a sessões controláveis.
4. A população possui execução em lote e lockstep, mas ainda precisa de uma abstração de sessão/controle para pausar, retomar, limitar ticks por ciclo e reportar throughput continuamente.
5. A renderização está em pacote separado, porém o adaptador visual ainda desenha em todo callback; falta desacoplar explicitamente a frequência de apresentação da frequência lógica.

### Próxima unidade de implementação

Começar pelo relógio/runner de mundo isolado, adicionando controle explícito de velocidade e orçamento de ticks sem alterar `fixed_delta_seconds`. Criar testes determinísticos comparando estados após o mesmo número de ticks em velocidades diferentes. Depois aplicar o mesmo contrato ao runner populacional e, por fim, desacoplar a frequência visual. O modo headless e os limites de execução devem continuar funcionando.
