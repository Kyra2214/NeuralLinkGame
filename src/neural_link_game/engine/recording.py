"""Registro serializável de episódios reproduzíveis.

Política de registro (módulo 16): o arquivo de episódio é um arquivo de
auditoria do operador — nunca entregue a agentes — mas é persistido,
copiado, exportado e renderizado em HTML, então o conteúdo secreto não
pode viajar nele em claro. Os eventos são gravados pela visão redigida
(:func:`neural_link_game.engine.events.redacted_event`): envelope e
metadados de correlação opacos em claro, cada metade (payload, consequence)
cuja classe de CONTEÚDO não é PUBLIC substituída pelo marcador
``{"redacted": True}`` e cada identificador que codifica o segredo
redigido por valor (módulo 19). A fronteira é a classe do conteúdo, não a
declarada — a mesma política do journal do EventBus (módulos 13/15), sem
segunda classificação.

Versão 2 do esquema: eventos redigidos na escrita. A versão 1 é o
formato legado (eventos completos, sem redação): arquivos antigos não
são reescritos, mas a leitura os trata como restritos — ver
:func:`load_episode_record` e :func:`redacted_episode_document`.
"""

import json
from math import isfinite
from typing import Any, Mapping

from neural_link_game.engine.events import (
    AccessClass,
    ENVELOPE_IDENTIFIER_FIELDS,
    REDACTED_IDENTIFIER,
    EvaluatorAuthorization,
    EventBus,
    WorldEvent,
    redacted_event,
)
from neural_link_game.memory.access_policy import classify_identifier, classify_payload
from neural_link_game.persistence.json_document import encode_document


def redact_snapshot_position(state: Any) -> Any:
    """Cópia de um estado individual com ``transform.position`` redigido.

    Só toca a forma do ``IndividualSnapshot`` (``{"transform": {"position":
    {...}}}``) — outras formas passam intactas, por identidade. A posição
    vira o marcador ``{"redacted": True}`` (o resto do estado — rotação,
    escala, corpo, cérebro, score — fica). Idempotente: uma posição já
    redigida devolve o próprio estado, sem cópia.
    """
    if not isinstance(state, dict):
        return state
    transform = state.get("transform")
    if not isinstance(transform, dict):
        return state
    position = transform.get("position")
    if not isinstance(position, dict) or position == {"redacted": True}:
        return state
    view = dict(state)
    view["transform"] = {**transform, "position": {"redacted": True}}
    return view


def _redact_episode_positions(payload_view: dict[str, Any]) -> dict[str, bool]:
    """Redige a posição final de um payload de episódio (módulo 25).

    Recebe uma CÓPIA do payload e muta-a (nunca o original):

    - ``trajectory``: remove o último ponto. O ponto final de um episódio
      vencido É B (só se vence estando sobre B); o resto do caminho é dado
      de auditoria legítimo e fica. (Residual documentado: o penúltimo
      ponto fica a um passo de B — a trajetória, por desenho, aponta para
      onde o agente terminou; o que some é B exato.)
    - ``individual_state.final``: redige ``transform.position`` (o resto do
      estado final fica).

    Devolve o que foi redigido (para o marcador de auditoria e para a
    idempotência — reler uma visão já redigida não remove outro ponto).
    """
    redacted: dict[str, bool] = {}
    trajectory = payload_view.get("trajectory")
    if isinstance(trajectory, list) and trajectory:
        payload_view["trajectory"] = list(trajectory[:-1])
        redacted["trajectory_final_redacted"] = True
    state = payload_view.get("individual_state")
    if isinstance(state, dict):
        final = state.get("final")
        if isinstance(final, dict):
            new_final = redact_snapshot_position(final)
            if new_final is not final:
                payload_view["individual_state"] = {**state, "final": new_final}
                redacted["final_position_redacted"] = True
    return redacted


def _episode_final_is_secret(payload: Mapping[str, Any], redaction: Mapping[str, Any]) -> bool:
    """True quando a posição final do payload deve ser redigida na leitura.

    - ``outcome == "success"``: o ponto final É B.
    - outcome ausente ou não-texto: documento legado/estrangeiro de
      resultado desconhecido — falha fechada.
    - qualquer outro outcome explícito (``"failure"``, ``"timeout"``,
      ``"completed"``): o agente demonstrably não terminou sobre B — fica.
    - já marcado (``trajectory_final_redacted``): não re-redigir
      (idempotência — a releitura não pode remover outro ponto).
    """
    if redaction.get("trajectory_final_redacted") is True:
        return False
    outcome = payload.get("outcome")
    if outcome == "success":
        return True
    return not isinstance(outcome, str) or not outcome.strip()


