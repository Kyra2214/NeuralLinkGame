"""Módulo 38 — fronteira do processo, ficheiros legados e residuais.

(a) Fronteira do processo: a sonda (probes-m30-38/m38_probe.py) re-verificou
    no HEAD os limites do módulo 29 (a fila drena, _recent_events é só o
    tick actual, a falha secreta sai após 3 tentativas, as superfícies
    públicas redigem) e encontrou UMA retenção sem teto: o registo de
    descartes de falhas secretas (só metadados) crescia sem limite — um
    registo por descarte, para sempre. A correção é um anel com teto
    (1000 descartes mais recentes), no registo vivo e no restauro. O resto
    da fronteira (evento integral em bus._queue / bus._failures /
    world._recent_events) é estrutural: a entrega e o retry precisam dele;
    regista-se honestamente o que permanece sem validação comportamental.
(b) Ficheiros legados: migração não destrutiva (lab/legacy_redaction.py) —
    original preservado byte a byte no arquivo restrito, cópia redigida no
    caminho original, manifesto com hashes. Nada é apagado.
(c) Residuais do mesmo tema, confirmados pela sonda e travados aqui como
    comportamento documentado (não como defeitos a corrigir — a correção
    genérica exigiria falsos positivos): pares repartidos sob chaves
    arbitrárias (x1/x2) continuam PUBLIC, o escalar 307 sob chave
    desconhecida continua PUBLIC, e o ponto penúltimo da trajetória de um
    episódio vencido fica a ~1 passo de B (o módulo 25 removeu só o último).
"""

import json
import math
import os
import stat

import pytest

from neural_link_game.core.config import SimulationConfig
from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.engine.events import (
    AccessClass,
    EventBus,
    issue_evaluator_authorization,
)
from neural_link_game.engine.recording import load_episode_record
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.lab.legacy_redaction import (
    redact_legacy_episode_files,
    redact_legacy_experiments_root,
)
from neural_link_game.memory.access_policy import classify_payload

AUTH = issue_evaluator_authorization()
SECRET = {"goal_distance": 307, "cell": {"x": 137, "y": 211}}
GOAL = (300.0, 200.0)


def _legacy_v1_record():
    return {
        "kind": "episode_record", "schema_version": 1,
        "payload": {
            "events": [{"sequence": 1, "tick": 2, "name": "probe.secret",
                        "payload": dict(SECRET), "access_class": "public"}],
            "trajectory": [{"tick": 0, "individual_id": "x", "x": 10.0, "y": 20.0}],
            "outcome": "timeout",
            "individual_state": {"initial": None, "final": None},
            "metadata": {}, "observations": [], "actions": [], "network_traces": [],
        },
    }


# ---------------------------------------------------------------- (a) retenção


def _failing_bus():
    bus = EventBus()

    def _boom(event):
        raise RuntimeError("falha de teste")

    bus.subscribe(
        "probe.secret", _boom,
        allowed_access=frozenset(AccessClass), authorization=AUTH,
    )
    return bus, _boom


def test_queue_drains_and_recent_events_hold_one_tick(tmp_path):
    bus, _ = _failing_bus()
    bus.publish(
        1, "probe.secret", dict(SECRET),
        access_class=AccessClass.MISSION_SECRET, authorization=AUTH,
    )
    assert len(bus._queue) == 1
    assert bus._queue[0].payload == SECRET
    bus.dispatch_pending()
    assert len(bus._queue) == 0


def test_secret_failure_leaves_after_three_attempts():
    bus, _ = _failing_bus()
    bus.publish(
        1, "probe.secret", dict(SECRET),
        access_class=AccessClass.MISSION_SECRET, authorization=AUTH,
    )
    bus.dispatch_pending()
    assert len(bus._failures) == 1
    assert bus._failures[0].event.payload == SECRET  # fronteira: interno retém
    assert bus.failures[0].event.payload == {"redacted": True}  # público redige
    for _ in range(3):
        bus.retry_failed()
    assert len(bus._failures) == 0
    assert len(bus.dropped_secret_failures) == 1
    assert "goal_distance" not in json.dumps(bus.dropped_secret_failures[0].to_dict())


