"""Modelos e fábrica da população inicial de indivíduos neurais."""

from dataclasses import dataclass, field
import re
from typing import Any

from neural_link_game.core.config import SimulationConfig
from neural_link_game.domain.brain import NeuralNetwork, NeuralNetworkConfig
from neural_link_game.domain.phase import PhaseDocument
from neural_link_game.domain.sensors import SensorSuite
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.cooperation.team import SharedObjectiveBoard


@dataclass(slots=True)
class PopulationMember:
    member_id: str
    brain_id: str
    episode: EpisodeRunner
    generation: int = 0
    parent_ids: tuple[str, ...] = ()
    history: list[dict[str, Any]] = field(default_factory=list)
    episode_recorded: bool = False
    eliminated: bool = False
    role_id: str | None = None

    @property
    def brain(self) -> NeuralNetwork:
        brain = self.episode.agent.brain
        if not isinstance(brain, NeuralNetwork):
            raise TypeError("Membro da população sem NeuralNetwork conectada.")
        return brain

    @property
    def status(self) -> str:
        if self.eliminated:
            return "eliminated"
        if self.episode.score_tracker.metrics.deaths > 0:
            return "dead"
        return self.episode.status


@dataclass(slots=True)
class Population:
    population_id: str
    members: list[PopulationMember]
    generation: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.population_id.strip():
            raise ValueError("population_id não pode ser vazio.")
        if self.generation < 0:
            raise ValueError("generation não pode ser negativa.")
        if not self.members:
            raise ValueError("A população precisa conter ao menos um indivíduo.")
        member_ids = [member.member_id for member in self.members]
        brain_ids = [member.brain_id for member in self.members]
        if len(member_ids) != len(set(member_ids)):
            raise ValueError("A população contém member_id duplicado.")
        if len(brain_ids) != len(set(brain_ids)):
            raise ValueError("A população contém brain_id duplicado.")

    @property
    def size(self) -> int:
        return len(self.members)

    @property
    def active_members(self) -> tuple[PopulationMember, ...]:
        return tuple(member for member in self.members if member.status == "running")

    @property
    def completed_members(self) -> tuple[PopulationMember, ...]:
        return tuple(member for member in self.members if member.status == "success")

    @property
    def failed_members(self) -> tuple[PopulationMember, ...]:
        return tuple(member for member in self.members if member.status == "failure")

    @property
    def dead_members(self) -> tuple[PopulationMember, ...]:
        return tuple(member for member in self.members if member.status == "dead")

    def summary(self) -> dict[str, Any]:
        return {
            "population_id": self.population_id,
            "generation": self.generation,
            "size": self.size,
            "active": len(self.active_members),
            "completed": len(self.completed_members),
            "failed": len(self.failed_members),
            "eliminated": sum(member.eliminated for member in self.members),
            "timeout": sum(member.status == "timeout" for member in self.members),
            "dead": sum(member.episode.score_tracker.metrics.deaths > 0 for member in self.members),
            "members": [
                {
                    "member_id": member.member_id,
                    "brain_id": member.brain_id,
                    "generation": member.generation,
                    "parent_ids": list(member.parent_ids),
                    "history_count": len(member.history),
                    "status": member.status,
                    "score": member.episode.score_tracker.score,
                    "metrics": member.episode.score_tracker.metrics.to_dict(),
                }
                for member in self.members
            ],
        }


