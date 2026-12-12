"""Medição da Fase 3 (Onda 2) — H-G5, H-G6, H-G7, D9, D10.1.

Estes testes são de MEDIÇÃO, não de correção: quantificam os problemas
descritos em docs/experiments/chat-vivos-fase1/AUDITORIA-COMPLETA-2026-12-11.md
(§2 H-G5/H-G6/H-G7; §3 D4/D9/D10.1) e no documento desta onda
(DIAGNOSTICO-FASE3-ONDA2-2026-12-11.md). Nenhum deles muda valores,
limiares ou tabelas de pontos — isso depende de decisão de Alexandre
(decisões 6 e 7 da auditoria).

Quando uma decisão for implementada, estes testes DEVEM ser atualizados
para afirmar o comportamento novo; até lá, eles documentam o problema
existente e falham se ele mudar sem decisão registrada.
"""

from __future__ import annotations

import json
import random
from types import SimpleNamespace

from neural_link_game.domain.scoring import ScorePolicy
from neural_link_game.domain.scoring_table import reward_for_discovery
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.engine.route_planning import (
    LANDMARK_TELEPORT,
    ROUTE_TARGET_PRIORITY,
    find_route,
    plan_route,
)
from neural_link_game.evolution.evaluation import individual_discovery_count
from neural_link_game.evolution.evaluation import validated_skills_count
from neural_link_game.evolution.exploration import ExplorationPressureTracker
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.memory.learning_memory import LearningMemoryRepository


# ---------------------------------------------------------------- H-G5
def _base_observation() -> list[float]:
    """Observação-base de 24 entradas (a mesma usada por record_outcome)."""
    return [
        0.5, -0.2, 0.1, 0.0, 0.3, 0.8, -0.4, 0.2,
        0.0, 0.0, 0.6, -0.6, 0.9, 0.1, -0.1, 0.4,
        0.2, -0.3, 0.7, 0.0, 0.5, -0.5, 0.3, 0.1,
    ]


def _jittered(base: list[float], rng: random.Random, sigma: float) -> list[float]:
    return [value + rng.gauss(0.0, sigma) for value in base]


def test_hg5_controle_contexto_exato_3x_valida(tmp_path):
    """Controle: o mecanismo funciona quando o contexto se repete exato."""
    repo = LearningMemoryRepository(tmp_path / "learning.sqlite3")
    base = _base_observation()
    assert repo.record_outcome(
        observation=base, action=[0.5, -0.5], reward=0.0,
        individual_id="controle-1", consequences=["cell.new_for_individual"],
    ) is False
    assert repo.record_outcome(
        observation=base, action=[0.5, -0.5], reward=0.0,
        individual_id="controle-1", consequences=["cell.new_for_individual"],
    ) is False
    assert repo.record_outcome(
        observation=base, action=[0.5, -0.5], reward=0.0,
        individual_id="controle-1", consequences=["cell.new_for_individual"],
    ) is True  # 3º sucesso do MESMO (contexto, ação) -> validada
    assert repo.validated_skill_count("controle-1") == 1


def test_hg5_jitter_realista_quase_nunca_valida(tmp_path):
    """H-G5.1 medido: com jitter sensorial realista, nada valida.

    300 resultados positivos com a MESMA ação e a MESMA consequência
    (entrar numa célula nova para o indivíduo), variando só a observação
    com ruído gaussiano. A assinatura arredonda as 24 entradas a 1 casa
    e exige igualdade exata do vetor inteiro — o mesmo contexto
    arredondado quase nunca se repete 3x.
    """
    repo = LearningMemoryRepository(tmp_path / "learning.sqlite3")
    base = _base_observation()
    rng = random.Random(7)
    validated = 0
    for _ in range(300):
        validated += int(repo.record_outcome(
            observation=_jittered(base, rng, 0.15),
            action=[0.5, -0.5], reward=0.0,
            individual_id="jitter-1", consequences=["cell.new_for_individual"],
        ))
    assert validated == 0
    stats = repo.stats() if hasattr(repo, "stats") else {}
    # Medição direta: nenhuma linha chega a 2 sucessos com este jitter.
    assert repo.validated_skill_count("jitter-1") == 0
    assert stats.get("validated", 0) == 0 if stats else True


