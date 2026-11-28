# Protocolos de pesquisa controlada (Fase 22)

`neural_link_game.lab.research` fornece uma matriz explícita de variantes para comparar experimentos sem alterar o modo padrão do laboratório.

## Controles mantidos equivalentes

- mesma fase e revisão;
- mesmos seeds em todas as variantes;
- mesmo tamanho de população;
- mesma quantidade de gerações;
- mesma configuração inicial de camadas ocultas;
- execução sequencial determinística (a matriz rejeita `parallel=True`).

Cada variante pode ativar mutação topológica, comunicação neural cooperativa, papéis one-hot fixos ou randomizados por seed, ObservationMask e replay de memória episódica/coletiva. A política de retenção configurável limita idade em gerações, quantidade recuperada por contexto e confiança mínima. A filtragem ocorre apenas na consulta: registros persistidos não são apagados nem compactados. A opção `memory_consolidate_exact_duplicates` agrega somente registros com payload/experiência exatamente iguais e preserva IDs de origem, suporte e rastreabilidade. Factories de memória devem criar bancos isolados por variante/seed. A matriz inclui métricas descritivas por papel e máscara aplicada. Para um contraste causal de papéis, `ResearchProtocol.validate_role_intervention(control, treatment)` exige controle sem papéis, tratamento com distribuição balanceada e randomização por seed, além de verificar que nenhuma outra configuração da variante difere. A atribuição é embaralhada com um fluxo pseudoaleatório separado da inicialização neural e a atribuição efetiva de cada seed fica no registro. O relatório de desenho não declara resultado causal; isso depende de executar e analisar o protocolo. O resultado contém métricas por geração, taxa de sucesso final, score médio/melhor, diversidade, assinaturas topológicas, diferenças contra baseline e indicação explícita de resultado negativo. Para cada variante, os seeds pareados com o baseline recebem intervalo bootstrap percentil de 95% e teste bilateral de permutação por inversão de sinais (exato até 16 pares; Monte Carlo acima disso). Amostras insuficientes são marcadas explicitamente. Limitações declaradas acompanham cada registro. A configuração de retenção usada por cada variante também é gravada por geração, incluindo a declaração de que não há exclusão de dados persistidos.

## Exemplo

```python
from neural_link_game.lab.research import (
    ResearchMatrixRunner, ResearchProtocol, ResearchVariant,
)
from neural_link_game.evolution.topology import TopologyMutationConfig

protocol = ResearchProtocol(
    protocol_id="topology-vs-baseline-v1",
    seeds=(11, 22, 33),
    population_size=20,
    generation_count=30,
    baseline_variant_id="baseline",
    variants=(
        ResearchVariant("baseline", "MLP fixa"),
        ResearchVariant(
            "topology", "Mutação topológica",
            topology_mutation=TopologyMutationConfig(),
            limitations=("distância genética entre topologias é heurística",),
        ),
    ),
)
result = ResearchMatrixRunner().run(phase, protocol)
result.write_json("experiments/research/topology-vs-baseline-v1.json")
```

A execução acima é apenas um exemplo de uso. Nenhum protocolo foi executado durante a implementação. O arquivo de saída não sobrescreve resultados existentes.

## Transferência entre famílias

`SkillTransferMatrixEvaluator` recebe um SkillLedger, o mapeamento fase→família e os perfis sensório-motores de destino. Registra compatibilidade e razões de bloqueio por par origem/destino. Isso avalia elegibilidade de transferência, não transferência efetiva de pesos, política ou desempenho.

## Limitações

- A matriz cobre especialização por papéis, observação parcial e replay controlado, mas não implementa aprendizado contínuo autônomo; efeitos causais ainda dependem da execução e análise dos protocolos.
- A análise estatística é exploratória: não aplica correção para comparações múltiplas, não substitui análise de variância/modelos hierárquicos e não prova causalidade. Significância só pode ser interpretada após executar protocolos com quantidade adequada de seeds.
- A matriz não afirma causalidade apenas por usar seeds iguais; diferenças estruturais e estocásticas devem ser registradas.
- Benchmarks e testes permanecem reservados à validação final.