def _redact_bare_episode_document(document: dict[str, Any]) -> dict[str, Any]:
    """Visão legível de um documento de episódio sem envelope (módulo 25, F2).

    Documentos pré-envelope (sem ``kind == "episode_record"``) voltavam
    como estão — sem redação nenhuma. A heurística é conservadora: só é
    tratado como payload de episódio o dicionário com ``"events"`` no nível
    superior (a forma de ``EpisodeRecorder.to_dict()`` sem o envelope);
    qualquer outro documento opaco continua intacto. Nele, os eventos são
    redigidos por entrada (a mesma :func:`redact_recorded_event` dos
    envelopes v1) e a posição final segue a mesma regra de
    :func:`redacted_episode_document` — com a marca ``"redaction"`` a
    assinalar o que foi redigido nesta leitura. O arquivo em disco nunca é
    alterado.
    """
    if not isinstance(document.get("events"), list):
        return dict(document)
    view = dict(document)
    view["events"] = [
        redact_recorded_event(item) if isinstance(item, Mapping) else item
        for item in document["events"]
    ]
    redaction: dict[str, Any] = (
        dict(view["redaction"])
        if isinstance(view.get("redaction"), dict)
        else {}
    )
    if _episode_final_is_secret(view, redaction):
        redaction.update(_redact_episode_positions(view))
    # O documento é legado por definição (sem envelope): a marca é
    # incondicional quando o documento qualifica como payload de episódio.
    redaction["legacy_unredacted"] = True
    redaction["events_redacted_on_read"] = True
    view["redaction"] = redaction
    return view


def redact_recorded_event(event: Mapping[str, Any]) -> dict[str, Any]:
    """Visão legível de um evento gravado (dicionário) — redação por metade.

    Versão em dicionário da mesma política da escrita
    (:func:`neural_link_game.engine.events.redacted_event`): cada metade
    (payload, consequence) é classificada pelo CONTEÚDO com a política
    unificada do módulo 01 (:func:`classify_payload`) e a metade cuja
    classe não é PUBLIC vira o marcador ``{"redacted": True}``.
    Identidade opaca (sequence, tick, nome, ids opacos, classe declarada)
    é preservada: é metadado, não conteúdo. Identificadores que codificam
    o segredo são redigidos por valor (módulo 19,
    :func:`classify_identifier`): campos escalares viram ``None`` e
    entradas secretas de provenance viram o marcador — a mesma política
    da visão redigida de :class:`WorldEvent`, sem segunda classificação.

    Idempotente: o marcador classifica como PUBLIC, então reaplicar a
    redação a um evento já redigido não muda nada — um arquivo gravado
    com redação não pode ser "des-redigido" na leitura. Serve à leitura
    de arquivos legados (versão 1), cujos eventos chegam como dicionários
    e podem ser parciais.
    """
    view = dict(event)
    payload = view.get("payload")
    if isinstance(payload, Mapping) and classify_payload(dict(payload)) is not AccessClass.PUBLIC:
        view["payload"] = {"redacted": True}
    consequence = view.get("consequence")
    if isinstance(consequence, Mapping) and classify_payload(dict(consequence)) is not AccessClass.PUBLIC:
        view["consequence"] = {"redacted": True}
    for field in ENVELOPE_IDENTIFIER_FIELDS:
        value = view.get(field)
        if value is not None and classify_identifier(value) is not AccessClass.PUBLIC:
            view[field] = None
    provenance = view.get("provenance")
    if isinstance(provenance, (list, tuple)):
        view["provenance"] = [
            REDACTED_IDENTIFIER
            if classify_identifier(entry) is not AccessClass.PUBLIC
            else entry
            for entry in provenance
        ]
    return view


