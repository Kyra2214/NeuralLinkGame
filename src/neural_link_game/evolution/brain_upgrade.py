"""Expansão compatível de cérebros: entradas novas com peso zero, saídas novas sorteadas.

Entradas novas entram com peso zero onde quer que a interface de destino
as coloque (ao final ou inseridas antes de blocos antigos — ver
``expand_brain``); a decisão do cérebro antigo fica idêntica até a mutação
começar a usá-las."""

from __future__ import annotations

import json
import random
from typing import Any

from neural_link_game.domain.brain import NeuralNetwork, NeuralNetworkConfig
from neural_link_game.domain.interface_contract import InterfaceContract, interface_signature


def _contracts_prefix(
    source: list[dict[str, Any]], target: list[dict[str, Any]]
) -> bool:
    """A interface de origem é prefixo da de destino, contrato por contrato."""
    if len(source) > len(target):
        return False
    return all(
        InterfaceContract.from_dict(a).signature() == InterfaceContract.from_dict(b).signature()
        for a, b in zip(source, target)
    )


def _extra_block_layout(interface: dict[str, Any]) -> list[tuple[str, int]]:
    """[(identidade, largura)] dos blocos extras da interface, na ordem.

    Os blocos extras são dicionários simples (``{"name": ..., "width":
    ...}``), não contratos completos: a identidade é o conteúdo
    canônico do dicionário.
    """
    layout = []
    for block in interface.get("extra_inputs", []):
        identity = json.dumps(dict(block), ensure_ascii=False, sort_keys=True)
        layout.append((identity, int(block["width"])))
    return layout


def _extra_subsequence_mapping(
    source_extra: list[dict[str, Any]], target_extra: list[dict[str, Any]]
) -> list[int] | None:
    """Mapeia cada posição de entrada extra de origem para a de destino.

    Os blocos extras de origem precisam aparecer nos de destino, na
    mesma ordem e com o mesmo contrato (nome, largura, semântica) —
    SUBSEQUÊNCIA, não prefixo: um bloco novo pode ser inserido ANTES de
    um bloco antigo (o caso do ``route_planning`` sempre ligado, que é
    o ÚLTIMO bloco: ligar o chat depois dele insere o bloco de chat
    antes da rota). Devolve a lista ``nova_posição`` por posição de
    origem, ou ``None`` se a origem não é subsequência do destino.

    A garantia do módulo 07 é preservada: cada entrada antiga mantém
    exatamente os seus pesos e o seu significado relativo às demais
    entradas antigas; as entradas novas recebem peso zero.
    """
    source_layout = _extra_block_layout({"extra_inputs": source_extra})
    target_layout = _extra_block_layout({"extra_inputs": target_extra})
    mapping: list[int] = []
    target_index = 0
    target_offset = 0
    for source_signature, source_width in source_layout:
        while target_index < len(target_layout):
            target_signature, target_width = target_layout[target_index]
            if (target_signature, target_width) == (source_signature, source_width):
                mapping.extend(target_offset + i for i in range(source_width))
                target_offset += target_width
                target_index += 1
                break
            target_offset += target_width
            target_index += 1
        else:
            return None
    return mapping


