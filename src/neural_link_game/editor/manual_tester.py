"""Teste manual de fase com agente controlado por teclado, sem população neural."""

import argparse
from pathlib import Path

from neural_link_game.core.coordinates import Vector2
from neural_link_game.domain.individual import ModularIndividual
from neural_link_game.domain.objectives import ObjectiveSystem as _UnusedObjectiveSystem
from neural_link_game.engine.objectives import ObjectiveSystem
from neural_link_game.engine.phase_loader import PhaseLoader
from neural_link_game.engine.application import WorldApplication
from neural_link_game.engine.physics import PhysicsSystem, WorldBounds
from neural_link_game.engine.scenario import ScenarioSystem
from neural_link_game.persistence.phase_repository import FilePhaseRepository


class KeyboardController:
    def __init__(self, individual: ModularIndividual) -> None:
        self.individual = individual
        self.pressed: set[str] = set()

    def key_down(self, event) -> None:
        if event.keysym in {"Left", "Right", "Up", "Down"}:
            self.pressed.add(event.keysym)

    def key_up(self, event) -> None:
        self.pressed.discard(event.keysym)

    def update(self, _world, _delta_seconds: float) -> None:
        x = float("Right" in self.pressed) - float("Left" in self.pressed)
        y = float("Down" in self.pressed) - float("Up" in self.pressed)
        self.individual.act((x, y), _delta_seconds)


class ManualPhaseTester:
    def __init__(self, repository: FilePhaseRepository, phase_id: str) -> None:
        phase = repository.load(phase_id)
        loaded = PhaseLoader().load(phase, spawn_individual=True)
        if loaded.agent_entity_id is None:
            raise ValueError("A fase precisa de um ponto inicial para o teste manual.")

        agent = loaded.world.get_entity(loaded.agent_entity_id)
        if not isinstance(agent, ModularIndividual):
            raise TypeError("O agente manual não foi criado corretamente.")

        self.objectives = ObjectiveSystem(loaded.objective_graph, loaded.agent_entity_id)
        self.controller = KeyboardController(agent)
        self.application = WorldApplication(
            loaded.world,
            title=f"Teste manual | {phase.name}",
            camera_position=Vector2(phase.world_width / 2, phase.world_height / 2),
            update=self.controller.update,
            physics=PhysicsSystem(WorldBounds(0, 0, phase.world_width, phase.world_height)),
            scenario_system=ScenarioSystem(),
            objective_system=self.objectives,
            overlay=self._draw_status,
        )
        self.application.bind_key("<KeyPress>", self.controller.key_down)
        self.application.bind_key("<KeyRelease>", self.controller.key_up)

    def _draw_status(self, canvas) -> None:
        data = self.objectives.inspect()
        lines = [f"Fase: {data['phase_state']} | Tempo: {data['elapsed_seconds']:.1f}s"]
        for objective_id, state in data["objectives"].items():
            lines.append(f"{objective_id}: {state['status']}")
        canvas.create_text(10, 10, anchor="nw", text="\n".join(lines), fill="#f2f2f2")

    def run(self) -> None:
        self.application.run()


def main() -> int:
    parser = argparse.ArgumentParser(description="Teste manual de lógica sem população neural.")
    parser.add_argument("--project-dir", type=Path, default=Path.cwd())
    parser.add_argument("--phase-id", required=True)
    args = parser.parse_args()
    ManualPhaseTester(FilePhaseRepository(args.project_dir), args.phase_id).run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
