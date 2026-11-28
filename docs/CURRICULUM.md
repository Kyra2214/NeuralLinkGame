# Curriculum e generalização

## Variações determinísticas de fases

O módulo `neural_link_game.curriculum` fornece `PhaseVariationGenerator`, que cria uma cópia independente de uma fase-fonte com:

- posição da chegada variada dentro dos limites do mapa;
- geometria de paredes, obstáculos, plataformas, portas e obstáculos móveis escalada conforme a dificuldade;
- identidade de fase própria para impedir que memória contextual da fase-fonte seja aplicada cegamente;
- metadados de proveniência com fase/revisão de origem, semente, índice da variação e dificuldade;
- IDs de entidades e objetivos preservados para manter as referências lógicas da fase.

A geração é determinística para a mesma fase, semente, índice e configuração. A dificuldade aceita valores de 0 a 1 e controla a amplitude das alterações. Em dificuldade zero, a posição da chegada permanece exatamente igual à fase-fonte; dificuldades maiores deslocam a chegada em torno da posição original, limitada aos contornos do mapa. A fase original não é modificada.

## Limites atuais

Este primeiro submódulo não cria caminhos alternativos topológicos, não gera mapas completamente inéditos sem fase-fonte e não divide automaticamente conjuntos de treino/avaliação. Também não mede retenção ou transferência. Esses itens permanecem no roadmap e serão implementados nos próximos submódulos.

## Uso

```python
from neural_link_game.curriculum import PhaseVariationGenerator

generator = PhaseVariationGenerator()
variation = generator.generate(
    phase,
    seed=42,
    variation_index=0,
    difficulty=0.25,
)
variant_phase = variation.variant
```

## Validação

Não foram executados testes ou builds durante a implementação do roadmap. A integração e os casos-limite do gerador estão reservados à etapa final de validação.
