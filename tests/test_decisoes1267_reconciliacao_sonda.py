"""Sondas de CARACTERIZAÇÃO — reconciliação das decisões 1, 2, 6 e 7.

Propósito: demonstrar, no código real do HEAD, os pontos em que os dois
dossiês (A = 38c8b438, B = última onda) divergem ou em que um deles
afirma mais do que o código sustenta. Nenhum comportamento é mudado;
cada teste AFIRMA o comportamento atual medido:

- Decisão 2: o dreno reabastece a cada morte (sem teto/congelamento),
  mas a fila nunca excede ``pop`` e PODE esvaziar entre mortes —
  o término é probabilístico, não impossível (nuance do dossiê B
  contra a leitura "nunca esvazia" do dossiê A).
- Decisão 6: a base de contexto atual tem 32 entradas; ``query()``
  usa a mesma identidade exata de ``record_outcome()`` (herdada só é
  sugerida no contexto byte-idêntico); a AÇÃO é metade da identidade
  (mesmo contexto, ações distintas na 2.ª casa → nada valida);
  herdada não conta em ``validated_skill_count``; teleporte não é
  alvo de rota nem aresta, e a rota via pads soma 21 células
  (14 + 7) contra 12 diretas — 22 só se o salto custar 1;
  ``individual_discovery_count`` deduplica por identidade
  (base de fitness ≠ base de eventos do H-G7).
- Decisão 7 / D10.1: ``spatial-cell`` paga +1 oficial e nunca passa
  pelo fallback; ``teleporter-link`` (sem valor oficial, ``None``
  na tabela) paga +2 no SCORE via fallback legado — divergência
  com a regra 10 da tabela / REGRAS §3.1 que o dossiê A6/A7 omite.
- Decisão 7 / D9: a dívida de pressão é adiada, não perdoada
  (ticks válidos não zeram ``steps_since_green``) e a pressão
  sozinha cobra pela 1.ª vez no tick 150 (3.ª cobrança no 250).
"""

import inspect
from types import SimpleNamespace

from neural_link_game.domain.scoring import ScoreTracker
from neural_link_game.domain.scoring_table import reward_for_discovery
from neural_link_game.domain.sensors import default_agent_sensors
from neural_link_game.engine.events import WorldEvent
from neural_link_game.engine.individual_planning import produced_information
from neural_link_game.engine.route_planning import (
    LANDMARK_TELEPORT,
    ROUTE_TARGET_PRIORITY,
    find_route,
    plan_route,
)
from neural_link_game.evolution.evaluation import individual_discovery_count
from neural_link_game.evolution.experiment_lifecycle import BirthScheduler
from neural_link_game.evolution.exploration import ExplorationPressureTracker
from neural_link_game.examples.key_door_teleport_12x12 import ASCII_MAP
from neural_link_game.memory.learning_memory import LearningMemoryRepository


# ---------------------------------------------------------------- decisão 2
def test_dreno_reabastece_mas_fila_nunca_excede_pop_e_pode_esvaziar():
    """Sem congelamento/teto: cada morte enfileira; fila ≤ pop; pode esvaziar."""
    scheduler = BirthScheduler.initial(2)
    scheduler.release(tick=0)
    scheduler.advance(5)  # segundo nascimento inicial
    assert scheduler.pending == []

    # Morte durante um hipotético dreno: enfileira sempre (sem flag de fim).
    scheduler.record_death("1", "1", tick=scheduler.global_tick)
    assert len(scheduler.pending) == 1
    # Outra morte antes do nascimento: fila cresce, mas nunca acima de pop.
    scheduler.record_death("2", "2", tick=scheduler.global_tick)
    assert len(scheduler.pending) == 2  # == pop, o teto estrutural

    # Sem novas mortes, a fila esvazia na cadência: o término do dreno
    # depende de um limite de passo com fila vazia (probabilístico),
    # não é impossível por construção.
    for _ in range(20):
        scheduler.advance(1)
        if not scheduler.pending:
            break
    assert scheduler.pending == []


# ---------------------------------------------------------------- decisão 6
def test_base_de_contexto_atual_tem_32_entradas():
    sizes = [s.descriptor.output_size for s in default_agent_sensors()]
    assert sizes == [4, 16, 1, 1, 10]
    assert sum(sizes) == 32


def test_query_usa_identidade_exata_e_herdada_nao_conta(tmp_path):
    """Herdada só é sugerida no contexto exato; nunca conta na seleção."""
    parent = LearningMemoryRepository(tmp_path / "pai.sqlite3")
    context = [0.0] * 32
    for _ in range(3):
        parent.record_outcome(
            observation=context, action=[0.5, 0.0], reward=1.0,
            individual_id="pai", consequences=("cell.new_for_individual",),
        )
    assert parent.validated_skill_count("pai") == 1

    child = LearningMemoryRepository(tmp_path / "filho.sqlite3")
    child.inherit_validated_skills(parent.validated_skills())
    # Contexto byte-idêntico: sugere. Uma entrada deslocada de 0,06
    # (muda a 1.ª casa decimal): não sugere — identidade exata.
    assert len(child.query(context, limit=1)) == 1
    jittered = [0.06] + [0.0] * 31
    assert child.query(jittered, limit=1) == ()
    # E a herdada vale 0 na contagem de competência do filho.
    assert child.validated_skill_count("filho") == 0