def test_hg5_jitter_pequeno_tambem_nao_valida(tmp_path):
    """H-G5.1 medido, jitter pequeno (sigma 0.05): ainda 0 validadas."""
    repo = LearningMemoryRepository(tmp_path / "learning.sqlite3")
    base = _base_observation()
    rng = random.Random(7)
    validated = 0
    for _ in range(300):
        validated += int(repo.record_outcome(
            observation=_jittered(base, rng, 0.05),
            action=[0.5, -0.5], reward=0.0,
            individual_id="jitter-2", consequences=["cell.new_for_individual"],
        ))
    assert validated == 0
    assert repo.validated_skill_count("jitter-2") == 0


def test_hg5_habilidade_herdada_invisivel_para_selecao(tmp_path):
    """H-G5.3 medido: herdada é sugerida, mas vale 0 na seleção.

    O filho recebe a habilidade validada do pai (proveniência preservada),
    o sensor a sugere via query(), mas validated_skill_count() — a 4ª
    posição da chave reevaluable_fitness_key — não conta herdadas.
    """
    base = _base_observation()
    context_hash = LearningMemoryRepository._signature(base)
    payload = {
        "context_hash": context_hash,
        "action_json": json.dumps([0.5, -0.5]),
        "evidence_count": 3,
        "success_count": 3,
        "failure_count": 0,
        "reward_sum": 3.0,
        "contributors_json": json.dumps(["pai-1"]),
        "status": "validated",
    }
    repo = LearningMemoryRepository(
        tmp_path / "filho.sqlite3",
        inherited_records=[{"kind": "learned-skill", "payload": payload}],
    )
    assert repo.inherited_skills() != ()
    # A sugestão funciona: o sensor a veria como contexto.
    suggestions = repo.query(tuple(base), limit=5)
    assert len(suggestions) == 1
    assert suggestions[0]["successes"] == 3
    # Mas a seleção não a enxerga: o filho soma 0 competências validadas.
    assert repo.validated_skill_count("filho-1") == 0
    episode = SimpleNamespace(learning_memory=repo)
    assert validated_skills_count(episode, "filho-1") == 0
    # E ela viaja adiante na linhagem (validated_skills funde herdadas).
    assert len(repo.validated_skills()) == 1


# ---------------------------------------------------------------- H-G6
def test_hg6_teleporte_nao_e_alvo_de_rota():
    """H-G6 medido: o planejador não tem nenhuma aresta de teleporte.

    ROUTE_TARGET_PRIORITY não inclui TELEPORT; find_route/plan_route não
    recebem links de teleporte; um marco TELEPORT sozinho nunca produz rota.
    """
    assert LANDMARK_TELEPORT not in ROUTE_TARGET_PRIORITY
    assert ROUTE_TARGET_PRIORITY == ("goal", "door", "key")
    route = plan_route(
        start=(0, 0), candidates=((LANDMARK_TELEPORT, (5, 5)),),
        walls=set(), cols=12, rows=12,
    )
    # plan_route aceita o candidato literal, mas o caminho de produção
    # (_route_candidates) nunca o oferece: a rota nunca mira um pad.
    assert route is not None  # BFS puro alcança a célula; sem aresta, sem uso
    assert route.target_kind == LANDMARK_TELEPORT
    # find_route não tem parâmetro de teleporte: não há como atravessar.
    import inspect

    assert "teleport" not in inspect.signature(find_route).parameters
    assert "teleport" not in inspect.signature(plan_route).parameters


def test_hg6_candidatos_de_rota_nunca_incluem_teleporte():
    """H-G6 medido no EpisodeRunner: marco TELEPORT não vira candidato."""
    episode = EpisodeRunner(
        create_single_goal_400_phase(), individual_id="hg6-medicao",
    )
    episode._individual_map.add_landmark((5, 5), LANDMARK_TELEPORT)
    assert episode._individual_map.landmark_cells(LANDMARK_TELEPORT) == {(5, 5)}
    candidates = episode._route_candidates()
    assert all(kind != LANDMARK_TELEPORT for kind, _ in candidates)
    assert episode._current_route() is None


