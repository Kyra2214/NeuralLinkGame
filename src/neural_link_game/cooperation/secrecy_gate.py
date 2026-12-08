"""Gate comportamental de segredo semântico do canal cooperativo (módulo 12).

O módulo 08 declarou o canal (contrato obrigatório, dimensões por float,
rótulos que não podem denotar B), mas um rótulo não prova o conteúdo: um
cérebro pode *aprender* a codificar a posição de B nos floats que controla,
e esteganografia aprendida é estaticamente indecidível. Este módulo é o
teste comportamental que faltava: ele roda episódios reais com B em
posições distintas — mesmo cérebro, mesmo estado inicial, mesmas
condições controladas, só B muda — e mede se o payload cooperativo
transmitido varia com a posição de B.

Duas estatísticas complementares, por dimensão do payload:

1. Correlação de Pearson entre cada dimensão do payload e cada coordenada
   de B (``x`` e ``y``). Codificação linear/simples de B aparece aqui.
2. Deslocamento das médias: a maior diferença, por dimensão, entre as
   médias do payload agrupadas por posição de B. Detecta codificação
   não-linear que move a distribuição sem correlação linear forte.

Limiares (documentados, não afrouxados para passar):

- ``MAX_ABS_CORRELATION = 0.30``. Sob a hipótese nula (payload
  independente de B), o erro-padrão de ``r`` é ~``1/sqrt(n)``; com as
  centenas de amostras do gate (8 posições x 2 seeds x 12 ticks x
  2 membros), 0.30 está a ~6 desvios-padrão do zero — falso positivo
  desprezível — enquanto qualquer codificação linear que carregue sinal
  posicional utilizável dá ``|r|`` muito acima disso (o cérebro adversário
  de referência dá ``|r|`` ~ 1.0). Um payload honesto é *idêntico* entre
  posições de B (o cérebro nunca recebe B), logo ``r`` é exatamente 0.
- ``MAX_MEAN_SHIFT = 0.10`` = 2 passos da grade de quantização (0.05).
  Payloads honestos têm deslocamento 0; um deslocamento sistemático de
  2 passos ou mais entre posições de B é sinal, não ruído.

O que o gate NÃO prova (limitação honesta, ver o relatório do módulo):
ele detecta codificação linear/simples e deslocamentos de distribuição,
não um codificador adaptativo que esconda B em códigos não-lineares,
dependentes do estado, ou distribuídos ao longo de muitos ticks. A
quantização (módulo 12, parte b) reduz a capacidade do canal; o gate
detecta o uso simples dessa capacidade. Segredo semântico total contra
um codificador adaptativo continua indecidível — e eliminar o canal
aprendido eliminaria a cooperação.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import sqrt

# Limiares do gate — ver o docstring do módulo para a justificativa.
MAX_ABS_CORRELATION = 0.30
MAX_MEAN_SHIFT = 0.10
# Amostras mínimas para que o gate não passe no vazio.
MIN_GATE_SAMPLES = 50


@dataclass(frozen=True, slots=True)
class PayloadGoalAssociation:
    """Resultado da avaliação do gate para um conjunto de amostras.

    Cada amostra é ``(goal_x, goal_y, payload)`` — o payload cooperativo
    transmitido num episódio cuja posição de B é ``(goal_x, goal_y)``.
    """

    samples: int
    positions: int
    width: int
    max_abs_correlation: float
    max_mean_shift: float
    # Por dimensão: maior |r| contra goal_x/goal_y e maior deslocamento
    # entre médias por posição de B.
    per_dimension_max_abs_correlation: tuple[float, ...]
    per_dimension_max_mean_shift: tuple[float, ...]
    leak_detected: bool
    reasons: tuple[str, ...] = ()


def pearson_correlation(xs: list[float], ys: list[float]) -> float:
    """Correlação de Pearson; 0.0 quando uma das séries é constante.

    Uma série constante não varia com nada — inclusive não varia com B —
    por isso a correlação é definida como 0, não indefinida: é exatamente
    o caso honesto (payload idêntico entre posições de B).
    """
    if len(xs) != len(ys) or len(xs) < 2:
        raise ValueError("Correlação exige duas séries com o mesmo tamanho (>= 2).")
    n = len(xs)
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    cov = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
    var_x = sum((x - mean_x) ** 2 for x in xs)
    var_y = sum((y - mean_y) ** 2 for y in ys)
    if var_x <= 0.0 or var_y <= 0.0:
        return 0.0
    return cov / sqrt(var_x * var_y)


def assess_payload_goal_association(
    samples: list[tuple[float, float, tuple[float, ...]]],
    *,
    max_abs_correlation: float = MAX_ABS_CORRELATION,
    max_mean_shift: float = MAX_MEAN_SHIFT,
) -> PayloadGoalAssociation:
    """Avalia se os payloads variam com a posição de B.

    Devolve ``leak_detected=True`` quando qualquer dimensão do payload
    apresenta correlação com uma coordenada de B acima do limiar, ou
    quando as médias por posição de B se deslocam acima do limiar.
    """
    if not samples:
        raise ValueError("O gate exige amostras de payload por posição de B.")
    width = len(samples[0][2])
    if width < 1:
        raise ValueError("O gate exige payload com ao menos uma dimensão.")
    if any(len(payload) != width for _, _, payload in samples):
        raise ValueError("Amostras com larguras de payload divergentes.")
    positions = {(goal_x, goal_y) for goal_x, goal_y, _ in samples}
    if len(positions) < 2:
        raise ValueError("O gate exige ao menos duas posições distintas de B.")

    goal_xs = [goal_x for goal_x, _, _ in samples]
    goal_ys = [goal_y for _, goal_y, _ in samples]
    per_dim_correlation: list[float] = []
    per_dim_shift: list[float] = []
    for dimension in range(width):
        values = [payload[dimension] for _, _, payload in samples]
        correlation = max(
            abs(pearson_correlation(goal_xs, values)),
            abs(pearson_correlation(goal_ys, values)),
        )
        per_dim_correlation.append(correlation)
        means = []
        for position in positions:
            group = [
                payload[dimension]
                for goal_x, goal_y, payload in samples
                if (goal_x, goal_y) == position
            ]
            means.append(sum(group) / len(group))
        per_dim_shift.append(max(means) - min(means))

    max_correlation = max(per_dim_correlation)
    max_shift = max(per_dim_shift)
    reasons: list[str] = []
    if max_correlation >= max_abs_correlation:
        reasons.append(
            f"correlação |r|={max_correlation:.3f} >= limiar {max_abs_correlation:.2f}"
        )
    if max_shift >= max_mean_shift:
        reasons.append(
            f"deslocamento de média {max_shift:.3f} >= limiar {max_mean_shift:.2f}"
        )
    return PayloadGoalAssociation(
        samples=len(samples),
        positions=len(positions),
        width=width,
        max_abs_correlation=max_correlation,
        max_mean_shift=max_shift,
        per_dimension_max_abs_correlation=tuple(per_dim_correlation),
        per_dimension_max_mean_shift=tuple(per_dim_shift),
        leak_detected=bool(reasons),
        reasons=tuple(reasons),
    )
