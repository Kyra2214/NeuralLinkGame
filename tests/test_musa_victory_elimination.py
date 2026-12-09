"""Módulo 26 — vitória e herança por eliminação (E2, E3).

E2: a descoberta de fase validada devolvia o tick da vitória na
consequência (em payload e em payload.metadata) e o claim +2 de
pending_rewards() carregava o mesmo discovery_id — a ligação que permite
correlacionar vitória a descoberta. E3: get_known_cells era leitura livre
(8 visitadas num 3×3 ⇒ B é a 9ª) e as 20 features do mapa individual
codificavam a forma exata do conjunto conhecido.
"""

import json
import tempfile
import unittest
from pathlib import Path

from neural_link_game.engine.events import issue_evaluator_authorization
from neural_link_game.engine.individual_map import IndividualSpatialMap
from neural_link_game.examples.run_a_to_b_population import (
    _apply_pending_discovery_rewards,
)
from neural_link_game.memory.collective_memory import CollectiveMemory
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory

AUTH = issue_evaluator_authorization()


def _tmp_path():
    return Path(tempfile.mkdtemp())


def _validated_memory(tmp_path, *, metadata):
    memory = CollectiveMemory(tmp_path / "collective.sqlite3", allow_unscoped=True)
    for who, life, tick in (("agent-a", "life-a", 10), ("agent-b", "life-b", 12)):
        memory.classify_and_record(
            "phase-solution:single-individual-a-to-b-400:1",
            phase_id="phase-a", phase_revision=1, individual_id=who,
            generation=0, episode_id=life, tick=tick,
            context_id="sector-a", metadata=metadata, validated=True,
        )
    assert memory.is_validated(
        "phase-solution:single-individual-a-to-b-400:1",
        phase_id="phase-a", phase_revision=1, context_id="sector-a",
    )
    return memory


def _victory_metadata():
    return {
        "state": [0.0, 0.0],
        "action": [1.0, 0.0],
        "consequence": {"phase_state": "won", "tick": 7},
        "lesson": "door-opened",
    }


def _all_keys(value):
    if isinstance(value, dict):
        keys = set(value)
        for item in value.values():
            keys |= _all_keys(item)
        return keys
    if isinstance(value, list):
        keys = set()
        for item in value:
            keys |= _all_keys(item)
        return keys
    return set()


class VictorySignalTests(unittest.TestCase):
    def test_query_drops_victory_tick_but_keeps_won(self) -> None:
        memory = _validated_memory(_tmp_path(), metadata=_victory_metadata())
        (visible,) = memory.query_for_agent(
            phase_id="phase-a", phase_revision=1, context_id="sector-a",
        )
        payload = visible["payload"]
        self.assertEqual(payload["consequence"], {"phase_state": "won"})
        self.assertEqual(
            payload["metadata"]["consequence"], {"phase_state": "won"},
        )
        self.assertEqual(payload["metadata"]["lesson"], "door-opened")
        self.assertNotIn("tick", _all_keys(payload))

    def test_consequence_tick_rule_is_generic_not_phase_specific(self) -> None:
        memory = CollectiveMemory(_tmp_path() / "c.sqlite3", allow_unscoped=True)
        metadata = {
            "state": {"sensor": [0.1]},
            "action": {"move": [1.0]},
            "consequence": {"event": "door.opened", "tick": 3},
            "lesson": "key",
        }
        for who, life in (("agent-a", "life-a"), ("agent-b", "life-b")):
            memory.classify_and_record(
                "door-opened:door-1",
                phase_id="phase-a", phase_revision=1, individual_id=who,
                generation=0, episode_id=life, tick=5,
                context_id="sector-a", metadata=metadata, validated=True,
            )
        (visible,) = memory.query_for_agent(
            phase_id="phase-a", phase_revision=1, context_id="sector-a",
        )
        self.assertEqual(
            visible["payload"]["consequence"], {"event": "door.opened"},
        )

    def test_reward_claim_carries_no_discovery_id(self) -> None:
        memory = _validated_memory(_tmp_path(), metadata=_victory_metadata())
        (reward,) = memory.pending_rewards()
        # Contabilidade do avaliador intacta.
        self.assertEqual(reward["amount"], 100)  # phase-solution (Fase B)
        self.assertEqual(reward["individual_id"], "agent-a")
        self.assertEqual(reward["episode_id"], "life-a")
        self.assertEqual(reward["tick"], 10)
        self.assertIn("record_id", reward)
        # A identidade legível que ligava o +100 à descoberta de fase sumiu.
        self.assertNotIn("discovery_id", reward)
        self.assertEqual(reward["payload"]["consequence"], {"phase_state": "won"})
        self.assertNotIn("tick", _all_keys(reward["payload"]))

    def test_reward_still_applies_and_log_carries_no_discovery_id(self) -> None:
        tmp = _tmp_path()
        memory = _validated_memory(tmp, metadata=_victory_metadata())
        record_id = memory.pending_rewards()[0]["record_id"]
        log = tmp / "rewards.jsonl"
        finished = {"episode_id": "life-a", "score": 40}
        applied = _apply_pending_discovery_rewards(memory, [], [finished], log)
        self.assertEqual(applied, (record_id,))
        self.assertEqual(finished["score"], 140)  # 40 + 100 (phase-solution, Fase B)
        lines = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(lines), 1)
        self.assertEqual(
            set(lines[0]),
            {"event", "record_id", "individual_id", "episode_id", "tick", "delta"},
        )
        self.assertNotIn("discovery_id", lines[0])
        self.assertEqual(memory.pending_rewards(), ())


