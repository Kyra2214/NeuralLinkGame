"""Ponto único de decisão de sanitização da memória coletiva (módulo 01).

Antes deste módulo existiam dois sanitizadores com listas diferentes: o do
chat (``WorldKnowledgeMemory._sanitize_collective_payload``) e o da memória
coletiva (``CollectiveMemory._agent_safe_payload``). O módulo 00-01 ampliou
só o primeiro; o segundo continuava a devolver ``goal_distance``/``bearing``/
``destination`` intactos via ``query_for_agent`` (auditoria comparativa,
frentes F4/F5). Ambos agora delegam para :func:`sanitize_for_agent`.

Política (baseada em classificação, não só em denylist)
-------------------------------------------------------
Cada campo é classificado por :func:`classify_field` num
:class:`~neural_link_game.engine.events.AccessClass`:

- ``MISSION_SECRET``: chaves de objetivo/destino/direção/distância/célula e
  qualquer valor com forma espacial (dicionário só de coordenadas, vetor
  numérico, texto livre com coordenadas inequívocas).
- ``RESTRICTED``: dados de execução individual (``state``/``action``/
  ``observation``/``command``/...) — nunca são conhecimento coletivo.
- ``PUBLIC``: chaves do allowlist :data:`PUBLIC_SCALAR_KEYS` com valores
  escalares seguros, e chaves desconhecidas cujos valores tenham forma segura
  (escalar, texto sem coordenadas, dicionário/lista sem conteúdo espacial).
- ``INDIVIDUAL``/``DEBUG`` só aparecem via marcador explícito de classe (abaixo).

Regras de decisão (default-deny para conteúdo sensível):

1. Chave na denylist unificada :data:`PRIVATE_KEYS` (união das duas listas
   antigas + aliases confirmados pela auditoria: ``goal`` escalar,
   ``next_observation``, ``target_location``, ``objective``, ``destino``,
   ``objetivo``, ``alvo``) é removida em qualquer profundidade.
2. Valor com forma espacial é removido mesmo sob chave desconhecida:
   dicionário composto só de componentes de coordenada (``{"x", "y"}``,
   ``{"target_x", "target_y"}``, ``{"dx", "dy"}``,
   ``{"latitude", "longitude"}``/``{"lat", "lon"}``) ou vetor numérico
   (lista de 2+ números) — inclusive coleções só compostas deles. Uma lista
   de um único número não é vetor e sobrevive como escalar (ver
   :func:`_is_numeric_vector`).
3. Texto livre com coordenadas é redigido (ver :func:`_scrub_free_text`).
4. Um dicionário que carregue o marcador ``access_class`` com valor
   ``restricted``/``mission_secret``/``debug`` é descartado inteiro; o
   marcador em si nunca é entregue como conteúdo (é metadado de envelope).
5. Dados sem classificação (registros antigos/legados): aplicam-se as mesmas
   regras 1–4. Chaves do allowlist com escalares seguros sobrevivem por
   garantia; chaves desconhecidas com valores de forma segura também
   sobrevivem — um escalar isolado não codifica coordenada, vetor ou
   observação. Essa é uma divergência deliberada da leitura estrita de
   "manter apenas o allowlist": um allowlist estrito como conjunto de
   permissão quebraria conhecimento público válido já afirmado pelos testes
   existentes (ex.: ``tool``, ``classification``, ``target_id``, ``subject``,
   ``opaque_fact``/``{"value": 42}`` em ``test_collective_chat.py``). O
   allowlist é, portanto, o conjunto de chaves *comprovadamente* públicas
   (garantia de preservação de escalares seguros); o lado de negação é
   dado pela denylist + regras de forma. Ver
   ``audit-notes/musa-comparative-findings-2026-12-08/module-01-collective-sanitization.md``.

O que o sanitizador de texto cobre e o que NÃO cobre
----------------------------------------------------
Cobre (redação para ``"[coordenadas removidas]"``):

- par numérico entre parênteses ou colchetes: ``"(3, 4)"``, ``"[3.0, 0.0]"``;
- par rotulado ``x=3, y=4`` (também ``lon``/``lat``);
- par numérico precedido, a curta distância, por rótulo de destino/objetivo
  (``destino``, ``objetivo``, ``goal``, ``target``, ``alvo``,
  ``destination``, ``objective``, ``chegada``, ``meta``): ``"destino 3, 4"``.

NÃO cobre (limitação documentada, fora do escopo deste módulo):

- coordenadas soletradas por extenso (``"três, quatro"``);
- coordenadas sem delimitadores nem rótulo (``"vá para 3 4"``);
- coordenadas repartidas entre campos distintos ou codificadas em floats de
  um vetor já tratado pelas regras de forma;
- um único número escalar sob chave desconhecida (não é, por si só, uma
  coordenada inequívoca).

Âmbito
------
A política é aplicada em todos os caminhos de entrega a agentes: leitura do
chat coletivo (``WorldKnowledgeMemory``), ``CollectiveMemory.query_for_agent``
e o depósito de experiências (que importa o sanitizador do chat). O acervo de
auditoria (``search()``, ``export_json``/``import_json``) e o caminho de
recompensa (``pending_rewards()``) NÃO são sanitizados neste módulo — ver o
relatório do módulo 01 para a justificativa e a dependência do módulo B.
"""