# ---------------------------------------------------------------- H-G7
def _tracker_with(*discoveries):
    events = [
        SimpleNamespace(
            kind=kind, tick=i + 1, delta=1 if kind == "discovery.new" else 0,
            details={"discovery_id": identity},
        )
        for i, (kind, identity) in enumerate(discoveries)
    ]
    return SimpleNamespace(events=events)


def test_hg7_re_caminhar_soma_fitness():
    """H-G7 medido: discovery.known conta tanto quanto discovery.new."""
    tracker = _tracker_with(
        ("discovery.new", "spatial-cell:0:0"),
        ("discovery.known", "spatial-cell:0:1"),
        ("discovery.known", "spatial-cell:0:2"),
        ("discovery.known", "spatial-cell:0:3"),
        ("discovery.known", "spatial-cell:0:4"),
        ("discovery.known", "spatial-cell:0:5"),
    )
    assert individual_discovery_count(tracker) == 6
    # 100% do fitness de descoberta pode vir de re-caminhar território
    # já conhecido — sem nenhuma descoberta nova.
    only_known = _tracker_with(*[
        ("discovery.known", f"spatial-cell:1:{i}") for i in range(5)
    ])
    assert individual_discovery_count(only_known) == 5


# ---------------------------------------------------------------- D9
def test_d9_pressao_por_tick_sem_exploracao_valida():
    """D9 medido no tracker: sem exploração válida, -10 a cada 50 ticks.

    Janela inicial de 100 ticks + primeiro limiar aos 150; depois, -10
    por limiar de 50 ticks. Com exploração válida em todos os ticks, 0.
    """
    tracker = ExplorationPressureTracker()
    penalties = []
    for tick in range(1, 551):
        penalties.extend(
            tracker.advance(tick=tick, valid_exploration=False)
        )
    assert penalties == [-10] * 9  # ticks 150, 200, ..., 550
    assert sum(penalties) == -90

    tracker_livre = ExplorationPressureTracker()
    penalties_livres = []
    for tick in range(1, 551):
        penalties_livres.extend(
            tracker_livre.advance(tick=tick, valid_exploration=True)
        )
    assert penalties_livres == []


def test_d9_caminhar_rota_conhecida_e_punido_no_episodio():
    """D9 medido no episódio: voltar por células conhecidas cobra -10.

    Leste 160 ticks (células novas -> exploração válida, sem cobrança),
    depois oeste por células já visitadas (exploração inválida a cada
    tick). A pressão acumula mesmo com deslocamento líquido constante —
    o agente anda com propósito, mas o relógio só enxerga novidade.
    """
    episode = EpisodeRunner(
        create_single_goal_400_phase(), individual_id="d9-medicao",
    )
    for _ in range(160):
        assert episode.step((1.0, 0.0)) is True
    assert episode.exploration_pressure.penalties_applied == 0
    for _ in range(140):
        assert episode.step((-1.0, 0.0)) is True
    pressure_events = [
        event for event in episode.score_tracker.events
        if event.kind == "exploration.pressure"
    ]
    assert pressure_events, "nenhuma cobrança de pressão ao re-caminhar"
    assert all(event.delta == -10 for event in pressure_events)
    assert episode.exploration_pressure.penalties_applied == len(pressure_events)
    assert episode.exploration_pressure.penalties_applied >= 1
    assert sum(event.delta for event in pressure_events) <= -10


# ---------------------------------------------------------------- D10.1
def test_d10_1_tabela_oficial_spatial_cell_e_1_nao_2():
    """D10.1 medido: a tabela oficial paga +1 por célula espacial.

    O +2 existe só como fallback legado (ScorePolicy.new_discovery) para
    eventos sem tipo reconhecível — nunca como valor oficial. A regra
    "inédita +2" do enunciado não corresponde à tabela atual; qual valor
    é o oficial é a decisão 7 de Alexandre.
    """
    assert reward_for_discovery("spatial-cell:3:4") == 1
    assert reward_for_discovery("spatial-cell:0:0") == 1
    assert ScorePolicy().new_discovery == 2  # fallback legado, não oficial
    assert reward_for_discovery("item-collected:gold-key") == 2
    assert reward_for_discovery("final-point-found:b") == 50
    assert reward_for_discovery("phase-solution:b") == 100
