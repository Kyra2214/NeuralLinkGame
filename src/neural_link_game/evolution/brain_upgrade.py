"""Expansão compatível de cérebros: entradas novas ao final com peso zero, saídas novas sorteadas."""

from __future__ import annotations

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


def expand_brain(
    brain: NeuralNetwork, target_input_size: int, *,
    target_output_size: int | None = None, seed: int = 0,
    source_interface: dict[str, Any] | None = None,
    target_interface: dict[str, Any] | None = None,
    allow_legacy_interface: bool = False,
) -> NeuralNetwork:
    """Amplia entradas/saídas preservando todos os parâmetros existentes.

    Entradas novas entram com peso 0: a decisão do cérebro antigo fica idêntica até a
    mutação começar a usá-las. Saídas novas recebem pesos Xavier determinísticos pela seed.

    Compatibilidade semântica (módulo 07): com as duas interfaces declaradas,
    a origem precisa ser prefixo do destino — mesmos contratos de sensores na
    mesma ordem, mesmo contrato de ação (a largura pode crescer só pelas
    saídas novas), mesmos blocos extras na mesma ordem. Entradas novas só ao
    final. Sem as interfaces, a expansão é legado não identificado e exige
    ``allow_legacy_interface=True`` explícito.
    """
    output_size = target_output_size or brain.output_size
    if brain.input_size > target_input_size or brain.output_size > output_size:
        raise ValueError("Cérebro herdado possui dimensões maiores que as exigidas pelo experimento.")
    if (source_interface is None) != (target_interface is None):
        raise ValueError("Expansão com interface exige origem e destino declarados.")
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
        if len(source_extra) > len(target_extra) or source_extra != target_extra[:len(source_extra)]:
            raise ValueError(
                "Expansão recusada: os blocos extras de origem não são prefixo dos de destino."
            )
    weights = [[list(neuron) for neuron in layer] for layer in brain.weights]
    biases = [list(layer) for layer in brain.biases]
    extra_inputs = target_input_size - brain.input_size
    if extra_inputs:
        for neuron_weights in weights[0]:
            neuron_weights.extend([0.0] * extra_inputs)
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
        interface=target_interface,
    )