from __future__ import annotations

import re
from typing import Any

from neural_link_game.engine.events import AccessClass

__all__ = [
    "PUBLIC_SCALAR_KEYS",
    "PRIVATE_KEYS",
    "classify_field",
    "classify_payload",
    "sanitize_for_agent",
]


# Chaves públicas legítimas identificadas no código e nos testes como
# conhecimento coletivo válido. Sob essas chaves, valores escalares seguros
# (texto sem coordenadas, número, booleano, None) sobrevivem garantidos.
# Valores não escalares sob essas chaves passam pelas mesmas regras de forma
# (um vetor numérico sob "lesson", por exemplo, continua sendo removido).
PUBLIC_SCALAR_KEYS = frozenset({
    "lesson", "result", "moved", "count", "event", "outcome", "effect",
    "classification", "evidence", "note", "status", "phase_state", "success",
    "steps", "reason", "source", "target_id", "tool", "subject", "topic",
    "response", "npc_id", "name", "message", "text", "description", "summary",
    "value", "values", "kind", "type", "penalty", "stationary_steps",
    "discovery_tick", "globally_validated", "individual_id", "discovery_id",
    "context_id", "sender_id", "origin", "observation_count", "attempts",
    "interface_signature",
    "duration", "score", "reward", "amount", "generation", "tick",
    "episode_id", "map_id", "message_type", "created_at",
})


# Denylist unificada: união das listas antes duplicadas em
# memory/world_knowledge.py (módulo 00-01) e memory/collective_memory.py,
# acrescida dos aliases confirmados pela auditoria comparativa (F4/F5/F7):
# "goal" escalar, "next_observation", "target_location", "objective",
# "destino", "objetivo", "alvo", e componentes de coordenada "lat"/"lon".
PRIVATE_KEYS = frozenset({
    "state", "observation", "observations", "next_observation", "next_state",
    "action", "actions", "action_vector", "action_values", "command",
    "commands", "move", "movement", "movement_vector", "vector", "vectors",
    "coordinates", "coordinate", "position", "positions", "x", "y", "dx",
    "dy", "latitude", "longitude", "lat", "lon", "lng", "target_x",
    "target_y", "cell", "cells", "area", "previous_cell", "entry_direction",
    "direction", "heading", "velocity", "route", "path", "waypoints",
    "goal", "goal_vector", "goal_position", "goal_direction", "goal_distance",
    "target_position", "target_direction", "target_distance", "target_location",
    "destination", "destination_position", "destination_direction",
    "destination_distance", "waypoint", "objective", "objective_location",
    "objective_position", "objective_direction", "objective_distance",
    "distance_to_goal", "distance_to_target", "bearing", "destino",
    "objetivo", "alvo",
})


