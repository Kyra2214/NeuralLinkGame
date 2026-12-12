"""Executa o experimento controlado de um indivíduo entre A e B.

Exemplo:
python -m neural_link_game.examples.run_single_goal --seed 7 --max-steps 10000
"""

import argparse
from math import hypot
from pathlib import Path

from neural_link_game.core.config import SimulationConfig
from neural_link_game.domain.brain import NeuralNetwork, NeuralNetworkConfig
from neural_link_game.domain.movement import DirectionalMovement
from neural_link_game.domain.sensors import SensorSuite
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.examples.reference_maps import create_single_goal_400_phase


def _positive_max_steps(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            "--max-steps deve ser um inteiro positivo."
        ) from exc
    if parsed < 1:
        raise argparse.ArgumentTypeError("--max-steps deve ser um inteiro positivo.")
    return parsed


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Experimento de um indivíduo: sair de A e alcançar B."
    )
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--max-steps", type=_positive_max_steps, default=10_000)
    parser.add_argument("--output", type=Path, default=Path("artifacts/single-goal-a-to-b.json"))
    args = parser.parse_args()

    phase = create_single_goal_400_phase()
    config = SimulationConfig(
        seed=args.seed,
        fixed_delta_seconds=1.0 / 60.0,
        max_steps_per_episode=args.max_steps,
    )
    runner = EpisodeRunner(
        phase,
        config,
        individual_id="single-agent-a-to-b",
    )
    # Contrato de entradas do episódio (o mesmo que EpisodeRunner.attach_brain
    # verifica): sensores + blocos extras — o bloco de rota (12) é sempre
    # ligado — + entradas cooperativas. Dimensionar só pelos sensores (32)
    # subdimensiona o cérebro (44) e o attach recusa.
    network = NeuralNetwork(
        NeuralNetworkConfig(
            input_size=(
                runner.agent.get_component(SensorSuite).input_size
                + runner.extra_input_size
                + runner.cooperative_input_size
            ),
            hidden_layers=(16, 12),
            output_size=(
                runner.agent.action_size
                + runner.extra_output_size
                + runner.cooperative_output_size
            ),
        ),
        seed=args.seed,
        interface=runner.observation_interface(),
    )
    runner.attach_brain(network, brain_id=f"single-agent-brain-seed-{args.seed}")
    result = runner.run_brain()

    start = result.trajectory[0]
    final = result.trajectory[-1]
    remaining = hypot(300.0 - final.x, 200.0 - final.y)
    movement = runner.agent.get_component(DirectionalMovement)

    print("EXPERIMENTO: UM INDIVÍDUO, UMA REGRA")
    print("Regra: Saia do ponto A e chegue ao ponto B.")
    print("Mundo: 400 x 400 | A: (0, 200) | B: (300, 200)")
    print(f"Velocidade máxima: {movement.max_speed:g} unidades/s (1 unidade/tick em ação máxima)")
    print(f"Seed: {args.seed} | Limite: {args.max_steps} passos")
    print(f"Resultado: {result.status} | Motivo: {result.reason}")
    print(f"Passos executados: {result.final_tick}")
    print(f"Posição inicial: ({start.x:.3f}, {start.y:.3f})")
    print(f"Posição final: ({final.x:.3f}, {final.y:.3f})")
    print(f"Distância restante até B: {remaining:.3f}")
    print(f"Pontuação final: {result.score}")
    print("Nota: rede neural inicializada com pesos aleatórios; este ensaio mede comportamento, não aprendizado evolutivo.")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(result.record_json, encoding="utf-8")
    print(f"Registro salvo em: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
