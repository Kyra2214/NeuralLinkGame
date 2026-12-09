"""Módulo 16 — EpisodeRecorder: gravação de episódios sem expor B.

Antes deste módulo, o `EpisodeRecorder` assinava `"*"` com todas as
classes e guardava `event.to_dict()` completo no arquivo de auditoria
(`engine/recording.py:51,186-189`): um evento declarado PUBLIC com
`goal_distance` ou a célula de B no payload ia inteiro para o JSON do
episódio — e de lá para o SQLite da memória episódica, para os arquivos
do experimento e para o HTML do observatório espacial.

A política agora é a mesma do journal do EventBus (módulos 13/15), sem
segunda classificação: na escrita, cada evento é persistido pela visão
redigida (metadados de correlação em claro; cada metade — payload,
consequence — cuja classe de CONTEÚDO não é PUBLIC vira o marcador
`{"redacted": True}`); na leitura, arquivos legados (versão 1, sem
redação) são redigidos e marcados como legados. A classe que decide é a
do conteúdo, não a declarada.

Valores secretos distintivos usados nas sondas: coordenadas 137/211,
`goal_distance` 307 — buscados no JSON gravado e nos dicionários lidos.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from neural_link_game.core.config import SimulationConfig
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.engine.events import (
    AccessClass,
    EventBus,
    WorldEvent,
    issue_evaluator_authorization,
    redacted_event,
)
# Os testes atuam como avaliador: a capability é emitida aqui (módulo 23).
AUTH = issue_evaluator_authorization()

from neural_link_game.engine.recording import (
    EpisodeRecorder,
    load_episode_record,
    redact_recorded_event,
    redacted_episode_document,
)
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.examples.render_spatial_map import load_life_history
from neural_link_game.lab.replay import EpisodeReplay
from neural_link_game.lab.repository import ExperimentRepository
from neural_link_game.persistence.experience_repository import EpisodeMemoryRepository
from neural_link_game.persistence.json_document import encode_document

SECRET_X = 137
SECRET_Y = 211
SECRET_DISTANCE = 307


def _recorder(**kwargs):
    params = {
        "phase_id": "phase", "phase_version": "1", "seed": 1,
        "code_version": "test", "episode_id": "episode-1",
    }
    params.update(kwargs)
    return EpisodeRecorder(**params)


def _recorded_events(recorder):
    return recorder.to_dict()["events"]


def _publish(bus, name, payload, tick=2, access_class=AccessClass.PUBLIC, **extra):
    # O helper publica como avaliador (módulo 23): assinar
    # DEBUG/MISSION_SECRET no setup exige a capability; para as demais
    # classes ela é ignorada.
    bus.publish(
        tick, name, payload,
        experiment_id="experiment-1", episode_id="episode-1",
        access_class=access_class, authorization=AUTH, **extra,
    )
    bus.dispatch_pending()


def _secret_payload():
    return {"goal_distance": SECRET_DISTANCE, "cell": {"x": SECRET_X, "y": SECRET_Y}}


def _assert_no_secret(text_or_obj):
    text = text_or_obj if isinstance(text_or_obj, str) else json.dumps(text_or_obj)
    assert "goal_distance" not in text
    assert str(SECRET_DISTANCE) not in text
    assert str(SECRET_X) not in text
    assert str(SECRET_Y) not in text


# ------------------------------------------------------------ escrita: redação


def test_declared_public_event_with_secret_payload_is_redacted_on_write():
    recorder = _recorder()
    bus = EventBus()
    recorder.attach(bus, authorization=AUTH)
    _publish(bus, "probe.secret", _secret_payload(), access_class=AccessClass.PUBLIC)

    stored = _recorded_events(recorder)[0]
    assert stored["payload"] == {"redacted": True}
    # Metadados de correlação continuam presentes.
    assert stored["sequence"] == 1
    assert stored["tick"] == 2
    assert stored["name"] == "probe.secret"
    assert stored["experiment_id"] == "experiment-1"
    assert stored["episode_id"] == "episode-1"
    assert stored["access_class"] == "public"
    # O arquivo gravado (JSON) não contém nenhum valor secreto.
    _assert_no_secret(recorder.to_json())


def test_secret_consequence_is_redacted_but_public_payload_stays():
    recorder = _recorder()
    bus = EventBus()
    recorder.attach(bus, authorization=AUTH)
    _publish(
        bus, "probe.mixed", {"ok": True},
        consequence={"cell": {"x": SECRET_X, "y": SECRET_Y}},
        access_class=AccessClass.PUBLIC,
    )

    stored = _recorded_events(recorder)[0]
    assert stored["payload"] == {"ok": True}
    assert stored["consequence"] == {"redacted": True}
    _assert_no_secret(recorder.to_json())


def test_public_content_event_stays_in_clear():
    recorder = _recorder()
    bus = EventBus()
    recorder.attach(bus, authorization=AUTH)
    _publish(
        bus, "door.opened", {"door_id": "d1", "opened": True},
        consequence={"opened": True}, access_class=AccessClass.PUBLIC,
    )

    stored = _recorded_events(recorder)[0]
    assert stored["payload"] == {"door_id": "d1", "opened": True}
    assert stored["consequence"] == {"opened": True}
    round_trip = json.loads(recorder.to_json())["payload"]
    assert round_trip["events"][0] == stored


def test_mission_secret_event_with_secret_content_is_redacted():
    recorder = _recorder()
    bus = EventBus()
    recorder.attach(bus, authorization=AUTH)
    _publish(bus, "goal.reached", _secret_payload(), access_class=AccessClass.MISSION_SECRET)

    assert _recorded_events(recorder)[0]["payload"] == {"redacted": True}
    _assert_no_secret(recorder.to_json())


def test_mission_secret_event_with_public_content_stays_in_clear():
    # A fronteira é a classe do CONTEÚDO, não a declarada: um evento
    # declarado MISSION_SECRET cujo payload é PUBLIC continua em claro.
    recorder = _recorder()
    bus = EventBus()
    recorder.attach(bus, authorization=AUTH)
    _publish(bus, "phase.won", {"ok": True}, access_class=AccessClass.MISSION_SECRET)

    stored = _recorded_events(recorder)[0]
    assert stored["payload"] == {"ok": True}
    assert stored["access_class"] == "mission_secret"


def test_individual_event_with_public_content_stays_in_clear():
    # Forma do teste de envelope existente: conteúdo PUBLIC, classe
    # declarada INDIVIDUAL — continua gravado integralmente.
    recorder = _recorder()
    bus = EventBus()
    recorder.attach(bus, authorization=AUTH)
    _publish(
        bus, "interaction.result", {"extension": {"kept": True}},
        actor_id="agent-a", target_id="door-1",
        decision_id="decision-1", action_id="action-1",
        consequence={"opened": True}, access_class=AccessClass.INDIVIDUAL,
        provenance=("world", "interaction"),
    )

    stored = _recorded_events(recorder)[0]
    assert stored["actor_id"] == "agent-a"
    assert stored["decision_id"] == "decision-1"
    assert stored["consequence"] == {"opened": True}
    assert stored["access_class"] == "individual"
    assert stored["provenance"] == ["world", "interaction"]
    assert json.loads(recorder.to_json())["payload"]["events"][0] == stored


def test_to_dict_events_are_the_redacted_view():
    recorder = _recorder()
    bus = EventBus()
    recorder.attach(bus, authorization=AUTH)
    _publish(bus, "probe.secret", _secret_payload(), access_class=AccessClass.PUBLIC)

    assert recorder.to_dict()["events"][0]["payload"] == {"redacted": True}
    # A visão em WorldEvent e a visão em dicionário são a mesma política.
    event = WorldEvent(
        1, 2, "probe.secret", _secret_payload(), access_class=AccessClass.PUBLIC
    )
    assert redacted_event(event).to_dict() == redact_recorded_event(event.to_dict())


def test_redaction_is_idempotent():
    redacted = {"sequence": 1, "tick": 2, "name": "probe.secret",
                "payload": {"redacted": True}, "consequence": None}
    assert redact_recorded_event(redacted) == redacted
    assert redact_recorded_event(redact_recorded_event(redacted)) == redacted


# ------------------------------------------------- replay a partir de arquivo


@pytest.fixture(scope="module")
def phase():
    return create_single_goal_400_phase()


def test_replay_from_redacted_record_works_and_secret_does_not_resurface(phase):
    runner = EpisodeRunner(
        phase, SimulationConfig(seed=5, max_steps_per_episode=6), individual_id="agent-a"
    )
    for _ in range(3):
        runner.step((0.5, 0.25))
    runner.world.emit_event(
        "probe.secret", _secret_payload(), access_class=AccessClass.PUBLIC
    )
    runner.world.events.dispatch_pending()
    while runner.status == "running":
        runner.step((0.5, 0.25))
    result = runner.result()

    record_json = result.record_json
    assert json.loads(record_json)["schema_version"] == 2
    # Integração (2026-12-09): o registro traz ``episode_id`` aleatório
    # (uuid4 hex, sem relação com B) repetido em actions/events/metadata —
    # um hex aleatório contém as substrings "137"/"211"/"307" em ~2% das
    # execuções por registro (~4% neste teste, que verifica dois
    # registros). Falso positivo, não vazamento — o mesmo mecanismo do
    # ``world_id`` no teste do snapshot do módulo 29. O id é removido do
    # texto antes da asserção; todo o resto do registro continua coberto.
    episode_id = json.loads(record_json)["payload"]["metadata"]["episode_id"]
    _assert_no_secret(record_json.replace(episode_id, ""))
    # O replay usa só metadados e ações — a redação dos eventos não o afeta.
    replayed = EpisodeReplay().replay(record_json, phase)
    assert replayed.replay.status == result.status == "timeout"
    assert replayed.replay.final_tick == result.final_tick == 6
    assert replayed.action_count == 6
    # O segredo não ressurge no registro produzido pelo replay.
    replayed_json = replayed.replay.record_json
    replayed_episode_id = json.loads(replayed_json)["payload"]["metadata"][
        "episode_id"
    ]
    _assert_no_secret(replayed_json.replace(replayed_episode_id, ""))
    # E os eventos do resultado do episódio original já são a visão redigida.
    secret = [e for e in result.events if e["name"] == "probe.secret"]
    assert len(secret) == 1
    assert secret[0]["payload"] == {"redacted": True}


# ------------------------------------------------------------------- importação


def _export_with_record_json(record_json):
    return json.dumps({
        "kind": "individual_episodic_memory",
        "schema_version": 2,
        "episodes": [{
            "episode_id": "ep-1", "individual_id": "ind-1", "generation": 0,
            "phase_id": "p1", "phase_revision": "1", "outcome": "completed",
            "score": 5, "final_tick": 10, "metrics": {}, "experience": {},
            "record_json": record_json, "initial_state": {}, "final_state": {},
            "recorded_at": 1.0,
        }],
    })


def test_import_of_redacted_record_keeps_secret_out(tmp_path):
    # A identidade do registro (episódio/fase) precisa coincidir com a
    # linha do export — como na importação real.
    recorder = _recorder(episode_id="ep-1", phase_id="p1")
    bus = EventBus()
    recorder.attach(bus, authorization=AUTH)
    _publish(bus, "probe.secret", _secret_payload(), access_class=AccessClass.PUBLIC)
    _publish(bus, "door.opened", {"door_id": "d1"}, access_class=AccessClass.PUBLIC)

    repository = EpisodeMemoryRepository(tmp_path / "episodes.sqlite3")
    assert repository.import_json(_export_with_record_json(recorder.to_json())) == 1
    stored = repository.search()[0]["record_json"]
    _assert_no_secret(stored)
    events = json.loads(stored)["payload"]["events"]
    assert events[0]["payload"] == {"redacted": True}
    assert events[1]["payload"] == {"door_id": "d1"}


def test_import_of_legacy_record_is_accepted_but_read_as_restricted(tmp_path):
    legacy = encode_document("episode_record", 1, {
        "metadata": {"episode_id": "ep-1", "individual_id": "ind-1",
                     "phase_id": "p1", "phase_version": "1"},
        "events": [{
            "sequence": 1, "tick": 2, "name": "probe.secret",
            "payload": _secret_payload(), "access_class": "public",
        }],
        "observations": [], "actions": [], "network_traces": [],
        "trajectory": [], "outcome": "completed", "final_tick": 2,
        "individual_state": {"initial": None, "final": None},
    })
    repository = EpisodeMemoryRepository(tmp_path / "episodes.sqlite3")
    assert repository.import_json(_export_with_record_json(legacy)) == 1
    # A importação preserva os bytes (append-only, sem reescrever história):
    # a verificação é feita sobre os bytes armazenados, não sobre a visão
    # de leitura (módulo 25: search() devolve a visão redigida).
    import sqlite3
    connection = sqlite3.connect(tmp_path / "episodes.sqlite3")
    stored_bytes = connection.execute(
        "SELECT record_json FROM individual_episodes"
    ).fetchone()[0]
    connection.close()
    assert stored_bytes == legacy
    # ...e a leitura trata o arquivo legado como restrito.
    payload = load_episode_record(repository.search()[0]["record_json"])
    assert payload["events"][0]["payload"] == {"redacted": True}
    assert payload["redaction"]["legacy_unredacted"] is True
    _assert_no_secret(payload)


# ------------------------------------------------------- leitura de legados (v1)


def _legacy_record_json():
    return encode_document("episode_record", 1, {
        "metadata": {"episode_id": "episode-1", "phase_id": "phase",
                     "phase_version": "1", "seed": 1, "code_version": "test"},
        "events": [
            {"sequence": 1, "tick": 2, "name": "probe.secret",
             "payload": _secret_payload(), "experiment_id": "experiment-1",
             "episode_id": "episode-1", "access_class": "public"},
            {"sequence": 2, "tick": 3, "name": "door.opened",
             "payload": {"door_id": "d1"}, "access_class": "public"},
        ],
        "observations": [], "actions": [], "network_traces": [],
        "trajectory": [], "outcome": "completed", "final_tick": 3,
        "individual_state": {"initial": None, "final": None},
    })


def test_legacy_file_read_is_restricted_and_marked():
    payload = load_episode_record(_legacy_record_json())

    assert payload["events"][0]["payload"] == {"redacted": True}
    assert payload["events"][0]["name"] == "probe.secret"
    assert payload["events"][0]["sequence"] == 1
    assert payload["events"][0]["experiment_id"] == "experiment-1"
    # O evento público continua importável, em claro.
    assert payload["events"][1]["payload"] == {"door_id": "d1"}
    # O caráter legado fica explícito na visão de leitura.
    assert payload["redaction"] == {
        "schema_version": 1,
        "legacy_unredacted": True,
        "events_redacted_on_read": True,
    }
    _assert_no_secret(payload)


def test_v2_read_has_no_legacy_marker_and_is_idempotent():
    recorder = _recorder()
    bus = EventBus()
    recorder.attach(bus, authorization=AUTH)
    _publish(bus, "probe.secret", _secret_payload(), access_class=AccessClass.PUBLIC)
    _publish(bus, "door.opened", {"door_id": "d1"}, access_class=AccessClass.PUBLIC)

    first = load_episode_record(recorder.to_json())
    assert "redaction" not in first
    assert first["events"][0]["payload"] == {"redacted": True}
    assert first["events"][1]["payload"] == {"door_id": "d1"}
    # Releitura da visão não muda nada: não há como "des-redigir".
    second = load_episode_record(json.dumps({
        "kind": "episode_record", "schema_version": 2, "payload": first,
    }))
    assert second == first


def test_load_rejects_non_envelopes():
    with pytest.raises(ValueError):
        load_episode_record("{não é json")
    with pytest.raises(ValueError):
        load_episode_record(json.dumps({"kind": "outro", "schema_version": 1, "payload": {}}))
    with pytest.raises(ValueError):
        load_episode_record(json.dumps(
            {"kind": "episode_record", "schema_version": 2, "payload": []}))
    with pytest.raises(ValueError):
        load_episode_record(json.dumps(["não", "é", "objeto"]))


def test_redacted_episode_document_ignores_non_envelopes():
    opaque = {"payload": {"events": [{"payload": _secret_payload()}]}, "x": 1}
    assert redacted_episode_document(opaque) == opaque


def test_repository_read_episode_redacts_legacy_file(tmp_path):
    repo = ExperimentRepository(tmp_path)
    repo.create_experiment("exp", name="N", metadata={})
    episode_path = repo.root / "exp" / "episodes" / "ep-legacy.json"
    episode_path.write_text(_legacy_record_json(), encoding="utf-8")

    read = repo.read_episode("exp", "ep-legacy")
    assert read["payload"]["events"][0]["payload"] == {"redacted": True}
    assert read["payload"]["events"][1]["payload"] == {"door_id": "d1"}
    assert read["payload"]["redaction"]["legacy_unredacted"] is True
    _assert_no_secret(read)
    # O arquivo em disco não foi reescrito pela leitura.
    assert json.loads(episode_path.read_text(encoding="utf-8"))["schema_version"] == 1
    assert "goal_distance" in episode_path.read_text(encoding="utf-8")


def test_spatial_map_life_history_redacts_legacy_record(tmp_path):
    database = tmp_path / "episodes.sqlite3"
    connection = sqlite3.connect(database)
    connection.execute("""
        CREATE TABLE individual_episodes (
            episode_id TEXT, individual_id TEXT, generation INTEGER,
            phase_id TEXT, phase_revision TEXT, outcome TEXT, score INTEGER,
            final_tick INTEGER, metrics_json TEXT, experience_json TEXT,
            record_json TEXT NOT NULL, initial_state_json TEXT NOT NULL,
            final_state_json TEXT NOT NULL, recorded_at REAL NOT NULL
        )
    """)
    connection.execute(
        "INSERT INTO individual_episodes VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        ("episode-1", "agent-1", 3, "phase:1", "1", "completed", 12, 2,
         json.dumps({"steps": 2}), json.dumps({"items": []}),
         _legacy_record_json(), json.dumps({"x": 0}), json.dumps({"x": 2}), 1.0),
    )
    connection.commit()
    connection.close()

    lives = load_life_history(database)
    assert len(lives) == 1
    assert lives[0]["events"][0]["payload"] == {"redacted": True}
    assert lives[0]["events"][1]["payload"] == {"door_id": "d1"}
    _assert_no_secret(lives)


def test_recorder_schema_version_is_2():
    assert EpisodeRecorder.SCHEMA_VERSION == 2
    assert json.loads(_recorder().to_json())["schema_version"] == 2