# Subconjunto da denylist cujo conteúdo é segredo da missão (B); o restante
# da denylist é dado de execução individual (RESTRICTED).
_MISSION_SECRET_KEYS = frozenset({
    "goal", "goal_vector", "goal_position", "goal_direction", "goal_distance",
    "target_position", "target_direction", "target_distance", "target_location",
    "destination", "destination_position", "destination_direction",
    "destination_distance", "waypoint", "objective", "objective_location",
    "objective_position", "objective_direction", "objective_distance",
    "distance_to_goal", "distance_to_target", "bearing", "destino",
    "objetivo", "alvo", "coordinates", "coordinate", "position", "positions",
    "x", "y", "dx", "dy", "latitude", "longitude", "lat", "lon", "lng",
    "target_x", "target_y", "cell", "cells", "area", "previous_cell",
    "entry_direction", "direction", "heading", "velocity", "route", "path",
    "waypoints",
})


# Alias público do conjunto de chaves que denotam segredo da missão (B).
# Módulo 08: contratos cooperativos recusam rótulos de dimensão que denotem
# segredo; o conjunto vive aqui para não haver uma segunda denylist.
MISSION_SECRET_KEYS = _MISSION_SECRET_KEYS


def label_denotes_secret(label: Any) -> bool:
    """True se um rótulo declarado denota segredo da missão (B).

    O rótulo é quebrado em tokens (separadores não alfanuméricos, ``_`` e
    fronteiras camelCase) e cada token é conferido contra
    :data:`MISSION_SECRET_KEYS`; o rótulo inteiro normalizado também é
    conferido. Um rótulo como ``"goal_direction"`` ou ``"goalDirection"``
    denota segredo; ``"cooperative_signal_0"`` não.
    """
    if not isinstance(label, str):
        return True
    text = label.strip()
    if not text:
        return True
    normalized = text.casefold().replace("-", "_").replace(" ", "_")
    if normalized in MISSION_SECRET_KEYS:
        return True
    # Quebra camelCase antes de tokenizar: "goalDirection" -> "goal_Direction".
    spaced = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", text)
    spaced = re.sub(r"(?<=[A-Z])(?=[A-Z][a-z])", "_", spaced)
    tokens = re.split(r"[^0-9a-z]+", spaced.casefold())
    return any(token in MISSION_SECRET_KEYS for token in tokens if token)


# Componentes de coordenada; um dicionário composto só deles, com um par
# completo de valores numéricos, é uma coordenada.
_COORDINATE_KEYS = frozenset({
    "x", "y", "dx", "dy", "target_x", "target_y",
    "latitude", "longitude", "lat", "lon", "lng",
})
_COORDINATE_PAIRS = (
    frozenset({"x", "y"}),
    frozenset({"target_x", "target_y"}),
    frozenset({"dx", "dy"}),
    frozenset({"latitude", "longitude"}),
    frozenset({"lat", "lon"}),
    frozenset({"lat", "lng"}),
)


_COORDINATE_REDACTION = "[coordenadas removidas]"

_PARENTHESIZED_PAIR_RE = re.compile(
    r"\(\s*-?\d+(?:\.\d+)?\s*,\s*-?\d+(?:\.\d+)?\s*\)"
)
_BRACKETED_PAIR_RE = re.compile(
    r"\[\s*-?\d+(?:\.\d+)?\s*,\s*-?\d+(?:\.\d+)?\s*\]"
)
_LABELLED_XY_RE = re.compile(
    r"(?i)\b(?:x|lon|lng)\s*=\s*-?\d+(?:\.\d+)?\s*[,;]\s*(?:y|lat)\s*=\s*-?\d+(?:\.\d+)?"
)
_LABELLED_PAIR_RE = re.compile(
    r"(?i)\b(destino|objetivo|goal|target|alvo|destination|objective|chegada|meta)\b"
    r"[^0-9\n]{0,32}?(-?\d+(?:\.\d+)?\s*,\s*-?\d+(?:\.\d+)?)"
)

