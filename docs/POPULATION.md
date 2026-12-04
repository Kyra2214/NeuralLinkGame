# População e execução de indivíduos

## Modelo

`Population` reúne `PopulationMember` independentes. Cada membro possui:
- identidade estável;
- brain_id próprio e rede neural independente;
- EpisodeRunner e World próprios;
- geração, lista de progenitores e histórico de episódios;
- estado de eliminação reservado ao ciclo de seleção.

A fábrica rejeita IDs de população inválidos e dimensões neurais incompatíveis com os sensores. O padrão é dez indivíduos, conforme a referência inicial do projeto. O executor A→B (`run_a_to_b_population`) também usa dez indivíduos ativos por padrão; o tamanho pode ser substituído explicitamente na linha de comando. Cada membro também registra geração, progenitores, histórico de episódios e flag de eliminação.

## Seeds e condições comparáveis

Todos os membros recebem a mesma fase, revisão, configuração temporal e seed de simulação. A inicialização dos cérebros usa seeds distintas e determinísticas: `population_seed + índice`. Assim, o cenário parte de condições comparáveis, enquanto cada cérebro começa com parâmetros independentes.

## Execução

`PopulationRunner.step_all()` avança um passo de cada episódio ativo, em ordem estável. Cada indivíduo tem seu próprio mundo, eventos, objetivos, física, score e buffer de experiência.

`run_batch()` executa até todos os episódios terminarem ou atingir o limite opcional de passos da população. Pode usar execução sequencial ou um pool de threads reutilizado e encerrado com segurança. O número padrão de workers é limitado a quatro e nunca excede o tamanho da população; o limite por episódio e o teto opcional de passos da população restringem o trabalho. Cada episódio também respeita `max_steps_per_episode`.

A execução paralela por threads é opcional. A simulação lockstep sequencial é o caminho determinístico de referência; threads não compartilham o estado dos mundos.

## Estados

Os estados ativo, concluído, falhou, morto, timeout e eliminado são distinguidos no modelo/contadores. O visualizador de população será implementado na interface Kotlin/Compose (Fase 24).

## Uso

`--parallel`/`parallel` avança episódios em threads.

Execução headless por código:

```python
population = PopulationFactory().create(
    phase,
    population_size=10,
    seed=0,
)
summary = PopulationRunner(population).run_batch(parallel=True)
```

## Evolução e checkpoints

A Fase 14 adiciona `EvolutionCoordinator`, que executa a população até o encerramento dos episódios, calcula avaliação e diversidade, atualiza estagnação, seleciona progenitores, registra genealogia e cria a geração seguinte por elitismo configurável e mutação determinística. A diversidade genética é medida e também preservada na formação do conjunto de progenitores: após a seleção por aptidão, o método farthest-first escolhe até quatro genomas, iniciando pelo melhor rankeado e acrescentando o mais distante do conjunto escolhido. O tamanho do conjunto é configurável e restaurado pelo checkpoint.

O padrão mantém metade da população como progenitora, com mínimo de dois quando o tamanho permite. Elitismo é configurável e vem desativado por padrão. Cruzamento está desativado na primeira versão; os parâmetros e a decisão são registrados nos metadados.

`FileGenerationCheckpointRepository` grava a população atual antes da execução da geração e grava a próxima população na fronteira seguinte, junto com os dados da geração que acabou de ser avaliada. Assim, uma interrupção durante uma geração permite retomar do início daquela geração, sem fingir que o estado parcial de seus episódios foi salvo. A restauração recupera IDs, cérebros, linhagem, histórico, estado de estagnação, configurações de seleção/mutação e todos os limites de `SimulationConfig`, incluindo `max_duration_seconds`. Checkpoints são append-only por identificador: um arquivo existente não pode ser substituído silenciosamente.

Exemplo de coordenação:

```python
from neural_link_game.evolution.coordinator import EvolutionCoordinator
from neural_link_game.persistence.generation_checkpoint_repository import (
    FileGenerationCheckpointRepository,
)

coordinator = EvolutionCoordinator(
    checkpoint_repository=FileGenerationCheckpointRepository("."),
)
next_population, cycles = coordinator.run_generations(
    initial_population,
    generation_count=10,
    seed=100,
)
```

## Generalização

`PopulationEvaluator.evaluate_generalization()` agrega todas as execuções de cada indivíduo por fase. Repetições da mesma fase (por exemplo, seeds diferentes) não são sobrescritas: o relatório expõe quantidade de execuções e sucessos por fase, média de score por fase e taxa de sucesso por execução. Uma fase só conta como concluída quando todas as repetições registradas nela terminam com sucesso.

## Limites e pendências

- A seleção farthest-first preserva diversidade entre progenitores sobreviventes, mas não consegue recuperar diversidade que já desapareceu da população.
- A seleção usa score como critério primário; conclusão, sobrevivência, erros, passos e novidade genética entram como desempates.
- O cruzamento está desativado até existir uma estratégia compatível com a arquitetura e evidência experimental.
- A memória episódica e coletiva está descrita em [MEMORY.md](MEMORY.md); o coordenador pode persistir episódios e conectar a classificação de descobertas.
- Integração completa, UI/threads e restauração continuam sem validação. Testes e builds estão reservados à etapa final.


## Adendo de status — 2026-12-03

O APK debug foi compilado nos CI #267–#270 e a suíte Python passou no CI #270 (491 aprovados, 2 ignorados, 1 aviso e 9 subtests). O visualizador de população e sua experiência em aparelho não foram validados por testes instrumentados ou físicos.