def test_dropped_secret_failures_are_capped():
    bus, _ = _failing_bus()
    for sequence in range(1005):
        bus._record_secret_drop(
            event_name="probe.secret", sequence=sequence, tick=sequence,
            handler_name="h", content_class=AccessClass.MISSION_SECRET,
            reason="handler_missing", attempts=1,
        )
    drops = bus.dropped_secret_failures
    assert len(drops) == 1000
    assert drops[0].sequence == 5  # os 5 mais antigos saíram
    assert drops[-1].sequence == 1004


def test_restore_trims_dropped_failures_to_cap():
    bus, _ = _failing_bus()
    snapshot = {"schema_version": 1, "dropped_secret_failures": [
        {"event_name": "e", "sequence": i, "tick": i, "handler_name": "h",
         "content_class": "mission_secret", "reason": "handler_missing",
         "attempts": 1}
        for i in range(1005)
    ]}
    bus.restore_failures_snapshot(snapshot)
    assert len(bus.dropped_secret_failures) == 1000
    assert bus.dropped_secret_failures[0].sequence == 5


# ---------------------------------------------------------------- (b) legados


def _write(path, document):
    path.write_text(
        json.dumps(document, ensure_ascii=False, sort_keys=True, indent=2),
        encoding="utf-8",
    )


def test_legacy_migration_keeps_original_and_redacts_copy(tmp_path):
    episodes = tmp_path / "episodes"
    episodes.mkdir()
    original = episodes / "ep-legacy.json"
    _write(original, _legacy_v1_record())
    assert "307" in original.read_text(encoding="utf-8")

    report = redact_legacy_episode_files(episodes)
    assert report["counts"] == {
        "scanned": 1, "redacted": 1, "already_clean": 0, "skipped": 0, "errors": 0,
    }
    # A cópia no caminho original já não tem o segredo e continua legível.
    text = original.read_text(encoding="utf-8")
    assert "307" not in text and '"x": 137' not in text
    view = load_episode_record(text)
    assert view["events"][0]["payload"] == {"redacted": True}
    # O original sobrevive byte a byte no arquivo restrito (0o600/0o700).
    archived = episodes / "_legacy_restricted" / "ep-legacy.json"
    assert archived.exists()
    assert json.loads(archived.read_text(encoding="utf-8")) == _legacy_v1_record()
    assert stat.S_IMODE(archived.stat().st_mode) == 0o600
    assert stat.S_IMODE((episodes / "_legacy_restricted").stat().st_mode) == 0o700
    # Manifesto com os hashes.
    manifest = json.loads(
        (episodes / "_legacy_restricted" / "_redaction_manifest.json")
        .read_text(encoding="utf-8")
    )
    entry = manifest["runs"][0]["report"]["files"][0]
    assert entry["sha256_before"] != entry["sha256_after"]
    # Segunda corrida: nada a fazer.
    again = redact_legacy_episode_files(episodes)
    assert again["counts"]["redacted"] == 0
    assert again["counts"]["already_clean"] == 1


def test_legacy_migration_dry_run_touches_nothing(tmp_path):
    episodes = tmp_path / "episodes"
    episodes.mkdir()
    original = episodes / "ep-legacy.json"
    _write(original, _legacy_v1_record())
    before = original.read_bytes()
    report = redact_legacy_episode_files(episodes, dry_run=True)
    assert report["counts"]["redacted"] == 1
    assert report["files"][0]["status"] == "would_redact"
    assert original.read_bytes() == before
    assert not (episodes / "_legacy_restricted").exists()