def expand_brain(
    brain: NeuralNetwork, target_input_size: int, *,
    target_output_size: int | None = None, seed: int = 0,
    source_interface: dict[str, Any] | None = None,
    target_interface: dict[str, Any] | None = None,
    allow_legacy_interface: bool = False,
    stamp_interface: dict[str, Any] | None = None,
) -> NeuralNetwork:
    """Amplia entradas/saídas preservando todos os parâmetros existentes.

    Entradas novas entram com peso 0: a decisão do cérebro antigo fica idêntica até a
    mutação começar a usá-las. Saídas novas recebem pesos Xavier determinísticos pela seed.

    Compatibilidade semântica (módulo 07): com as duas interfaces declaradas,
    os contratos de sensores de origem precisam ser prefixo dos de destino —
    mesmos contratos na mesma ordem —, o contrato de ação não pode mudar de
    significado nem encolher, e os blocos extras de origem precisam aparecer
    nos de destino, na mesma ordem e com o mesmo conteúdo (SUBSEQUÊNCIA,
    não prefixo: um bloco novo pode ser inserido ANTES de um bloco antigo —
    o caso do ``route_planning`` sempre ligado, que é o ÚLTIMO bloco).
    Quando a expansão insere um bloco no meio, os pesos da primeira camada
    são REMAPEADOS: cada entrada antiga cai na sua nova posição, com os
    mesmos pesos; só as entradas novas recebem peso zero. Sem as interfaces,
    a expansão é legado não identificado e exige ``allow_legacy_interface=True``
    explícito.

    Caminho legado com carimbo (Grupo C, Opção A1, REGRAS §10.1): quando o
    cérebro não tem interface identificada, a expansão legada preserva a
    FORMA, não o significado — os pesos antigos ficam nas primeiras
    entradas, as novas entram com peso zero. A semântica é declarada como
    arbitrária: nada garante que os pesos antigos pesassem as entradas que
    agora ocupam. ``stamp_interface`` carimba a interface de destino no
    cérebro expandido (validada pelo construtor, nunca por atribuição
    direta), para o recém-nascido ficar identificado e o anexo o aceitar;
    a proveniência legada regista-se nos metadados do nascimento
    (``legacy_expansion``), não no carimbo.
    """
    output_size = target_output_size or brain.output_size
    if brain.input_size > target_input_size or brain.output_size > output_size:
        raise ValueError("Cérebro herdado possui dimensões maiores que as exigidas pelo experimento.")
    if (source_interface is None) != (target_interface is None):
        raise ValueError("Expansão com interface exige origem e destino declarados.")
    if stamp_interface is not None and (
        source_interface is not None or target_interface is not None
    ):
        raise ValueError(
            "Carimbo de interface só se aplica ao caminho legado "
            "(sem source_interface/target_interface)."
        )
    if stamp_interface is not None and not allow_legacy_interface:
        raise ValueError(
            "Carimbo de interface exige allow_legacy_interface=True explícito."
        )
    extra_mapping: list[int] | None = None
    sensor_width = 0
    target_sensor_width = 0
    if source_interface is None and target_interface is None:
        if not allow_legacy_interface:
            raise ValueError(
                "Expansão sem interfaces identificadas não é permitida; declare "
                "source_interface/target_interface ou passe allow_legacy_interface=True."
            )
    else:
        assert source_interface is not None and target_interface is not None
        if not _contracts_prefix(
            source_interface.get("sensor_contracts", []),
            target_interface.get("sensor_contracts", []),
        ):
            raise ValueError(
                "Expansão recusada: os contratos de sensores de origem não são "
                "prefixo dos contratos de destino."
            )
        source_action = InterfaceContract.from_dict(source_interface["action_contract"])
        target_action = InterfaceContract.from_dict(target_interface["action_contract"])
        if (
            source_action.kind, source_action.contract_id, source_action.version,
            source_action.semantics,
        ) != (
            target_action.kind, target_action.contract_id, target_action.version,
            target_action.semantics,
        ):
            raise ValueError("Expansão recusada: o contrato de ação mudou de significado.")
        if target_action.width < source_action.width:
            raise ValueError("Expansão recusada: o contrato de ação encolheu.")
        source_extra = source_interface.get("extra_inputs", [])
        target_extra = target_interface.get("extra_inputs", [])
        extra_mapping = _extra_subsequence_mapping(source_extra, target_extra)
        if extra_mapping is None:
            raise ValueError(
                "Expansão recusada: os blocos extras de origem não aparecem "
                "nos de destino, na mesma ordem."
            )
        sensor_width = sum(
            int(InterfaceContract.from_dict(c).width)
            for c in source_interface.get("sensor_contracts", [])
        )
        target_sensor_width = sum(
            int(InterfaceContract.from_dict(c).width)
            for c in target_interface.get("sensor_contracts", [])
        )
        target_width = (
            target_sensor_width
            + sum(int(block["width"]) for block in target_extra)
        )
        if target_input_size != target_width:
            raise ValueError(
                "Expansão recusada: target_input_size não corresponde à "
                "largura da interface de destino."
            )
        # Pré-condição do remapeamento (Grupo C, Opção B): brain.input_size
        # tem de ser exatamente a largura da interface de origem — validada
        # ANTES de qualquer cópia/mutação de pesos, com os valores no erro
        # (nunca um assert nu, que desaparece sob `python -O`).
        source_width = sensor_width + len(extra_mapping)
        if source_width != brain.input_size:
            raise ValueError(
                "Expansão recusada: brain.input_size "
                f"({brain.input_size}) não corresponde à largura da "
                f"interface de origem (sensores {sensor_width} + extras "
                f"{len(extra_mapping)} = {source_width}); interface de "
                f"destino: {target_width} entradas."
            )
    weights = [[list(neuron) for neuron in layer] for layer in brain.weights]
    biases = [list(layer) for layer in brain.biases]
    extra_inputs = target_input_size - brain.input_size
    if extra_inputs:
        if extra_mapping is None:
            # Legado sem interfaces: entradas novas só ao final.
            for neuron_weights in weights[0]:
                neuron_weights.extend([0.0] * extra_inputs)
        else:
            # Remapeamento: cada entrada antiga cai na sua nova posição;
            # as novas recebem peso zero onde quer que estejam. Os sensores
            # de origem são prefixo dos de destino, por isso as entradas
            # de sensor mantêm a posição; os extras são deslocados pelo
            # total de sensores de destino.
            for neuron_weights in weights[0]:
                old_row = list(neuron_weights)
                new_row = [0.0] * target_input_size
                new_row[:sensor_width] = old_row[:sensor_width]
                for old_pos, new_pos in enumerate(extra_mapping):
                    new_row[target_sensor_width + new_pos] = old_row[sensor_width + old_pos]
                neuron_weights[:] = new_row
    extra_outputs = output_size - brain.output_size
    if extra_outputs:
        rng = random.Random(seed)
        fan_in = len(weights[-1][0])
        limit = (6.0 / (fan_in + output_size)) ** 0.5
        for _ in range(extra_outputs):
            weights[-1].append([rng.uniform(-limit, limit) for _ in range(fan_in)])
            biases[-1].append(0.0)
    config = NeuralNetworkConfig(
        input_size=target_input_size, hidden_layers=brain.config.hidden_layers,
        output_size=output_size, hidden_activation=brain.config.hidden_activation,
        output_activation=brain.config.output_activation,
    )
    return NeuralNetwork(
        config, seed=seed or brain.seed, weights=weights, biases=biases,
        # Caminho com interfaces: a interface de destino. Caminho legado:
        # None sem carimbo (o cérebro continua não identificado) ou a
        # interface carimbada via `stamp_interface` (Grupo C, Opção A1).
        interface=target_interface if target_interface is not None else stamp_interface,
    )