def redacted_episode_document(document: Mapping[str, Any]) -> dict[str, Any]:
    """Visão legível de um documento de episódio já decodificado.

    Documentos que não são envelopes ``episode_record`` (registros
    pré-envelope) passam pela heurística de
    :func:`_redact_bare_episode_document` — eventos e posição final
    redigidos por entrada (módulo 25, F2); só documentos sem ``"events"``
    no nível superior voltam como estão. Para envelopes, os eventos passam
    por :func:`redact_recorded_event` — idempotente para arquivos da versão
    2 (já redigidos na escrita) e restritivo para arquivos legados.

    Posição final (módulo 25, E1): quando o episódio venceu (ou o resultado
    é desconhecido — falha fechada para legados), o último ponto da
    trajetória e ``individual_state.final.transform.position`` são redigidos
    — o ponto final de um episódio vencido É B, e a posição final também.
    A marca ``"redaction"`` assinala o que foi redigido nesta leitura (e
    torna a releitura idempotente: uma visão já redigida não perde outro
    ponto). O documento armazenado nunca é alterado — a marca vive só na
    visão de leitura.
    """
    if not isinstance(document, dict):
        return document
    if document.get("kind") != "episode_record":
        return _redact_bare_episode_document(document)
    payload = document.get("payload")
    if not isinstance(payload, dict):
        return dict(document)
    view = dict(document)
    payload_view = dict(payload)
    events = payload.get("events")
    if isinstance(events, list):
        payload_view["events"] = [
            redact_recorded_event(item) if isinstance(item, Mapping) else item
            for item in events
        ]
    redaction: dict[str, Any] = (
        dict(payload_view["redaction"])
        if isinstance(payload_view.get("redaction"), dict)
        else {}
    )
    if _episode_final_is_secret(payload_view, redaction):
        redaction.update(_redact_episode_positions(payload_view))
    version = document.get("schema_version")
    if version != EpisodeRecorder.SCHEMA_VERSION:
        redaction.update({
            "schema_version": (
                version if isinstance(version, int) and not isinstance(version, bool)
                else None
            ),
            "legacy_unredacted": True,
            "events_redacted_on_read": True,
        })
    if redaction:
        payload_view["redaction"] = redaction
    view["payload"] = payload_view
    return view


def load_episode_record(record_json: str) -> dict[str, Any]:
    """Lê um registro de episódio (JSON) como visão legível — ponto de leitura canônico.

    Decodifica o envelope ``episode_record`` e devolve o payload com os
    eventos redigidos por :func:`redacted_episode_document`: arquivos da
    versão 2 já nascem redigidos e a releitura é idempotente; arquivos
    legados (versão 1, sem redação) têm os eventos redigidos aqui e o
    payload marcado com ``"redaction"`` (``legacy_unredacted: True``) —
    o segredo não vaza para o leitor e o caráter legado fica explícito.
    O arquivo em disco nunca é reescrito por esta leitura.

    Levanta ``ValueError`` para JSON inválido, raiz não-objeto, tipo
    diferente de ``episode_record`` ou payload ausente/inválido.
    """
    try:
        document = json.loads(record_json)
    except (json.JSONDecodeError, TypeError, UnicodeDecodeError) as exc:
        raise ValueError("Registro de episódio inválido: JSON inválido.") from exc
    if not isinstance(document, dict):
        raise ValueError("Registro de episódio inválido: a raiz deve ser um objeto.")
    if document.get("kind") != "episode_record":
        raise ValueError(
            "Registro de episódio inválido: esperado envelope episode_record."
        )
    payload = document.get("payload")
    if not isinstance(payload, dict):
        raise ValueError("Registro de episódio inválido: payload ausente ou inválido.")
    return redacted_episode_document(document)["payload"]