# Ordem de restrição para "a classe mais restritiva" de um valor composto.
_CLASS_RANK = {
    AccessClass.PUBLIC: 0,
    AccessClass.INDIVIDUAL: 1,
    AccessClass.RESTRICTED: 2,
    AccessClass.DEBUG: 3,
    AccessClass.MISSION_SECRET: 4,
}
_RESTRICTED_CLASSES = frozenset({
    AccessClass.RESTRICTED, AccessClass.MISSION_SECRET, AccessClass.DEBUG,
})


def _normalize_key(key: Any) -> str:
    return str(key).strip().casefold().replace("-", "_").replace(" ", "_")


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _is_coordinate_dict(value: Any) -> bool:
    """True se o dicionário for só componentes de coordenada com um par completo."""
    if not isinstance(value, dict) or not value:
        return False
    by_key = {_normalize_key(key): item for key, item in value.items()}
    if not set(by_key).issubset(_COORDINATE_KEYS):
        return False
    return any(
        pair.issubset(by_key) and all(_is_number(by_key[key]) for key in pair)
        for pair in _COORDINATE_PAIRS
    )


def _is_numeric_vector(value: Any) -> bool:
    """True se a lista/tupla for um vetor numérico (2+ números).

    Uma lista de um único número não codifica par de coordenadas nem direção
    e é tratada como escalar (ex.: ``{"items": [1]}`` em testes de cache):
    um número isolado não é, por si só, conteúdo espacial inequívoco.
    """
    return (
        isinstance(value, (list, tuple))
        and len(value) >= 2
        and all(_is_number(item) for item in value)
    )


def _is_sensitive_shape(value: Any) -> bool:
    """True se o valor for, ou for só composto de, forma espacial.

    Cobre dicionário só de coordenadas, vetor numérico e coleções (listas)
    cujos elementos são todos de forma sensível — ex.: lista de vetores ou
    lista de coordenadas. Uma lista vazia ou mista não é forma sensível.
    """
    if isinstance(value, dict):
        return _is_coordinate_dict(value)
    if isinstance(value, (list, tuple)):
        if _is_numeric_vector(value):
            return True
        return len(value) > 0 and all(_is_sensitive_shape(item) for item in value)
    return False


def _contains_coordinate_text(value: str) -> bool:
    return (
        _PARENTHESIZED_PAIR_RE.search(value) is not None
        or _BRACKETED_PAIR_RE.search(value) is not None
        or _LABELLED_XY_RE.search(value) is not None
        or _LABELLED_PAIR_RE.search(value) is not None
    )


def _scrub_free_text(value: str) -> str:
    """Redige pares de coordenadas inequívocos em texto livre.

    Cobre pares entre parênteses/colchetes, pares rotulados ``x=.., y=..`` e
    pares precedidos por rótulo de destino/objetivo. Não cobre coordenadas por
    extenso nem coordenadas sem delimitadores ou rótulo (ver docstring do
    módulo).
    """
    scrubbed = _PARENTHESIZED_PAIR_RE.sub(_COORDINATE_REDACTION, value)
    scrubbed = _BRACKETED_PAIR_RE.sub(_COORDINATE_REDACTION, scrubbed)
    scrubbed = _LABELLED_XY_RE.sub(_COORDINATE_REDACTION, scrubbed)
    scrubbed = _LABELLED_PAIR_RE.sub(
        lambda match: f"{match.group(1)} {_COORDINATE_REDACTION}", scrubbed
    )
    return scrubbed


