# Curriculum e generalização

## Variações determinísticas de fases

O módulo `neural_link_game.curriculum` fornece `PhaseVariationGenerator`, que cria uma cópia independente de uma fase-fonte com:

- posição da chegada variada dentro dos limites do mapa;
- geometria de paredes, obstáculos, plataformas, portas e obstáculos móveis escalada conforme a dificuldade;
- identidade de fase própria para impedir que memória contextual da fase-fonte seja aplicada cegamente;
- metadados de proveniência com fase/revisão de origem, semente, índice da variação e dificuldade;
- IDs de entidades e objetivos preservados para manter as referências lógicas da fase;
- metadados curriculares existentes (habilidades, coorte e origem de transferência) preservados junto da nova proveniência.

A geração é determinística para a mesma fase, semente, índice e configuração. A dificuldade aceita valores de 0 a 1 e controla a amplitude das alterações. Em dificuldade zero, a posição da chegada permanece exatamente igual à fase-fonte; dificuldades maiores deslocam a chegada em torno da posição original, limitada aos contornos do mapa. A fase original não é modificada.

## Corredores alternativos

`AlternativeRouteGenerator` cria uma variante com corredor alternativo deslocando obstáculos reposicionáveis na direção perpendicular ao eixo início-chegada. A semente controla uma pequena variação determinística do deslocamento, e a variante registra estratégia, lado e afastamento nos metadados. O gerador exige início, chegada e ao menos um elemento `obstacle`; paredes estruturais não são movidas. O deslocamento é limitado aos contornos do mapa.

Essa operação altera a geometria do cenário, mas não prova por si só que existe uma rota fisicamente alcançável em todas as combinações. A validação de navegabilidade permanece reservada à etapa final.

## Mapas inéditos para avaliação

`NovelPhaseGenerator` cria uma fase com identidade própria a partir de uma fase-fonte, reorganizando deterministicamente os obstáculos dentro do mapa. O posicionamento mantém uma faixa livre em torno do segmento início-chegada e separação entre obstáculos, para preservar ao menos um corredor direto na geometria inicial. A fase recebe metadados `novel_evaluation_map` e a versão do gerador. Se não houver espaço suficiente para posicionar os obstáculos sem invadir o corredor, o gerador falha explicitamente em vez de produzir silenciosamente um mapa inválido.

Esse gerador produz layouts inéditos a partir de uma estrutura-base; não cria ainda novas mecânicas ou topologias arbitrárias. A navegabilidade com colisores e dimensões reais ainda precisa ser confirmada na validação final.

## Separação entre treino e avaliação

`PhaseDatasetSplitter` divide fases em conjuntos de treino e avaliação agrupando cada variante pela sua fase-fonte. Assim, uma fase original não fica no treino enquanto uma variante dela aparece na avaliação. A separação é determinística por semente, exige pelo menos duas fases-fonte distintas, rejeita identidades de fase duplicadas/inconsistentes e garante ao menos uma fonte em cada conjunto. A proporção de avaliação é configurável entre 0 e 1, sem incluir os extremos.

A separação não cria sozinha fases inéditas: ela impede vazamento entre as fases fornecidas. A geração e curadoria de um conjunto suficientemente diverso continua sendo responsabilidade do pipeline de curriculum.

## Progressão gradual de dificuldade

`DifficultyScheduler` acompanha uma janela configurável de resultados booleanos. Quando a taxa de sucesso atinge o limiar superior, aumenta a dificuldade em um passo limitado; quando cai abaixo do limiar inferior, reduz em um passo. A faixa mínima/máxima, tamanho da janela, limiares e tamanho do passo são configuráveis. O estado, incluindo resultados recentes ainda não suficientes para uma decisão, pode ser serializado e restaurado.

A política não executa episódios nem decide sozinha quais mapas devem ser apresentados: ela fornece o nível de dificuldade atual para o orquestrador de curriculum.

## Orquestração de treino entre fases

`CurriculumTrainingOrchestrator` conecta o scheduler ao `EvolutionCoordinator`. Em cada geração, usa a taxa de conclusão da população executada para produzir uma observação agregada (a geração é considerada bem-sucedida quando a taxa atinge `generation_success_threshold`). A janela do scheduler, portanto, representa gerações, e não indivíduos.

Após cada geração, o provedor de fases recebe `(dificuldade, próxima_geração, seed)` e retorna uma nova `PhaseDocument`. O orquestrador recria os episódios da próxima geração nessa fase, preservando IDs, linhagem e uma cópia integral dos pesos/biases de cada cérebro. A conexão dos sensores valida a compatibilidade da interface antes de substituir os episódios. Se a construção de qualquer episódio falhar, a troca não é aplicada parcialmente.