def test_legacy_migration_skips_clean_and_foreign_files(tmp_path):
    episodes = tmp_path / "episodes"
    episodes.mkdir()
    clean = {
        "kind": "episode_record", "schema_version": 2,
        "payload": {
            "events": [], "trajectory": [], "outcome": "timeout",
            "individual_state": {"initial": None, "final": None},
            "metadata": {}, "observations": [], "actions": [], "network_traces": [],
        },
    }
    _write(episodes / "ep-clean.json", clean)
    _write(episodes / "notes.json", {"note": "não é registro"})
    (episodes / "broken.json").write_text("{não json", encoding="utf-8")
    report = redact_legacy_episode_files(episodes)
    assert report["counts"] == {
        "scanned": 3, "redacted": 0, "already_clean": 1, "skipped": 2, "errors": 0,
    }
    assert not (episodes / "_legacy_restricted").exists()


def test_legacy_migration_refuses_to_overwrite_archived_original(tmp_path):
    episodes = tmp_path / "episodes"
    episodes.mkdir()
    _write(episodes / "ep-legacy.json", _legacy_v1_record())
    redact_legacy_episode_files(episodes)
    # Um novo ficheiro legado com o mesmo nome: o arquivo já tem o original.
    _write(episodes / "ep-legacy.json", _legacy_v1_record())
    with pytest.raises(ValueError, match="arquivo restrito"):
        redact_legacy_episode_files(episodes)
    # Nada foi tocado na segunda tentativa falhada.
    assert "307" in (episodes / "ep-legacy.json").read_text(encoding="utf-8")


def test_legacy_migration_over_experiments_root(tmp_path):
    root = tmp_path / "experiments"
    for exp in ("exp-a", "exp-b"):
        d = root / exp / "episodes"
        d.mkdir(parents=True)
        _write(d / "ep-1.json", _legacy_v1_record())
    report = redact_legacy_experiments_root(root)
    assert report["counts"]["redacted"] == 2
    assert len(report["reports"]) == 2


# ---------------------------------------------------------------- (c) residuais


def test_known_split_pairs_are_secret_arbitrary_keys_are_not():
    # Pares conhecidos (módulo 21): a lista é deliberadamente fechada.
    assert classify_payload({"u": 137, "v": 211}) is AccessClass.MISSION_SECRET
    assert classify_payload({"avg_x": 137.0, "avg_y": 211.0}) is AccessClass.MISSION_SECRET
    # Residual documentado: chaves arbitrárias escapam — uma regra genérica
    # ("dois inteiros quaisquer") marcaria dados legítimos como segredo.
    assert classify_payload({"x1": 137, "x2": 211}) is AccessClass.PUBLIC
    assert classify_payload({"foo": 307}) is AccessClass.PUBLIC
    assert classify_payload({"note": "137 211"}) is AccessClass.PUBLIC
    # ...mas as formas conhecidas continuam secretas.
    assert classify_payload({"goal_distance": 307}) is AccessClass.MISSION_SECRET
    assert classify_payload({"cell": {"x": 137, "y": 211}}) is AccessClass.MISSION_SECRET


def test_penultimate_trajectory_point_stays_one_step_from_goal(tmp_path):
    # Residual do módulo 25, confirmado: só o último ponto é removido.
    runner = EpisodeRunner(
        create_single_goal_400_phase(),
        SimulationConfig(fixed_delta_seconds=1.0, max_steps_per_episode=1000),
        individual_id="penult-1",
    )
    runner.agent.transform = Transform2D(position=Vector2(290.0, 200.0))
    goal = Vector2(*GOAL)
    ticks = 0
    while runner.status == "running" and ticks < 500:
        pos = runner.agent.transform.position
        delta = goal - pos
        dist = math.hypot(delta.x, delta.y)
        if dist < 0.05:
            break
        runner.step((delta.x / dist, delta.y / dist))
        ticks += 1
        if runner.objectives.phase_state == "won":
            break
    assert runner.result().status == "success"
    view = load_episode_record(runner.result().record_json)
    last = view["trajectory"][-1]
    dist = math.hypot(last["x"] - GOAL[0], last["y"] - GOAL[1])
    assert 0.0 < dist < 2.0, f"penúltimo ponto a {dist:.2f}u de B"
    assert (last["x"], last["y"]) != GOAL