def _access_marker_class(value: dict[str, Any]) -> AccessClass | None:
    """Classe explícita de um dicionário com marcador ``access_class``."""
    if "access_class" not in value:
        return None
    raw = value["access_class"]
    if isinstance(raw, AccessClass):
        return raw
    if isinstance(raw, str):
        try:
            return AccessClass(raw.strip().casefold())
        except ValueError:
            return None
    return None


def _most_restrictive(*classes: AccessClass) -> AccessClass:
    return max(classes, key=lambda cls: _CLASS_RANK[cls])


def classify_field(key: Any, value: Any) -> AccessClass:
    """Classifica um campo (chave + valor) por AccessClass.

    Chave na denylist, forma espacial no valor ou marcador explícito
    restritivo classificam acima de PUBLIC; escalares seguros e estruturas
    sem conteúdo sensível são PUBLIC.
    """
    normalized = _normalize_key(key)
    if normalized in PRIVATE_KEYS:
        if normalized in _MISSION_SECRET_KEYS:
            return AccessClass.MISSION_SECRET
        return AccessClass.RESTRICTED
    if isinstance(value, dict):
        marker = _access_marker_class(value)
        if marker is not None:
            return marker
        if _is_coordinate_dict(value):
            return AccessClass.MISSION_SECRET
        return classify_payload(value)
    if isinstance(value, (list, tuple)):
        if _is_sensitive_shape(value):
            return AccessClass.MISSION_SECRET
        return classify_payload(value)
    if isinstance(value, str):
        return (
            AccessClass.MISSION_SECRET
            if _contains_coordinate_text(value)
            else AccessClass.PUBLIC
        )
    return AccessClass.PUBLIC


def classify_payload(value: Any) -> AccessClass:
    """Classe mais restritiva encontrada num valor (dicionário, lista ou escalar)."""
    if isinstance(value, dict):
        marker = _access_marker_class(value)
        classes = [marker] if marker is not None else []
        classes.extend(
            classify_field(key, item)
            for key, item in value.items()
            if _normalize_key(key) != "access_class"
        )
        return _most_restrictive(*classes) if classes else AccessClass.PUBLIC
    if isinstance(value, (list, tuple)):
        if _is_sensitive_shape(value):
            return AccessClass.MISSION_SECRET
        classes = [classify_payload(item) for item in value]
        return _most_restrictive(*classes) if classes else AccessClass.PUBLIC
    if isinstance(value, str):
        return (
            AccessClass.MISSION_SECRET
            if _contains_coordinate_text(value)
            else AccessClass.PUBLIC
        )
    return AccessClass.PUBLIC


def sanitize_for_agent(value: Any) -> Any:
    """Ponto único de sanitização de payloads coletivos antes da entrega a um agente.

    Remove recursivamente chaves da denylist, dicionários só de coordenadas e
    vetores numéricos sob qualquer chave, descarta subárvores com marcador de
    classe restrita e redige coordenadas inequívocas em texto livre. Preserva
    escalares seguros (inclusive contagens numéricas) e estruturas sem conteúdo
    sensível. A mesma função serve ao chat coletivo, à memória coletiva
    (``query_for_agent``) e ao depósito de experiências.
    """
    if isinstance(value, dict):
        if _access_marker_class(value) in _RESTRICTED_CLASSES:
            return {}
        result: dict[str, Any] = {}
        for key, item in value.items():
            normalized = _normalize_key(key)
            if normalized == "access_class":
                continue
            if normalized in PRIVATE_KEYS:
                continue
            if isinstance(item, dict) and _access_marker_class(item) in _RESTRICTED_CLASSES:
                continue
            if _is_sensitive_shape(item):
                continue
            result[str(key)] = sanitize_for_agent(item)
        return result
    if isinstance(value, list):
        if _is_numeric_vector(value):
            return []
        return [sanitize_for_agent(item) for item in value]
    if isinstance(value, tuple):
        if _is_numeric_vector(value):
            return []
        return [sanitize_for_agent(item) for item in value]
    if isinstance(value, str):
        return _scrub_free_text(value)
    return value