def enable_spatial_chat_decision(population: Population, *, seed: int = 0) -> bool:
    """Liga a decisão por chat numa população existente (ex.: retomada de checkpoint antigo).

    Cada cérebro ganha 3 entradas com peso zero e 1 saída nova ao final; as decisões
    de movimento permanecem idênticas. Idempotente: devolve ``False`` se já estava ligada.
    """
    from neural_link_game.evolution.brain_upgrade import expand_brain

    if any(member.episode.spatial_chat_decision_enabled for member in population.members):
        if not all(member.episode.spatial_chat_decision_enabled for member in population.members):
            raise ValueError("População com decisão por chat parcialmente ligada.")
        population.metadata.setdefault("neural_interface", {})["chat_decision"] = True
        return False
    if population.metadata.get("cooperative_interface"):
        raise ValueError("Decisão por chat espacial não é compatível com a interface cooperativa.")
    for index, member in enumerate(population.members):
        episode = member.episode
        old_brain = member.brain
        # A interface de origem é a atual (sem a decisão de chat); a de
        # destino é a mesma mais o bloco de 3 entradas ao final. A origem é
        # identificada pelo episódio — não pelo cérebro, que pode ser legado.
        source_interface = episode.observation_interface()
        episode.spatial_chat_decision_enabled = True
        target_interface = episode.observation_interface()
        sensors = episode.agent.get_component(SensorSuite)
        upgraded = expand_brain(
            old_brain,
            sensors.input_size + episode.extra_input_size,
            target_output_size=episode.agent.action_size + episode.extra_output_size,
            seed=seed + index + 1,
            source_interface=source_interface,
            target_interface=target_interface,
        )
        episode.attach_brain(upgraded, brain_id=member.brain_id, generation=member.generation)
    interface = dict(population.metadata.get("neural_interface") or {})
    interface["chat_decision"] = True
    population.metadata["neural_interface"] = interface
    return True