O estado serializável do scheduler, ledger de habilidades, observações de retenção/transferência e resultados por coorte é mantido nos metadados da população. Quando há repositório de checkpoints, o orquestrador grava checkpoints adicionais nas fronteiras de troca de fase e também no encerramento, para preservar o estado curricular final. A restauração desses dados ocorre automaticamente ao iniciar com uma população que contenha os metadados.

Uso básico:

```python
from neural_link_game.curriculum import CurriculumTrainingOrchestrator

trainer = CurriculumTrainingOrchestrator(
    coordinator,
    phase_provider=lambda difficulty, generation, seed: variation_generator.generate(
        source_phase,
        seed=seed,
        variation_index=generation,
        difficulty=difficulty,
    ).variant,
)
result = trainer.run(
    population,
    generation_count=100,
    seed=123,
    parallel=True,
)
```

O provedor é responsável por escolher a fase-fonte, aplicar as variações desejadas e manter a dimensão/semântica dos sensores compatível. O limiar de sucesso por geração e a política de dificuldade são configuráveis.

## Registro explícito de habilidades

Uma fase pode declarar habilidades em `phase.metadata["curriculum"]["skills"]`. Cada entrada contém `skill_id`, `objective_ids` e uma descrição opcional. Exemplo:

```python
phase.metadata.setdefault("curriculum", {})["skills"] = [
    {
        "skill_id": "coletar-chave",
        "description": "Coletar a chave antes de alcançar a saída",
        "objective_ids": ["collect-key"],
    }
]
```

`SkillLedger` registra, por indivíduo, fase, revisão, geração e episódio, quais objetivos exigidos foram efetivamente concluídos. Uma habilidade só é marcada como demonstrada quando todos os IDs declarados aparecem com estado `completed`; score, sobrevivência ou conclusão genérica da fase não são usados como substitutos. Evidências negativas/incompletas também ficam registradas, permitindo comparar tentativas posteriores. O ledger é serializado nos metadados da população e acompanha os checkpoints.

## Retenção e reintrodução de fases

`RetentionTracker` agenda uma nova avaliação após um intervalo configurável de gerações, usando somente habilidades que já possuem demonstração explícita. Como a evolução substitui os membros a cada geração, a avaliação é atribuída aos descendentes atuais do demonstrador usando o grafo de genealogia; cada resultado preserva o ID do membro que originou a habilidade. `PhaseReintroductionScheduler` recebe um arquivo de fases-fonte e seleciona deterministicamente, por seed, até o limite configurado de fases vencidas por geração. O `CurriculumTrainingOrchestrator` pode receber esse scheduler; quando há uma avaliação vencida, a fase arquivada é reapresentada antes de pedir uma nova variação ao provedor. A fase é copiada antes de receber os metadados específicos de cada descendente.

Na reintrodução, os objetivos que compõem cada habilidade são verificados novamente. O resultado é registrado por indivíduo, habilidade, fase-fonte e geração original, com o intervalo transcorrido. A taxa de retenção considera apenas avaliações efetivamente realizadas. Para habilitar o fluxo, forneça `reintroduction_scheduler=PhaseReintroductionScheduler(phase_archive={...})` e mantenha as definições de habilidades na metadata da fase arquivada.

## Transferência entre fases

Uma fase-alvo pode declarar `phase.metadata["curriculum"]["transfer_from_phase_id"]` e repetir as definições explícitas de habilidades/objetivos relevantes. O orquestrador compara a conclusão dos objetivos na fase-alvo com evidência anterior da mesma habilidade na fase-fonte, aceitando também os IDs dos progenitores diretos do indivíduo. `TransferTracker` mantém tentativas elegíveis e taxa de transferência; uma execução sem evidência na origem não é contada como transferência positiva.

## Detecção de dependência de mapas decorados

`OverfittingDetector` compara taxas de sucesso de coortes explicitamente rotuladas como `training`, `evaluation` e `novel`. O orquestrador registra os resultados por episódio e classifica mapas com metadata `novel_evaluation_map` como `novel`; outras fases são `training` por padrão. Para fases do conjunto de avaliação, defina `phase.metadata["curriculum"]["cohort"] = "evaluation"`. O relatório calcula as diferenças treino-avaliação e treino-mapa-inédito e sinaliza dependência excessiva quando alguma diferença positiva ultrapassa o limite configurado. Amostras ausentes são reportadas como `None`, não como zero.

## Limites atuais

A implementação atual cobre variações, corredores alternativos, mapas inéditos baseados em fase-fonte, separação sem vazamento, progressão, habilidades explícitas, retenção por linhagem, transferência e comparação entre coortes. Ainda não gera topologias arbitrárias nem novas mecânicas; a navegabilidade física real dos mapas e a eficácia empírica do curriculum permanecem pendentes de validação final.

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