def test_acao_e_metade_da_identidade(tmp_path):
    """Mesmo contexto 3× com ações distintas (2.ª casa) não valida nada."""
    repo = LearningMemoryRepository(tmp_path / "acao.sqlite3")
    context = [0.0] * 32
    for action in ([0.50, 0.0], [0.51, 0.0], [0.52, 0.0]):
        repo.record_outcome(
            observation=context, action=action, reward=1.0,
            individual_id="ind", consequences=("cell.new_for_individual",),
        )
    assert repo.validated_skill_count("ind") == 0
    # Controle: a mesma ação repetida valida (3 sucessos do mesmo par).
    for _ in range(3):
        repo.record_outcome(
            observation=context, action=[0.50, 0.0], reward=1.0,
            individual_id="ind", consequences=("cell.new_for_individual",),
        )
    assert repo.validated_skill_count("ind") == 1


def test_teleporte_sem_aresta_e_distancias_do_mapa():
    assert LANDMARK_TELEPORT not in ROUTE_TARGET_PRIORITY
    assert "teleport" not in inspect.signature(find_route).parameters
    assert "teleport" not in inspect.signature(plan_route).parameters

    walls = frozenset(
        (col, row)
        for row, line in enumerate(ASCII_MAP.splitlines())
        for col, cell in enumerate(line.split())
        if cell == "#"
    )

    def dist(start, target):
        route = find_route(
            start=start, target=target, target_kind="key",
            walls=walls, cols=12, rows=12,
        )
        return len(route.waypoints)

    assert dist((0, 0), (6, 6)) == 12          # A → chave direto
    assert dist((0, 0), (10, 4)) == 14         # A → pad A
    assert dist((1, 8), (6, 6)) == 7           # pad B → chave
    # Via pads: 14 + 7 = 21 células; 22 apenas se o salto custar 1 passo.
    assert dist((0, 0), (10, 4)) + dist((1, 8), (6, 6)) == 21


def test_fitness_deduplica_por_identidade():
    """Base do H-G7 no fitness é identidade distinta, não evento bruto."""
    tracker = SimpleNamespace(events=[
        SimpleNamespace(kind="discovery.new", details={"discovery_id": "spatial-cell:0:0"}),
        SimpleNamespace(kind="discovery.known", details={"discovery_id": "spatial-cell:0:0"}),
        SimpleNamespace(kind="discovery.known", details={"discovery_id": "spatial-cell:0:1"}),
        SimpleNamespace(kind="discovery.known", details={"discovery_id": "spatial-cell:0:1"}),
    ])
    # 4 eventos, 2 identidades: re-entrar na mesma célula não soma de novo.
    assert individual_discovery_count(tracker) == 2


# ---------------------------------------------------------------- decisão 7
def test_d10_1_spatial_cell_1_e_teleporter_link_paga_2_no_score():
    assert reward_for_discovery("spatial-cell:3:4") == 1
    assert reward_for_discovery("teleporter-link:ph:1") is None

    tracker = ScoreTracker("me")
    events = (
        WorldEvent(1, 1, "discovery.new", {
            "individual_id": "me", "discovery_id": "spatial-cell:3:4",
            "discovery_kind": "spatial-cell",
        }),
        WorldEvent(2, 1, "discovery.new", {
            "individual_id": "me", "discovery_id": "teleporter-link:ph:1",
            "discovery_kind": "teleporter-link",
        }),
        WorldEvent(3, 1, "discovery.new", {
            "individual_id": "me", "discovery_id": "tipo-inventado:1",
            "discovery_kind": "tipo-inventado",
        }),
    )
    # +1 oficial + 2 fallback + 2 fallback: tipo sem valor oficial
    # paga +2 no score (sem claim), contra a regra 10 da tabela.
    assert tracker.consume(events, world=None) == 1 + 2 + 2


def test_d9_divida_adiada_nao_perdoada_e_primeira_cobranca_150():
    tracker = ExplorationPressureTracker()
    penalties = []
    for tick in range(1, 251):
        # Válido até ao tick 200; inválido depois. A dívida acumulada
        # desde a graça (100) é cobrada de uma vez no 1.º tick inválido.
        penalties.extend(tracker.advance(tick=tick, valid_exploration=tick <= 200))
    # Tick 201 cobra a dívida inteira de uma vez (-20: limiares de 150
    # e 200 adiados); tick 250 cobra o terceiro limiar. Total -30 —
    # os 200 ticks válidos não perdoaram nada.
    assert penalties == [-10, -10, -10]

    pure = ExplorationPressureTracker()
    charges = []
    for tick in range(1, 251):
        charges.extend(
            (tick, p) for p in pure.advance(tick=tick, valid_exploration=False)
        )
    # Pressão sozinha: 1.ª cobrança no tick 150, 3.ª (mortal c/ piso -30) no 250.
    assert charges == [(150, -10), (200, -10), (250, -10)]


def test_d9_produced_information_so_tres_eventos():
    def event(name, **payload):
        return SimpleNamespace(name=name, payload=payload)

    assert produced_information([event("item.collected", agent_id="me")], "me")
    assert produced_information([event("door.opened", actor_entity_id="me")], "me")
    assert not produced_information(
        [event("discovery.known", individual_id="me")], "me")
    assert not produced_information(
        [event("discovery.new", individual_id="me")], "me")
    assert not produced_information(
        [event("entity.teleported", agent_id="me")], "me")
