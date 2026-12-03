# Protocolos de pesquisa controlada (Fase 22)

`neural_link_game.lab.research` fornece uma matriz explícita de variantes para comparar experimentos sem alterar o modo padrão do laboratório.

## Controles mantidos equivalentes

- mesma fase e revisão;
- mesmos seeds em todas as variantes;
- mesmo tamanho de população;
- mesma quantidade de gerações;
- mesma configuração inicial de camadas ocultas;
- execução sequencial determinística (a matriz rejeita `parallel=True`).

Cada variante pode ativar mutação topológica, comunicação neural cooperativa, papéis fixos one-hot, ObservationMask e replay de memória episódica privada. A memória coletiva pode registrar e fornecer fatos/evidências contextualizados, mas não reproduz ações nem transmite vetores, coordenadas, posições ou rotas aos agentes. A política de retenção configurável limita idade em gerações, quantidade recuperada por contexto e confiança mínima. A filtragem ocorre apenas na consulta: registros persistidos não são apagados nem compactados. Factories de memória devem criar bancos isolados por variante/seed. A matriz inclui métricas descritivas por papel e máscara aplicada. O resultado contém métricas por geração, taxa de sucesso final, score médio/melhor, diversidade, assinaturas topológicas, diferenças contra baseline e indicação explícita de resultado negativo. Para cada variante, os seeds pareados com o baseline recebem intervalo bootstrap percentil de 95% e teste bilateral de permutação por inversão de sinais (exato até 16 pares; Monte Carlo acima disso). Amostras insuficientes são marcadas explicitamente. Limitações declaradas acompanham cada registro. A configuração de retenção usada por cada variante também é gravada por geração, incluindo a declaração de que não há exclusão de dados persistidos.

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

- As variantes ainda não cobrem especialização, observação parcial ou aprendizado contínuo.
- A análise estatística é exploratória: não aplica correção para comparações múltiplas, não substitui análise de variância/modelos hierárquicos e não prova causalidade. Significância só pode ser interpretada após executar protocolos com quantidade adequada de seeds.
- A matriz não afirma causalidade apenas por usar seeds iguais; diferenças estruturais e estocásticas devem ser registradas.
- Benchmarks e testes permanecem reservados à validação final.


## Adendo de validação — 2026-12-03

As frases anteriores que diziam que os testes automatizados estavam “reservados para a validação final” descrevem o estado da documentação na data original e estão superadas quanto à execução da suíte Python. O CI #270 executou o conjunto completo de testes do repositório: 491 aprovados, 2 ignorados, 1 aviso e 9 subtests aprovados ([execução](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47005266940)).

O log não apresenta uma contagem individual por subsistema, portanto este resultado não deve ser interpretado como prova de que cada requisito descrito neste documento está coberto por um teste específico. O workflow não executa JUnit/Kotlin, testes instrumentados ou validação em aparelho. Experimentos empíricos, benchmarks e cenários físicos mais amplos continuam pendentes quando não houver evidência específica registrada.