class PopulationFactory:
    REFERENCE_SIZE = 10

    def create(
        self,
        phase: PhaseDocument,
        *,
        population_size: int = REFERENCE_SIZE,
        seed: int = 0,
        population_id: str | None = None,
        experiment_id: str | None = None,
        simulation_config: SimulationConfig | None = None,
        brain_config: NeuralNetworkConfig | None = None,
        generation: int = 0,
        cooperative_message_payload_size: int = 0,
        cooperative_max_messages: int = 4,
        shared_objective_board: SharedObjectiveBoard | None = None,
        cooperative_role_vocabulary: tuple[str, ...] = (),
        cooperative_role_ids: tuple[str, ...] = (),
        spatial_chat_decision: bool = False,
    ) -> Population:
        if not isinstance(spatial_chat_decision, bool):
            raise ValueError("spatial_chat_decision deve ser booleano.")
        if experiment_id is not None and (not isinstance(experiment_id, str) or not experiment_id.strip()):
            raise ValueError("experiment_id deve ser texto não vazio ou None.")
        if spatial_chat_decision and (cooperative_message_payload_size or cooperative_role_vocabulary):
            raise ValueError(
                "A decisão por chat espacial ainda não é compatível com a interface cooperativa."
            )
        if (
            isinstance(population_size, bool)
            or not isinstance(population_size, int)
            or population_size < 1
        ):
            raise ValueError("population_size deve ser um inteiro positivo.")
        if isinstance(generation, bool) or not isinstance(generation, int) or generation < 0:
            raise ValueError("generation deve ser um inteiro não negativo.")
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise ValueError("seed deve ser inteiro.")
        identifier = population_id or f"population-{seed}"
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", identifier):
            raise ValueError("population_id deve conter 1 a 40 caracteres alfanuméricos, '_' ou '-'.")
        if (
            isinstance(cooperative_message_payload_size, bool)
            or not isinstance(cooperative_message_payload_size, int)
            or cooperative_message_payload_size < 0
        ):
            raise ValueError("cooperative_message_payload_size deve ser inteiro não negativo.")
        if (
            isinstance(cooperative_max_messages, bool)
            or not isinstance(cooperative_max_messages, int)
            or cooperative_max_messages < 1
        ):
            raise ValueError("cooperative_max_messages deve ser inteiro positivo.")
        if len(cooperative_role_vocabulary) != len(set(cooperative_role_vocabulary)):
            raise ValueError("cooperative_role_vocabulary contém duplicatas.")
        if any(not role.strip() for role in cooperative_role_vocabulary):
            raise ValueError("cooperative_role_vocabulary contém papel vazio.")
        if cooperative_role_vocabulary:
            if len(cooperative_role_ids) != population_size:
                raise ValueError("É necessário atribuir um papel a cada membro.")
            if any(role not in cooperative_role_vocabulary for role in cooperative_role_ids):
                raise ValueError("cooperative_role_ids contém papel fora do vocabulário.")
        elif cooperative_role_ids:
            raise ValueError("cooperative_role_ids exige cooperative_role_vocabulary.")
        config = simulation_config or SimulationConfig(seed=seed)
        members: list[PopulationMember] = []
        resolved_brain_config = brain_config

        for index in range(population_size):
            member_id = f"{identifier}-individual-{index:03d}"
            brain_id = f"{identifier}-brain-{index:03d}"
            episode = EpisodeRunner(
                phase,
                config,
                individual_id=member_id,
                experiment_id=experiment_id,
                shared_objective_board=shared_objective_board,
            )
            if episode.agent_id != member_id:
                raise ValueError(
                    f"Não foi possível reservar a identidade {member_id!r} para o indivíduo."
                )
            # Decisão do chat: +3 entradas e +1 saída, sempre ao final (ver EpisodeRunner.extra_*).
            episode.spatial_chat_decision_enabled = spatial_chat_decision
            sensor_suite = episode.agent.get_component(SensorSuite)
            if resolved_brain_config is None:
                resolved_brain_config = NeuralNetworkConfig(
                    input_size=sensor_suite.input_size + (
                        cooperative_max_messages * (1 + cooperative_message_payload_size)
                        if cooperative_message_payload_size else 0
                    ) + len(cooperative_role_vocabulary) + episode.extra_input_size,
                    hidden_layers=(16, 12),
                    output_size=(
                        episode.agent.action_size + cooperative_message_payload_size
                        + episode.extra_output_size
                    ),
                )
            expected_input_size = sensor_suite.input_size + (
                cooperative_max_messages * (1 + cooperative_message_payload_size)
                if cooperative_message_payload_size else 0
            ) + len(cooperative_role_vocabulary) + episode.extra_input_size
            expected_output_size = (
                episode.agent.action_size + cooperative_message_payload_size
                + episode.extra_output_size
            )
            episode.cooperative_input_size = expected_input_size - (
                sensor_suite.input_size + episode.extra_input_size
            )
            episode.cooperative_output_size = (
                expected_output_size - (episode.agent.action_size + episode.extra_output_size)
            )
            if resolved_brain_config.input_size != expected_input_size:
                raise ValueError(
                    f"Configuração neural espera {resolved_brain_config.input_size} entradas, "
                    f"mas a interface cooperativa exige {expected_input_size}."
                )
            if resolved_brain_config.output_size != expected_output_size:
                raise ValueError(
                    f"A interface {episode.agent.action_schema} exige "
                    f"{expected_output_size} saídas (ação + comunicação)."
                )
            brain = NeuralNetwork(
                resolved_brain_config, seed=seed + index,
                interface=episode.observation_interface(),
            )
            episode.attach_brain(
                brain,
                brain_id=brain_id,
                generation=generation,
            )
            members.append(
                PopulationMember(
                    member_id=member_id,
                    brain_id=brain_id,
                    episode=episode,
                    generation=generation,
                    role_id=(
                        cooperative_role_ids[index]
                        if cooperative_role_vocabulary else None
                    ),
                )
            )

        return Population(
            population_id=identifier,
            members=members,
            generation=generation,
            metadata={
                "seed": seed,
                "experiment_id": experiment_id,
                "phase_id": phase.phase_id,
                "phase_revision": phase.revision,
                "simulation_seed": config.seed,
                "brain_seeds": [seed + index for index in range(population_size)],
                "reference_size": self.REFERENCE_SIZE,
                "body_profile": episode.agent.body_profile.to_dict(),
                "neural_interface": {
                    "input_size": sensor_suite.input_size,
                    "output_size": episode.agent.action_size,
                    "action_schema": episode.agent.action_schema,
                    "chat_decision": spatial_chat_decision,
                },
                "shared_objectives": (
                    list(shared_objective_board.objectives)
                    if shared_objective_board is not None else None
                ),
                "cooperative_interface": (
                    {
                        "message_payload_size": cooperative_message_payload_size,
                        "max_messages": (
                            cooperative_max_messages if cooperative_message_payload_size else 0
                        ),
                        "role_vocabulary": list(cooperative_role_vocabulary),
                        "input_size": resolved_brain_config.input_size,
                        "output_size": resolved_brain_config.output_size,
                    }
                    if cooperative_message_payload_size or cooperative_role_vocabulary else None
                ),
                "role_assignments": (
                    {
                        member.member_id: member.role_id
                        for member in members
                        if member.role_id is not None
                    }
                    if cooperative_role_vocabulary else {}
                ),
            },
        )
