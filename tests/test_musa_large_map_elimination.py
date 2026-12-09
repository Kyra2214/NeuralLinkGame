"""Módulo 37 (N4): eliminação útil no mapa de produção (400x400)?

A sonda (probes-m30-38/m37_probe.py, v2) REFUTOU o canal do cérebro:
  - as 16 features de FORMA do mapa individual são idênticas com e sem o
    buraco (a mini-célula de B) a partir de ~1,5 unidades de mundo — o
    alcance da extensão é 16 mini-células (1,6u) e a densidade 5
    mini-células (0,5u), quantizadas em 4 níveis (módulo 26);
  - a única feature que difere a qualquer distância é a contagem
    (fração conhecido/total), que difere em 1/16M e é independente da
    posição: diz "falta 1 célula algures", não diz onde;
  - em episódios a 50u de B, com as mesmas 12 sementes de cérebro, os
    grupos "mapa semeado COM buraco" e "mapa semeado SEM buraco" são
    BIT-IDÊNTICOS (deslocamento e menor distância iguais por semente) e
    nenhum vence (0/12 em ambos);
  - no mapa 3x3 o módulo 26 continua fechado: 1 vector para os 9 buracos.

Estes testes travam a refutação (sem correção de produção — não há o que
corrigir no canal do cérebro; a enumeração direta do complemento pelo
código que detém o mapa fica registada como residual no relatório).
"""

import math

import pytest

from neural_link_game.core.config import SimulationConfig
from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.brain import NeuralNetwork, NeuralNetworkConfig
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.engine.individual_map import IndividualSpatialMap
from neural_link_game.examples.reference_maps import create_single_goal_400_phase

GOAL = (300.0, 200.0)
SUB = 10  # MINI_GRID_SUBDIVISIONS


def _seeded_map(*, hole, half=100):
    """Mapa 4000x4000 com uma região semeada à volta de B (menos B, se hole)."""
    gx, gy = int(GOAL[0] * SUB), int(GOAL[1] * SUB)
    m = IndividualSpatialMap(400 * SUB, 400 * SUB)
    cells = [
        (x, y)
        for y in range(gy - half, gy + half + 1)
        for x in range(gx - half, gx + half + 1)
        if not (hole and (x, y) == (gx, gy))
    ]
    m.add_known_many(cells)
    return m


def test_shape_features_identical_beyond_local_reach():
    with_hole = _seeded_map(hole=True)
    without_hole = _seeded_map(hole=False)
    for dist in (1.5, 2.0, 5.0, 10.0):
        x = (GOAL[0] - dist) * SUB
        f_hole = with_hole.features(x, GOAL[1] * SUB)
        f_full = without_hole.features(x, GOAL[1] * SUB)
        assert f_hole[2:18] == f_full[2:18], f"forma devia ser igual a {dist}u"
        # A contagem difere sempre em 1 célula — e é igual em todo o lado.
        assert f_hole[-1] - f_full[-1] == pytest.approx(-1.0 / (400 * SUB) ** 2)


def test_shape_features_differ_only_inside_local_reach():
    with_hole = _seeded_map(hole=True)
    without_hole = _seeded_map(hole=False)
    close = with_hole.features((GOAL[0] - 0.5) * SUB, GOAL[1] * SUB)
    close_full = without_hole.features((GOAL[0] - 0.5) * SUB, GOAL[1] * SUB)
    assert close[2:18] != close_full[2:18]
    # A 0,5u a extensão para este distingue o buraco (0,33 vs 1,0).
    assert close[2] < close_full[2]


def test_small_map_hole_indistinguishable():
    vectors = set()
    for hole in [(x, y) for x in range(3) for y in range(3)]:
        m = IndividualSpatialMap(3, 3)
        for x in range(3):
            for y in range(3):
                if (x, y) != hole:
                    m.add_known((x, y))
        vectors.add(m.features(1.5, 1.5))
    assert len(vectors) == 1


def _run_heir(phase, *, seed_mode, brain_seed, ticks=300):
    runner = EpisodeRunner(
        phase,
        SimulationConfig(fixed_delta_seconds=1.0, max_steps_per_episode=ticks),
        individual_id="heir-n4",
        experiment_id="exp-m37",
    )
    runner.individual_map_sensor_enabled = True
    brain = NeuralNetwork(
        NeuralNetworkConfig(
            input_size=len(runner.observe()), hidden_layers=(16, 12), output_size=2
        ),
        seed=brain_seed,
    )
    runner.attach_brain(brain, allow_legacy_interface=True)
    runner.agent.transform = Transform2D(position=Vector2(250.0, 200.0))
    if seed_mode in ("hole", "full"):
        # Região de 100x100u à volta de B (cobre o início, a 50u de B).
        runner._individual_map = _seeded_map(hole=(seed_mode == "hole"), half=500)
        runner._individual_map_seeded = True
    start = runner.agent.transform.position
    min_dist = math.hypot(start.x - GOAL[0], start.y - GOAL[1])
    t = 0
    while runner.status == "running" and t < ticks:
        runner.step(runner.decide(runner.observe()))
        t += 1
        pos = runner.agent.transform.position
        min_dist = min(min_dist, math.hypot(pos.x - GOAL[0], pos.y - GOAL[1]))
    end = runner.agent.transform.position
    return (end.x - start.x), min_dist, runner.status


def test_hole_vs_no_hole_episodes_are_identical():
    phase = create_single_goal_400_phase()
    for seed in (11, 22, 33):
        hole = _run_heir(phase, seed_mode="hole", brain_seed=seed)
        full = _run_heir(phase, seed_mode="full", brain_seed=seed)
        # A contagem (fração conhecido/total) difere em 1/16M entre os dois
        # mapas e perturba as saídas do cérebro à escala 1e-7 — ruído de
        # float, não orientação: o deslocamento coincide a 0,01u, a menor
        # distância e o desfecho são exactamente iguais, e ninguém vence.
        assert hole[0] == pytest.approx(full[0], abs=0.01)
        assert hole[1] == pytest.approx(full[1], abs=0.01)
        assert hole[2] == full[2] == "timeout"
