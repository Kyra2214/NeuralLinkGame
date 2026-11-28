# Curriculum e generalização

## Variações determinísticas de fases

O módulo `neural_link_game.curriculum` fornece `PhaseVariationGenerator`, que cria uma cópia independente de uma fase-fonte com:

- posição da chegada variada dentro dos limites do mapa;
- geometria de paredes, obstáculos, plataformas, portas e obstáculos móveis escalada conforme a dificuldade;
- identidade de fase própria para impedir que memória contextual da fase-fonte seja aplicada cegamente;
- metadados de proveniência com fase/revisão de origem, semente, índice da variação e dificuldade;
- IDs de entidades e objetivos preservados para manter as referências lógicas da fase.

A geração é determinística para a mesma fase, semente, índice e configuração. A dificuldade aceita valores de 0 a 1 e controla a amplitude das alterações. Em dificuldade zero, a posição da chegada permanece exatamente igual à fase-fonte; dificuldades maiores deslocam a chegada em torno da posição original, limitada aos contornos do mapa. A fase original não é modificada.

## Corredores alternativos

`AlternativeRouteGenerator` cria uma variante com corredor alternativo deslocando obstáculos reposicionáveis na direção perpendicular ao eixo início-chegada. A semente controla uma pequena variação determinística do deslocamento, e a variante registra estratégia, lado e afastamento nos metadados. O gerador exige início, chegada e ao menos um elemento `obstacle`; paredes estruturais não são movidas. O deslocamento é limitado aos contornos do mapa.

Essa operação altera a geometria do cenário, mas não prova por si só que existe uma rota fisicamente alcançável em todas as combinações. A validação de navegabilidade permanece reservada à etapa final.

## Mapas inéditos para avaliação

`NovelPhaseGenerator` cria uma fase com identidade própria a partir de uma fase-fonte, reorganizando deterministicamente os obstáculos dentro do mapa. O posicionamento mantém uma faixa livre em torno do segmento início-chegada e separação entre obstáculos, para preservar ao menos um corredor direto na geometria inicial. A fase recebe metadados `novel_evaluation_map` e a versão do gerador. Se não houver espaço suficiente para posicionar os obstáculos sem invadir o corredor, o gerador falha explicitamente em vez de produzir silenciosamente um mapa inválido.

Esse gerador produz layouts inéditos a partir de uma estrutura-base; não cria ainda novas mecânicas ou topologias arbitrárias. A navegabilidade com colisores e dimensões reais ainda precisa ser confirmada na validação final.

## Separação entre treino e avaliação

`PhaseDatasetSplitter` divide fases em conjuntos de treino e avaliação agrupando cada variante pela sua fase-fonte. Assim, uma fase original não fica no treino enquanto uma variante dela aparece na avaliação. A separação é determinística por semente, exige pelo menos duas fases-fonte distintas e garante ao menos uma fonte em cada conjunto. A proporção de avaliação é configurável entre 0 e 1, sem incluir os extremos.

A separação não cria sozinha fases inéditas: ela impede vazamento entre as fases fornecidas. A geração e curadoria de um conjunto suficientemente diverso continua sendo responsabilidade do pipeline de curriculum.

## Progressão gradual de dificuldade

`DifficultyScheduler` acompanha uma janela configurável de resultados booleanos. Quando a taxa de sucesso atinge o limiar superior, aumenta a dificuldade em um passo limitado; quando cai abaixo do limiar inferior, reduz em um passo. A faixa mínima/máxima, tamanho da janela, limiares e tamanho do passo são configuráveis. O estado, incluindo resultados recentes ainda não suficientes para uma decisão, pode ser serializado e restaurado.

A política não executa episódios nem decide sozinha quais mapas devem ser apresentados: ela fornece o nível de dificuldade atual para o orquestrador de curriculum. A conexão automática com o coordenador de evolução ainda está pendente.

## Limites atuais

Este primeiro submódulo não cria caminhos alternativos topológicos, não gera mapas completamente inéditos sem fase-fonte e não divide automaticamente conjuntos de treino/avaliação. Também não mede retenção ou transferência. Esses itens permanecem no roadmap e serão implementados nos próximos submódulos.

## Uso

```python
from neural_link_game.curriculum import (
    AlternativeRouteGenerator,
    PhaseDatasetSplitter,
    PhaseVariationGenerator,
)

generator = PhaseVariationGenerator()
variation = generator.generate(
    phase,
    seed=42,
    variation_index=0,
    difficulty=0.25,
)
variant_phase = variation.variant

route_variant = AlternativeRouteGenerator().generate(
    phase, seed=42, variation_index=1, side=-1
).variant
```

## Validação

Não foram executados testes ou builds durante a implementação do roadmap. A integração e os casos-limite do gerador estão reservados à etapa final de validação.
