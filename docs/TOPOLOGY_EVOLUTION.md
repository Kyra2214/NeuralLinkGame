# Evolução experimental de topologias neurais

## Implementação

`neural_link_game.evolution.topology` adiciona `TopologyMutationConfig` e `EvolvableTopologyMutator`. Cada mutação é determinística por seed e pode:

- adicionar um neurônio a uma camada oculta (ou criar a primeira camada oculta);
- remover um neurônio sem esvaziar a camada;
- podar uma conexão colocando seu peso em zero;
- reativar uma conexão zerada com peso inicial Xavier.

A poda/remoção é recusada quando desconectaria qualquer neurônio de saída de todos os caminhos de entrada. Pesos e biases não afetados são preservados.

`PopulationBreeder` aceita `topology_mutation_config` opcional. A mutação topológica ocorre após a mutação paramétrica nos descendentes não-elite. Elites preservam arquitetura e parâmetros. O seed da operação é derivado deterministicamente do seed de reprodução.

## Topologias heterogêneas

A população pode conter redes com diferentes quantidades de neurônios/camadas. Avaliação e preservação de diversidade usam `genetic_distance`, que combina diferença dos vetores serializados com penalidade de arquitetura. É uma heurística de pesquisa, não uma distância funcional entre redes. Checkpoints salvam a configuração de cada cérebro individualmente e reconstroem cada topologia sem exigir igualdade entre membros.

## Ativação

```python
from neural_link_game.evolution.topology import TopologyMutationConfig
from neural_link_game.evolution.coordinator import EvolutionCoordinator

coordinator = EvolutionCoordinator(
    topology_mutation_config=TopologyMutationConfig(
        add_neuron_probability=0.08,
        remove_neuron_probability=0.04,
        prune_connection_probability=0.04,
        regrow_connection_probability=0.04,
        maximum_neurons_per_layer=64,
    )
)
```

Sem configuração, o breeder mantém o comportamento anterior e não altera topologias.

## Limitações e validação pendente

- A métrica de distância é aproximada e pode comparar posições de parâmetros que mudaram de significado após alteração estrutural.
- A mutação preserva conectividade de entrada para todas as saídas, mas não garante melhoria de fitness.
- Não existe especiação, nichos, compatibilidade histórica ou crossover topológico.
- Os testes foram escritos, não executados. Nenhum experimento comparativo foi executado; a pesquisa deve comparar baseline fixo, mutação paramétrica e mutação topológica com seeds e fases idênticas.