class KnownCellsAuthorizationTests(unittest.TestCase):
    def _world(self):
        tmp = _tmp_path()
        world = WorldKnowledgeMemory(tmp / "world.sqlite3")
        for x in range(3):
            for y in range(3):
                if (x, y) == (2, 2):
                    continue
                world.record_cell_observation(
                    map_id="tiny-3x3", cell_x=x, cell_y=y,
                    attributes={"visited": True}, individual_id="agent-a",
                    generation=0, episode_id="life-a", tick=1,
                )
        return world

    def test_reader_is_required(self) -> None:
        world = self._world()
        with self.assertRaises(TypeError):
            world.get_known_cells(map_id="tiny-3x3")
        with self.assertRaises(ValueError):
            world.get_known_cells(map_id="tiny-3x3", reader_id="  ")

    def test_reader_sees_only_own_cells(self) -> None:
        world = self._world()
        own = world.get_known_cells(map_id="tiny-3x3", reader_id="agent-a")
        self.assertEqual(len(own), 8)
        third = world.get_known_cells(map_id="tiny-3x3", reader_id="carol")
        self.assertEqual(third, ())
        # Sem o conjunto, a eliminação é impossível: 9 candidatas.
        self.assertEqual(
            len({(x, y) for x in range(3) for y in range(3)}), 9,
        )

    def test_evaluator_sees_full_set(self) -> None:
        world = self._world()
        cells = world.get_known_cells(
            map_id="tiny-3x3", reader_id="operator", authorization=AUTH,
        )
        self.assertEqual(len(cells), 8)
        self.assertEqual(
            {(c["cell"]["x"], c["cell"]["y"]) for c in cells},
            {(x, y) for x in range(3) for y in range(3)} - {(2, 2)},
        )

    def test_operator_string_without_capability_sees_nothing(self) -> None:
        # "operator" como string não é autorização (módulo 23): sem a
        # capacidade, o leitor só vê as células que ele próprio observou.
        world = self._world()
        self.assertEqual(
            world.get_known_cells(map_id="tiny-3x3", reader_id="operator"), (),
        )


class MapShapeQuantizationTests(unittest.TestCase):
    @staticmethod
    def _vectors(size):
        configs = [(x, y) for x in range(size) for y in range(size)]
        vectors = {}
        for missing in configs:
            spatial = IndividualSpatialMap(float(size), float(size))
            for x in range(size):
                for y in range(size):
                    if (x, y) != missing:
                        spatial.add_known((x, y))
            centre = size // 2
            vectors[missing] = spatial.features(centre + 0.5, centre + 0.5)
        return vectors

    def test_tiny_map_features_do_not_identify_missing_cell(self) -> None:
        # 3×3 e 5×5: as 9 (25) configurações produzem UM vetor — a célula
        # restante não é distinguível pelas features do cérebro.
        for size in (3, 5):
            with self.subTest(size=size):
                vectors = self._vectors(size)
                self.assertEqual(len(set(vectors.values())), 1)

    def test_raw_shape_still_distinguishes_proving_quantization_does_it(self) -> None:
        # A forma bruta (métodos privados, sem quantização) distingue as 9
        # configurações — é a quantização em features() que fecha, não a
        # ausência dos dados no mapa.
        raw = set()
        for missing in [(x, y) for x in range(3) for y in range(3)]:
            spatial = IndividualSpatialMap(3.0, 3.0)
            for x in range(3):
                for y in range(3):
                    if (x, y) != missing:
                        spatial.add_known((x, y))
            shape = tuple(spatial._direction_extents((1, 1))) + tuple(
                spatial._sector_densities((1, 1))
            )
            raw.add(shape)
        self.assertEqual(len(raw), 9)

    def test_seven_by_seven_keeps_only_sector_level_ambiguity(self) -> None:
        # Residual medido (não fechado): num 7×7 quase completo, as
        # densidades quantizadas ainda distinguem o setor da célula que
        # falta — 5 grupos — mas nenhuma configuração é identificada
        # sozinha: cada vetor é partilhado por ≥ 2 células candidatas.
        vectors = self._vectors(7)
        distinct = set(vectors.values())
        self.assertGreater(len(distinct), 1)
        self.assertLess(len(distinct), len(vectors))
        for vector in distinct:
            sharing = [m for m, v in vectors.items() if v == vector]
            self.assertGreaterEqual(len(sharing), 2)

    def test_coarse_direction_guidance_survives(self) -> None:
        # Um corredor conhecido para leste continua legível (extensão ≥ 1/3)
        # enquanto o oeste fica a 0 — a orientação grossa sobrevive.
        spatial = IndividualSpatialMap(20.0, 20.0)
        spatial.record_visit((5, 5))
        spatial.add_known_many([(6, 5), (7, 5), (8, 5), (9, 5),
                                (10, 5), (11, 5), (12, 5), (13, 5)])
        values = spatial.features(5.5, 5.5)
        self.assertEqual(len(values), 20)
        self.assertEqual(values[2], 2 / 3)  # leste: 8/16 → 2/3
        self.assertEqual(values[6], 0.0)  # oeste: nada conhecido
        self.assertTrue(all(0.0 <= value <= 1.0 for value in values))

    def test_known_fraction_stays_precise(self) -> None:
        # A fração conhecido/total não é forma do conjunto: 8/9 diz
        # quantas faltam, não qual falta — fica precisa.
        spatial = IndividualSpatialMap(3.0, 3.0)
        for x in range(3):
            for y in range(3):
                if (x, y) != (2, 2):
                    spatial.add_known((x, y))
        self.assertEqual(spatial.features(1.5, 1.5)[19], 8 / 9)


if __name__ == "__main__":
    unittest.main()
