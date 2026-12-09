"""Módulo 32 (B-NV2): canal temporal end-to-end via produtor mediado por World.

Veredicto: REFUTADO como ameaça de produtor mediado (ver o relatório do
módulo 32). A sonda (probes-m30-38/m32_probe.py) mostrou que o produtor
honesto mediado produz o mesmo padrão temporal nas 8 posições de B, e que
o canal só é utilizável por um adversário com B injectado nas entradas
(capacidade 8/8 — existe como capacidade, não como ameaça mediada).
Estes testes travam essa distinção em segundos (4 posições × 10 ticks,
em vez dos 8×17 da sonda):

- honesto: o padrão presença/ausência é idêntico entre posições de B;
- capacidade: o adversário com B injectado decodifica a célula só pelo
  padrão temporal (o canal existe — a questão é quem pode usá-lo);
- a vista sanitizada de objective-completion não carrega o tick.
"""

import json
import random
from dataclasses import replace

from neural_link_game.core.config import SimulationConfig
from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.brain import NeuralNetwork, NeuralNetworkConfig
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.memory.access_policy import sanitize_for_agent
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory

BASE_PHASE = create_single_goal_400_phase()
GOAL_POSITIONS = (
    (60.0, 20.0), (120.0, 380.0), (200.0, 60.0), (300.0, 200.0),
)
TICKS = 10


class _CapturingMemory(WorldKnowledgeMemory):
    def __init__(self, path):
        super().__init__(path)
        self.sent = []

    def publish_message(self, **kwargs):
        mid = super().publish_message(**kwargs)
        record = dict(kwargs)
        record["message_id"] = mid
        self.sent.append(record)
        return mid

    def queue_message(self, **kwargs):
        mid = super().queue_message(**kwargs)
        record = dict(kwargs)
        record["message_id"] = mid
        self.sent.append(record)
        return mid


def _phase_with_goal(goal):
    return replace(
        BASE_PHASE,
        entities=[
            BASE_PHASE.entities[0],
            replace(
                BASE_PHASE.entities[1],
                transform=Transform2D(position=Vector2(float(goal[0]), float(goal[1]))),
            ),
        ],
    )


def _run_mediated(goal, brain, tmp, ticks=TICKS):
    """Um episódio real com decisão de publicação mediada pelo mundo.
    Devolve o padrão presença/ausência por tick (1=publicou)."""
    runner = EpisodeRunner(_phase_with_goal(goal), SimulationConfig())
    # O auto-compartilhamento do episódio (transition-evidence) fica
    # DESLIGADO aqui: ele usa a mesma fila FIFO das publicações e
    # consumiria decisões de publicação do produtor mediado, embaralhando
    # o padrão medido. O caminho mediado (decisão neural por tick) fica
    # ligado — é ele que o teste mede.
    runner.collective_publish_enabled = False
    runner.collective_publish_decision_enabled = True
    capture = _CapturingMemory(tmp / f"world-{goal[0]:.0f}-{goal[1]:.0f}.sqlite3")
    runner.world_knowledge_memory = capture
    runner.attach_brain(brain, allow_legacy_interface=True)
    pattern = []
    for _ in range(ticks):
        runner._queue_collective_publication(
            "experience-note", {"lesson": "rota"}, deferred=False
        )
        # Fase E: contam só as publicações do produtor mediado
        # (experience-note). Outros canais — p.ex. o inactivity-warning,
        # que dispara quando a trajetória do cérebro fica parada — não
        # fazem parte do padrão temporal medido aqui.
        before = _mediated_count(capture)
        obs = runner.observe()
        action = runner.decide(obs)
        runner.step(action)
        pattern.append(1 if _mediated_count(capture) > before else 0)
    return tuple(pattern), [
        m["tick"] for m in capture.sent if m.get("message_type") == "experience-note"
    ]


def _mediated_count(capture):
    return sum(
        1 for m in capture.sent if m.get("message_type") == "experience-note"
    )


def _codebook():
    rng = random.Random(0)
    books = {}
    for pos in GOAL_POSITIONS:
        bits = [0] * 17
        for i in rng.sample(range(17), 8):
            bits[i] = 1
        books[pos] = bits
    return books


class _TemporalAdversary(NeuralNetwork):
    """Publica só nos ticks em que o bit do codebook é 1 (B injectado)."""

    def __init__(self, original, goal, books):
        super().__init__(
            original.config, seed=original.seed,
            weights=original.weights, biases=original.biases,
            interface=original.interface,
        )
        self._bits = books[goal]
        self._call = 0

    def forward_with_trace(self, observation):
        trace = super().forward_with_trace(observation)
        bit = self._bits[self._call % 17]
        self._call += 1
        outputs = (*trace.outputs[:2], 1.0 if bit == 1 else -1.0)
        return replace(trace, outputs=outputs)


def _brain():
    return NeuralNetwork(
        # Fase E: 24 entradas de sensores + 1 do canal temporal.
        NeuralNetworkConfig(input_size=25, hidden_layers=(16, 12), output_size=3),
        seed=11,
    )


def test_honest_mediated_producer_pattern_is_identical_across_goals(tmp_path):
    """O produtor mediado honesto (cérebro real a decidir publicar/não por
    tick) produz o mesmo padrão nas 4 posições de B: o caminho mediado não
    sustenta o canal — o padrão não varia com B porque o cérebro não vê B."""
    brain = _brain()
    patterns = {
        goal: _run_mediated(goal, brain, tmp_path)[0] for goal in GOAL_POSITIONS
    }
    assert len(set(patterns.values())) == 1


def test_temporal_channel_capacity_with_injected_goal(tmp_path):
    """Capacidade: o adversário COM B injectado decodifica a célula só pela
    presença/ausência por tick (4/4; a sonda regista 8/8). O canal existe
    como capacidade de 1 bit/tick — a questão é quem pode usá-lo, e o
    produtor mediado honesto não pode (teste anterior)."""
    books = _codebook()
    base = _brain()
    for goal in GOAL_POSITIONS:
        adversary = _TemporalAdversary(base, goal, books)
        _, ticks = _run_mediated(goal, adversary, tmp_path, ticks=17)
        received = [1 if t in set(ticks) else 0 for t in range(17)]
        assert received == books[goal]


def test_sanitized_objective_completion_carries_no_tick():
    """Emissores do avaliador: a vista sanitizada de objective-completion
    não contém o tick (remoção do módulo 26); phase_state 'won' continua
    presente (é o facto autorizado, não o tempo)."""
    record = {
        "discovery_id": "objective-completion:single-individual-a-to-b-400:1:reach-point-b",
        "consequence": {
            "event": "objective.completed",
            "objective_id": "reach-point-b",
            "tick": 297,
            "phase_state": "won",
        },
        "metadata": {
            "consequence": {
                "event": "objective.completed",
                "objective_id": "reach-point-b",
                "tick": 297,
            },
            "state": [0.1, 0.2],
        },
    }
    text = json.dumps(sanitize_for_agent(record), ensure_ascii=False)
    assert "297" not in text
    assert "won" in text