class EpisodeRecorder:
    # Versão 2 (módulo 16): os eventos são gravados pela visão redigida
    # (metadados em claro, metades de conteúdo não-PUBLIC marcadas). A
    # versão 1 é o formato legado — eventos completos, sem redação — e
    # continua legível: a leitura a trata como restrita (ver
    # :func:`load_episode_record`).
    SCHEMA_VERSION = 2

    def __init__(
        self,
        *,
        phase_id: str,
        phase_version: str,
        seed: int,
        code_version: str,
        episode_id: str | None = None,
    ) -> None:
        if not phase_id or not phase_version or not code_version:
            raise ValueError("Fase, versão da fase e versão do código são obrigatórias.")
        self._metadata = {
            "episode_id": episode_id,
            "phase_id": phase_id,
            "phase_version": phase_version,
            "seed": seed,
            "code_version": code_version,
        }
        self._events: list[dict[str, Any]] = []
        self._observations: list[dict[str, Any]] = []
        self._actions: list[dict[str, Any]] = []
        self._network_traces: list[dict[str, Any]] = []
        self._trajectory: list[dict[str, Any]] = []
        self._outcome: str | None = None
        self._final_tick: int | None = None
        # Módulo 28 (G-1): a assinatura da interface de observação sob a
        # qual o episódio foi vivido — carimbada no envelope em finish()
        # e devolvida em to_dict(). None = episódio sem carimbo (legado ou
        # ainda sem resultado).
        self._interface_signature: str | None = None
        self._initial_individual_state: dict[str, Any] | None = None
        self._final_individual_state: dict[str, Any] | None = None
        self._attached_bus: EventBus | None = None

    def attach(
        self,
        event_bus: EventBus,
        authorization: EvaluatorAuthorization | None = None,
    ) -> None:
        if self._attached_bus is event_bus:
            return
        self.detach()
        self._attached_bus = event_bus
        # Papel de auditoria, declarado explicitamente: a gravação é um
        # arquivo de auditoria, nunca entregue a agentes. Por isso recebe
        # todas as classes — a autorização de leitura da gravação é do
        # operador, não do cérebro. O que muda no módulo 16 é o que é
        # PERSISTIDO: o assinante vê tudo (para auditar), mas
        # ``_record_event`` só guarda a visão redigida — o arquivo pode
        # ser copiado, exportado e renderizado sem carregar o segredo.
        # Módulo 23: a assinatura FULL exige a capability do avaliador —
        # o runner a entrega aqui; sem ela, o attach é recusado.
        event_bus.subscribe(
            "*", self._record_event,
            allowed_access=frozenset(AccessClass),
            authorization=authorization,
        )

    def detach(self) -> None:
        if self._attached_bus is not None:
            self._attached_bus.unsubscribe("*", self._record_event)
            self._attached_bus = None

    def record_observation(
        self,
        *,
        tick: int,
        individual_id: str,
        values: tuple[float, ...],
    ) -> None:
        self._observations.append(
            {"tick": tick, "individual_id": individual_id, "values": list(values)}
        )

    def record_action(
        self,
        *,
        tick: int,
        individual_id: str,
        values: tuple[float, ...],
        decision_id: str | None = None,
        action_id: str | None = None,
        source: str | None = None,
    ) -> None:
        action = {"tick": tick, "individual_id": individual_id, "values": list(values)}
        for key, value in (
            ("decision_id", decision_id),
            ("action_id", action_id),
            ("source", source),
        ):
            if value is not None:
                if not isinstance(value, str) or not value.strip():
                    raise ValueError(f"{key} deve ser texto não vazio ou None.")
                action[key] = value
        self._actions.append(action)

    def record_position(
        self, *, tick: int, individual_id: str, x: float, y: float
    ) -> None:
        if isinstance(tick, bool) or not isinstance(tick, int) or tick < 0:
            raise ValueError("tick da trajetória deve ser inteiro não negativo.")
        if not isinstance(individual_id, str) or not individual_id.strip():
            raise ValueError("individual_id da trajetória não pode ser vazio.")
        if (
            isinstance(x, bool) or not isinstance(x, (int, float)) or not isfinite(x)
            or isinstance(y, bool) or not isinstance(y, (int, float)) or not isfinite(y)
        ):
            raise ValueError("Coordenadas da trajetória devem ser números finitos.")
        self._trajectory.append({
            "tick": tick,
            "individual_id": individual_id,
            "x": float(x),
            "y": float(y),
        })

    def record_network_trace(
        self,
        *,
        tick: int,
        individual_id: str,
        trace: Any,
        decision_id: str | None = None,
    ) -> None:
        if isinstance(tick, bool) or not isinstance(tick, int) or tick < 1:
            raise ValueError("tick do trace deve ser inteiro positivo.")
        if not individual_id:
            raise ValueError("individual_id do trace não pode ser vazio.")
        payload = trace.to_dict() if hasattr(trace, "to_dict") else trace
        if not isinstance(payload, dict):
            raise TypeError("trace deve ser serializável como objeto.")
        record = {
            "tick": tick,
            "individual_id": individual_id,
            "trace": dict(payload),
        }
        if decision_id is not None:
            if not isinstance(decision_id, str) or not decision_id.strip():
                raise ValueError("decision_id deve ser texto não vazio ou None.")
            record["decision_id"] = decision_id
        self._network_traces.append(record)

    def set_metadata(self, key: str, value: Any) -> None:
        if not isinstance(key, str) or not key.strip():
            raise ValueError("Chave de metadata não pode ser vazia.")
        self._metadata[key] = value

    def record_individual_states(
        self,
        *,
        initial: dict[str, Any] | None = None,
        final: dict[str, Any] | None = None,
    ) -> None:
        if initial is not None:
            self._initial_individual_state = dict(initial)
        if final is not None:
            self._final_individual_state = dict(final)

    def finish(
        self, *, outcome: str, final_tick: int,
        interface_signature: str | None = None,
    ) -> None:
        if self._outcome is not None:
            raise RuntimeError("O episódio já foi finalizado.")
        if not outcome:
            raise ValueError("outcome não pode ser vazio.")
        if final_tick < 0:
            raise ValueError("final_tick não pode ser negativo.")
        if interface_signature is not None and (
            not isinstance(interface_signature, str) or not interface_signature.strip()
        ):
            raise ValueError("interface_signature deve ser texto não vazio ou None.")
        self._outcome = outcome
        self._final_tick = final_tick
        # Módulo 28 (G-1): o carimbo da interface vive no envelope — é a
        # prova durável de sob qual interface o episódio foi vivido, e a
        # fonte da coluna interface_signature do repositório.
        self._interface_signature = interface_signature
        self.detach()

    def to_dict(self) -> dict[str, Any]:
        # Redação na escrita (módulo 25, E1 — a mesma da leitura, sem
        # segunda redação): quando o episódio venceu, o último ponto da
        # trajetória e a posição do estado final SÃO B — não viajam no
        # arquivo. O resultado ao vivo (EpisodeResult.trajectory) não passa
        # por aqui: é a trajetória do runner, não a do arquivo. Episódios
        # não vencidos (ou ainda sem resultado) guardam a trajetória
        # integral — o último ponto não é B. A marca "redaction" torna a
        # leitura idempotente (o ponto já removido não é removido outra vez).
        payload: dict[str, Any] = {
            "metadata": dict(self._metadata),
            "events": list(self._events),
            "observations": list(self._observations),
            "actions": list(self._actions),
            "network_traces": list(self._network_traces),
            "trajectory": list(self._trajectory),
            "outcome": self._outcome,
            "final_tick": self._final_tick,
            # Módulo 28 (G-1): carimbo de interface no envelope.
            "interface_signature": self._interface_signature,
            "individual_state": {
                "initial": (
                    dict(self._initial_individual_state)
                    if isinstance(self._initial_individual_state, dict)
                    else self._initial_individual_state
                ),
                "final": (
                    dict(self._final_individual_state)
                    if isinstance(self._final_individual_state, dict)
                    else self._final_individual_state
                ),
            },
        }
        if self._outcome == "success":
            flags = _redact_episode_positions(payload)
            if flags:
                payload["redaction"] = flags
        return payload

    def to_json(self) -> str:
        return encode_document(
            "episode_record",
            self.SCHEMA_VERSION,
            self.to_dict(),
        )

    def _record_event(self, event: WorldEvent) -> None:
        # O envelope é persistido aditivamente. Registros antigos continuam válidos
        # porque consumidores devem tratar os metadados ausentes como legado.
        # Redação na escrita (módulo 16, estendida no 19): só a visão redigida é
        # persistida — envelope e metadados de correlação opacos em claro, cada
        # metade de conteúdo não-PUBLIC substituída pelo marcador
        # {"redacted": True} (mesma política do journal do EventBus, módulos
        # 13/15; a classe que decide é a do CONTEÚDO, não a declarada) e cada
        # identificador que codifica o segredo redigido por valor (módulo 19).
        # Um evento declarado PUBLIC com goal_distance no payload é gravado
        # redigido; um evento declarado MISSION_SECRET com payload PUBLIC
        # continua em claro.
        self._events.append(redacted_event(event).to_dict())
