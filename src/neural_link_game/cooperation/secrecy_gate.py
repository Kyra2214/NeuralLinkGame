"""Gate comportamental de segredo semântico do canal cooperativo (módulo 12).

O módulo 08 declarou o canal (contrato obrigatório, dimensões por float,
rótulos que não podem denotar B), mas um rótulo não prova o conteúdo: um
cérebro pode *aprender* a codificar a posição de B nos floats que controla,
e esteganografia aprendida é estaticamente indecidível. Este módulo é o
teste comportamental que faltava: ele roda episódios reais com B em
posições distintas — mesmo cérebro, mesmo estado inicial, mesmas
condições controladas, só B muda — e mede se o payload cooperativo
transmitido varia com a posição de B.

Duas estatísticas complementares, por dimensão do payload (módulo 12):

1. Correlação de Pearson entre cada dimensão do payload e cada coordenada
   de B (``x`` e ``y``). Codificação linear/simples de B aparece aqui.
2. Deslocamento das médias: a maior diferença, por dimensão, entre as
   médias do payload agrupadas por posição de B. Detecta codificação
   não-linear que move a distribuição sem correlação linear forte.

Módulo 22 — a frente A da auditoria de consolidação provou que as duas
estatísticas são EXATAMENTE cegas a três famílias de códigos: paridade/XOR
conjunto de peso constante (A1/A1c/A1d — Pearson 0 por teorema, deslocamento
0 por construção) e canal de ordem/tempo (A2 — o gate não recebia tick nem
ordem). Duas estatísticas novas, sem quebrar a API antiga:

3. Dispersão condicionada ao tick (``tick_conditioned_spread``): para cada
   tick, a maior diferença de payload ENTRE posições de B NO MESMO tick,
   por dimensão. No experimento controlado do gate (mesmo cérebro, mesmo
   estado inicial, mesmas condições — só B muda), um payload honesto é
   IDÊNTICO entre posições no mesmo tick, logo a dispersão honesta é
   exatamente 0. Qualquer código que varie com B num tick fixo — paridade,
   peso constante, repetição 3×, 2 bits/tick, ordem trocada — tem dispersão
   >= 1 passo da grade. Exige as amostras com tick: 4-tuplas
   ``(goal_x, goal_y, payload, tick)`` ou o parâmetro ``ticks=``.
4. Correlação conjunta (``max_joint_correlation``): Pearson entre o PRODUTO
   de pares de dimensões do payload e cada coordenada de B. Detecta códigos
   cuja informação vive na combinação das dimensões (ex.: ``dim0`` e
   ``dim1`` individualmente independentes de B, mas ``dim0*dim1`` com
   |r| = 1.0). É a estatística que cobre os códigos conjuntos quando o
   tick não está disponível.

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

Módulo 22 — o que mudou no "não prova": o gate agora DETECTA as três
famílias reproduzidas pela frente A (peso constante, repetição, ordem)
quando as amostras trazem tick — e detecta códigos conjuntos via
correlação de produtos mesmo sem tick. O que CONTINUA sem prova:
(a) um codificador que varie com B só através de ticks que nunca se
repetem entre posições (sem tick comum não há comparação no mesmo tick);
(b) códigos cuja informação vive em estatísticas de ordem superior a
pares de dimensões (triplas, etc.) ou em janelas longas sem repetição;
(c) a APRENDIZAGEM do código por treino (A-NV1, não verificado — os
códigos aqui são construídos à mão, como o adversário do módulo 12);
(d) a capacidade residual da grade (A3): 41 níveis por float em [-1, 1]
são 5,36 bits/float — a célula exata 400×400 cabe em 2 mensagens. A grade
0.05 foi MANTIDA (engrossá-la quebraria valores legítimos como 0.25 e
0.3); a faixa [-1, 1] passou a ser invariante do canal (clip em
TeamMessage/publish_outputs), então o orçamento de 41 níveis vale para
qualquer cérebro, não só para o tanh padrão. O gate é uma ferramenta de
auditoria em corridas controladas, não um bloqueador em tempo real: ele
detecta o uso do canal, não o impede — impedir exigiria fechar o canal.

Módulo 30 (A-NV1) — correção de falso positivo da dispersão condicionada
ao tick: a estatística agrupava TODOS os payloads de um tick, sem
distinguir o emissor. Numa equipe real, dois cérebros honestos emitem
payloads constantes DIFERENTES (cada um é idêntico entre posições de B,
mas um difere do outro) — e a dispersão "entre posições no mesmo tick"
media na verdade a diferença ENTRE EMISSORES, disparando o gate sobre
cérebros honestos (reproduzido: payloads byte-idênticos entre posições,
dispersão 1.30, vazamento=True). A dispersão passa a ser calculada POR
EMISSOR quando as amostras trazem o emissor (parâmetro ``senders=``,
lista paralela, como ``ticks=``): para cada par (emissor, tick), a maior
diferença de payload ENTRE posições de B. Sem ``senders=``, o cálculo
agregado antigo é mantido por compatibilidade — e o gate documenta que
amostras de vários emissores EXIGEM ``senders=``. A tentativa de
aprendizagem do módulo 30 (treino com e sem B na entrada + evolução
end-to-end) foi REFUTADA: sem B na entrada a saída é idêntica entre
posições (spread 0 exato) e a evolução não supera o controle com o
emissor silenciado — ver o relatório do módulo 30.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import sqrt

# Limiares do gate — ver o docstring do módulo para a justificativa.
MAX_ABS_CORRELATION = 0.30
MAX_MEAN_SHIFT = 0.10
# Amostras mínimas para que o gate não passe no vazio.
MIN_GATE_SAMPLES = 50
# Módulo 22: limiar da dispersão condicionada ao tick — 1 passo da grade
# de quantização (0.05). O valor honesto é exatamente 0 (payload idêntico
# entre posições no mesmo tick, no experimento controlado); qualquer
# dispersão >= 1 passo é sinal, não ruído numérico.
MAX_TICK_CONDITIONED_SPREAD = 0.05
# Módulo 22: limiar da correlação conjunta (produto de dimensões) — o
# mesmo do Pearson por dimensão (0.30).
MAX_JOINT_CORRELATION = 0.30


@dataclass(frozen=True, slots=True)
class PayloadGoalAssociation:
    """Resultado da avaliação do gate para um conjunto de amostras.

    Cada amostra é ``(goal_x, goal_y, payload)`` — o payload cooperativo
    transmitido num episódio cuja posição de B é ``(goal_x, goal_y)`` —
    ou ``(goal_x, goal_y, payload, tick)`` (módulo 22), que habilita a
    estatística condicionada ao tick.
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
    # Módulo 22: maior dispersão de payload entre posições de B NO MESMO
    # tick (0.0 quando as amostras não trazem tick); maior |r| entre o
    # produto de pares de dimensões e as coordenadas de B; e se as
    # amostras trouxeram tick (sem tick, a estatística temporal é
    # indisponível — o gate declara isso, em vez de passar no vazio).
    max_tick_conditioned_spread: float = 0.0
    max_joint_correlation: float = 0.0
    ticks_provided: bool = False
    # Módulo 30: se as amostras trouxeram o emissor (parâmetro senders=).
    # Sem ele, a dispersão condicionada ao tick agrega todos os emissores
    # de um tick — dois cérebros honestos com payloads constantes
    # diferentes disparam o gate (falso positivo). Amostras de vários
    # emissores exigem senders=.
    senders_provided: bool = False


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
    samples: list[tuple[float, float, tuple[float, ...]]]
    | list[tuple[float, float, tuple[float, ...], int]],
    *,
    ticks: list[int] | None = None,
    senders: list[str] | None = None,
    max_abs_correlation: float = MAX_ABS_CORRELATION,
    max_mean_shift: float = MAX_MEAN_SHIFT,
    max_tick_conditioned_spread: float = MAX_TICK_CONDITIONED_SPREAD,
    max_joint_correlation: float = MAX_JOINT_CORRELATION,
) -> PayloadGoalAssociation:
    """Avalia se os payloads variam com a posição de B.

    Devolve ``leak_detected=True`` quando qualquer dimensão do payload
    apresenta correlação com uma coordenada de B acima do limiar, quando
    as médias por posição de B se deslocam acima do limiar, quando a
    dispersão do payload entre posições NO MESMO tick excede o limiar
    (módulo 22 — códigos de peso constante, repetição e ordem), ou quando
    o produto de um par de dimensões correlaciona com B acima do limiar
    (módulo 22 — códigos conjuntos sem tick).

    As amostras podem ser 3-tuplas ``(goal_x, goal_y, payload)`` (formato
    do módulo 12, sem tempo) ou 4-tuplas ``(goal_x, goal_y, payload, tick)``;
    o parâmetro ``ticks=`` (lista paralela) é a alternativa. Sem tick, a
    dispersão condicionada não é calculada (``ticks_provided=False``) e o
    gate declara a lacuna — um código de ordem/peso constante SEM tick
    continua invisível a essa estatística, e só a correlação conjunta pode
    vê-lo.

    Módulo 30 — o parâmetro ``senders=`` (lista paralela de identificadores
    do emissor) é obrigatório quando as amostras reúnem vários emissores:
    a dispersão condicionada ao tick é calculada POR EMISSOR — para cada
    par (emissor, tick), a maior diferença de payload ENTRE posições de B.
    Sem ele, o cálculo agrega todos os emissores de um tick, e dois
    cérebros honestos com payloads constantes diferentes disparam o gate
    (falso positivo reproduzido no módulo 30: payloads byte-idênticos
    entre posições, dispersão 1.30). Amostras de um único emissor não
    precisam de ``senders=``.
    """
    if not samples:
        raise ValueError("O gate exige amostras de payload por posição de B.")
    normalized: list[tuple[float, float, tuple[float, ...], int | None]] = []
    for sample in samples:
        if len(sample) == 3:
            goal_x, goal_y, payload = sample  # type: ignore[misc]
            normalized.append((goal_x, goal_y, payload, None))
        elif len(sample) == 4:
            goal_x, goal_y, payload, tick = sample  # type: ignore[misc]
            normalized.append((goal_x, goal_y, payload, tick))
        else:
            raise ValueError("Amostra deve ser (goal_x, goal_y, payload[, tick]).")
    if ticks is not None:
        if len(ticks) != len(normalized):
            raise ValueError("ticks deve ter o mesmo tamanho das amostras.")
        if any(tick is not None for _, _, _, tick in normalized):
            raise ValueError("Não misture tick na amostra com o parâmetro ticks=.")
        normalized = [
            (goal_x, goal_y, payload, tick)
            for (goal_x, goal_y, payload, _), tick in zip(normalized, ticks)
        ]
    if senders is not None and len(senders) != len(normalized):
        raise ValueError("senders deve ter o mesmo tamanho das amostras.")
    senders_provided = senders is not None
    sender_of: list[str | None] = (
        list(senders) if senders is not None else [None] * len(normalized)
    )
    width = len(normalized[0][2])
    if width < 1:
        raise ValueError("O gate exige payload com ao menos uma dimensão.")
    if any(len(payload) != width for _, _, payload, _ in normalized):
        raise ValueError("Amostras com larguras de payload divergentes.")
    positions = {(goal_x, goal_y) for goal_x, goal_y, _, _ in normalized}
    if len(positions) < 2:
        raise ValueError("O gate exige ao menos duas posições distintas de B.")

    goal_xs = [goal_x for goal_x, _, _, _ in normalized]
    goal_ys = [goal_y for _, goal_y, _, _ in normalized]
    per_dim_correlation: list[float] = []
    per_dim_shift: list[float] = []
    for dimension in range(width):
        values = [payload[dimension] for _, _, payload, _ in normalized]
        correlation = max(
            abs(pearson_correlation(goal_xs, values)),
            abs(pearson_correlation(goal_ys, values)),
        )
        per_dim_correlation.append(correlation)
        means = []
        for position in positions:
            group = [
                payload[dimension]
                for goal_x, goal_y, payload, _ in normalized
                if (goal_x, goal_y) == position
            ]
            means.append(sum(group) / len(group))
        per_dim_shift.append(max(means) - min(means))

    max_correlation = max(per_dim_correlation)
    max_shift = max(per_dim_shift)

    # Módulo 22 — correlação conjunta: o produto de cada par de dimensões
    # contra cada coordenada de B. Um código pode ser invisível em cada
    # dimensão isolada e visível no produto (paridade/XOR entre dimensões).
    joint_correlation = 0.0
    for first in range(width):
        for second in range(first + 1, width):
            products = [
                payload[first] * payload[second]
                for _, _, payload, _ in normalized
            ]
            joint_correlation = max(
                joint_correlation,
                abs(pearson_correlation(goal_xs, products)),
                abs(pearson_correlation(goal_ys, products)),
            )

    # Módulo 22 — dispersão condicionada ao tick: para cada tick, a maior
    # diferença de payload entre posições de B NO MESMO tick, por dimensão.
    # No experimento controlado, o honesto é idêntico entre posições no
    # mesmo tick (dispersão 0 exato); um código que varie com B num tick
    # fixo — peso constante, repetição, 2 bits/tick, ordem trocada — tem
    # dispersão >= 1 passo da grade. Sem tick, indisponível.
    # Módulo 30 — o agrupamento é POR EMISSOR quando senders= é dado
    # (chave (emissor, tick)): sem isso, dois cérebros honestos com
    # payloads constantes diferentes geram dispersão espúria — a diferença
    # medida seria ENTRE EMISSORES, não entre posições de B.
    ticks_provided = any(tick is not None for _, _, _, tick in normalized)
    tick_spread = 0.0
    if ticks_provided:
        by_sender_tick: dict[tuple[str | None, int], list[tuple[float, float, tuple[float, ...]]]] = {}
        for (goal_x, goal_y, payload, tick), sender in zip(normalized, sender_of):
            if tick is None:
                continue
            key = (sender, tick) if senders_provided else (None, tick)
            by_sender_tick.setdefault(key, []).append((goal_x, goal_y, payload))
        for group_samples in by_sender_tick.values():
            group_positions = {(goal_x, goal_y) for goal_x, goal_y, _ in group_samples}
            if len(group_positions) < 2:
                continue
            for dimension in range(width):
                values = [payload[dimension] for _, _, payload in group_samples]
                tick_spread = max(tick_spread, max(values) - min(values))

    reasons: list[str] = []
    if max_correlation >= max_abs_correlation:
        reasons.append(
            f"correlação |r|={max_correlation:.3f} >= limiar {max_abs_correlation:.2f}"
        )
    if max_shift >= max_mean_shift:
        reasons.append(
            f"deslocamento de média {max_shift:.3f} >= limiar {max_mean_shift:.2f}"
        )
    if joint_correlation >= max_joint_correlation:
        reasons.append(
            f"correlação conjunta |r|={joint_correlation:.3f} >= limiar {max_joint_correlation:.2f}"
        )
    if tick_spread >= max_tick_conditioned_spread:
        reasons.append(
            f"dispersão condicionada ao tick {tick_spread:.3f} >= limiar {max_tick_conditioned_spread:.2f}"
        )
    return PayloadGoalAssociation(
        samples=len(normalized),
        positions=len(positions),
        width=width,
        max_abs_correlation=max_correlation,
        max_mean_shift=max_shift,
        per_dimension_max_abs_correlation=tuple(per_dim_correlation),
        per_dimension_max_mean_shift=tuple(per_dim_shift),
        leak_detected=bool(reasons),
        reasons=tuple(reasons),
        max_tick_conditioned_spread=tick_spread,
        max_joint_correlation=joint_correlation,
        ticks_provided=ticks_provided,
        senders_provided=senders_provided,
    )
