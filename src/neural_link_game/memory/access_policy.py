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
4. Um dicionário que carregue o marcador ``access_class`` é decidido por
   :func:`is_deliverable` (módulo 09): ``restricted``/``mission_secret``/
   ``debug`` nunca são entregues a um agente e o dicionário é descartado
   inteiro; ``individual`` só é entregue ao próprio indivíduo — o
   sanitizador recebe o contexto de entrega (``recipient_id``/``owner_id``)
   e, sem prova de propriedade, bloqueia; ``public`` entrega o conteúdo
   (o marcador em si nunca é entregue como conteúdo: é metadado de envelope).
5. Um marcador ``access_class`` presente mas inválido — erro de digitação
   (``"misson_secret"``), tipo não textual, ou classe futura não reconhecida
   (``"top_secret_2077"``) — nunca é tratado como "sem marcador": o
   dicionário que o carrega é descartado inteiro (fail-closed) e
   :func:`classify_field`/:func:`classify_payload` devolvem
   ``MISSION_SECRET`` para ele, nunca ``PUBLIC``.
7. Valores "x:y" sob chaves de identidade espacial (módulo 11): quando a
   chave normalizada denota identidade espacial — ``block_id``, ``cell_id``,
   ``tile_id``, ``block``, ``tile``, ``cell_key``, ``block_key`` (as chaves
   ``cell``/``coordinates``/``coordinate``/``position`` já estão na
   denylist e caem pela regra 1) — e o valor é uma string no formato
   inteiro:inteiro, o campo é removido e classificado como
   ``MISSION_SECRET``. O sanitizador não sabe se a coordenada é secreta ou
   pública, então remove sempre: um ``block_id`` de célula pública também
   é removido (decisão documentada no relatório do módulo 11). Um valor
   não coordenado sob essas chaves (``"abc"``) sobrevive: não é coordenada.
   A regra vale só sob a chave/estrutura que denota espaço: um par
   "inteiro:inteiro" em texto livre genérico NÃO é redigido — horários
   como "12:30" passam intactos (ver :func:`_scrub_free_text`).
8. Chave ``knowledge_key`` com coordenadas (módulo 11): chaves de
   dicionário não passam pela redação de texto, mas um valor
   ``"spatial-cell:<mapa>:<camada>:<x>:<y>"`` (e variantes) codifica a
   célula no próprio identificador. Decisão: o campo é descartado
   inteiro (não redigido — o identificador sem a coordenada não
   identifica nada) e classificado como ``MISSION_SECRET``. Outras
   chaves de conhecimento (``"discovery:..."``, ``"transition:..."``)
   sobrevivem: são identificadores opacos, não coordenadas.
9. Identificadores de payload (módulo 20, estendido no 21): chaves cujo valor é a
   identidade (ou o tipo) de uma entidade/zona do mundo —
   ``entity_id``, ``zone_id``, ``target_id``, ``actor_id``,
   ``actor_entity_id``, ``target_entity_id``, ``agent_id``,
   ``individual_id``, ``item_id``, ``key_id``, ``entity_type``,
   ``zone_kind`` — são classificadas POR VALOR
   (:func:`classify_identifier`, módulo 19), como os identificadores
   do envelope: ``"door-1"`` é público, ``"goal"`` é segredo,
   ``"137:211"`` é segredo. O valor é uma REFERÊNCIA que se resolve
   no mundo (``world.get_entity``) até uma posição — por isso um
   ``zone_id: "goal"`` no payload não pode continuar PUBLIC enquanto
   o mesmo valor no envelope é MISSION_SECRET. Não entram aqui
   ``objective_id`` (rótulo da definição da fase, não referência ao
   mundo) nem rótulos de escopo (``episode_id``/``experiment_id``/
   ``map_id``/``context_id``): esses identificam corridas, mapas ou
   registros, não entidades. Um escalar secreto sob chave que NÃO é
   de identidade continua PUBLIC (mesma limitação documentada do
   módulo 01 para escalares isolados sob chaves desconhecidas).
   Módulo 21: ``discovery_id`` ENTRA nas chaves de identidade — a
   mesma string ``"spatial-cell:<mapa>:<camada>:<x>:<y>"`` não pode
   ser MISSION_SECRET no envelope e PUBLIC no payload (frente B1 da
   auditoria de consolidação). O identificador espacial de uma célula
   pública continua existindo — mas fora do bus: o produtor validado
   (``report_discovery``) emite no bus uma referência opaca
   (``cell-discovery:<digest>``) + o ``discovery_kind``; a identidade
   espacial completa vive só nas memórias (individual/coletiva), onde
   já era classificada como segredo (regra 8). Um ``discovery_id``
   opaco (``"door-opened:porta-1"``, ``"phase-solution:..."``)
   continua PUBLIC por valor.
10. Pares repartidos entre campos irmãos (módulo 21, frente B2): dois
    campos numéricos irmãos cujas chaves denotam, juntas, uma
    coordenada — pares com o mesmo prefixo e sufixos ``_x``/``_y``
    (``avg_x``/``avg_y``, ``mean_x``/``mean_y``, ...), ou os pares
    exatos (``u``, ``v``) e (``col``, ``row``) — classificam o
    dicionário como MISSION_SECRET e são removidos juntos pelo
    sanitizador. Cada campo isolado é um escalar "seguro" pelas
    regras do módulo 01; juntos, são as coordenadas de B. A lista de
    prefixos/pares é deliberadamente estreita: chaves arbitrárias
    (``{"a": 137, "b": 211}``) continuam indetectáveis sem declaração
    semântica dos campos — ver o relatório do módulo 21.
11. Texto livre e identificadores (módulo 21, frentes B2d/B4): um
    token ``spatial-cell:...`` é inconfundível com horário e é
    redigido em qualquer texto livre; um par ``"inteiro:inteiro"``
    em texto livre é redigido quando NÃO pode ser um horário
    (hora 0–23, minuto 0–59 — ``"12:30"`` e ``"14:00"`` sobrevivem,
    ``"137:211"`` e ``"7:200"`` não); em identificadores (envelope,
    provenance), pares separados por ``/`` ou ``-`` (``"maps/137/211"``,
    ``"sector-137-211"``) e pares nus (``"137 211"``) também são
    segredo — ali não há contexto de prosa, e datas (``"2026-12-08"``)
    são excluídas pelas guardas de cadeia.
6. Dados sem classificação (registros antigos/legados): aplicam-se as mesmas
   regras 1–5 e 7–9. Chaves do allowlist com escalares seguros sobrevivem por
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

Semântica do descarte de um dicionário marcado (regras 4–5): o dicionário
é sanitizado para ``{}``; quando ele é o valor de um campo de outro
dicionário, o campo é removido por inteiro; quando é elemento de uma
lista, vira ``{}`` no lugar (a forma da lista é preservada). O marcador
``access_class`` nunca sobrevive na saída, seja qual for a classe.

O que o sanitizador de texto cobre e o que NÃO cobre
----------------------------------------------------
Cobre (redação para ``"[coordenadas removidas]"``):

- par numérico entre parênteses ou colchetes: ``"(3, 4)"``, ``"[3.0, 0.0]"``;
- par rotulado ``x=3, y=4`` (também ``lon``/``lat``);
- par numérico precedido, a curta distância, por rótulo de destino/objetivo
  (``destino``, ``objetivo``, ``goal``, ``target``, ``alvo``,
  ``destination``, ``objective``, ``chegada``, ``meta``): ``"destino 3, 4"``;
- token ``spatial-cell:...`` em qualquer posição (módulo 21: a forma é
  inconfundível com horário, data ou prosa);
- par ``"inteiro:inteiro"`` que não pode ser um horário (módulo 21:
  hora 0–23 e minuto 0–59 — ``"137:211"`` e ``"7:200"`` são redigidos,
  ``"12:30"`` e ``"14:00"`` sobrevivem).

NÃO cobre (limitação documentada, fora do escopo deste módulo):

- coordenadas soletradas por extenso (``"três, quatro"``);
- coordenadas sem delimitadores nem rótulo (``"vá para 3 4"``);
- coordenadas repartidas entre campos distintos sob chaves arbitrárias
  (cobertas só para os pares nomeados da regra 10) ou codificadas em
  floats de um vetor já tratado pelas regras de forma;
- um único número escalar sob chave desconhecida (não é, por si só, uma
  coordenada inequívoca);
- pares "inteiro:inteiro" em texto livre que podem ser horários
  (módulo 21: a desambiguação é por faixa — hora ≤ 23, minuto ≤ 59).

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
    "classify_identifier",
    "event_name_carries_coordinates",
    "is_deliverable",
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

# Chaves que denotam identidade espacial (módulo 11) e ainda não estão na
# denylist — "cell"/"coordinates"/"coordinate"/"position" já são removidas
# pela regra 1 qualquer que seja o valor. Sob uma destas chaves, uma string
# "inteiro:inteiro" é uma coordenada e o campo é removido (regra 7). A lista
# é a mesma usada pela extração de coordenadas do filtro de herança em
# engine/episode.py (lá com "cell"/"area"/"coordinates" incluídos, porque o
# filtro lê representações, não remove campos).
_SPATIAL_ID_KEYS = frozenset({
    "block_id", "cell_id", "tile_id", "block", "tile", "cell_key", "block_key",
})


# Chaves cujo valor é a identidade (ou o tipo) de uma entidade/zona do
# mundo (módulo 20, regra 9): o valor é uma REFERÊNCIA que se resolve no
# mundo (``World.get_entity``) até uma posição. O campo é classificado POR
# VALOR (:func:`classify_identifier`, módulo 19): um valor opaco
# (``"door-1"``, ``"agent-1"``) é PUBLIC; um valor que denota o segredo
# (``"goal"``) ou codifica coordenadas (``"137:211"``,
# ``"spatial-cell:...:137:211"``) é MISSION_SECRET. É o fecho do
# follow-up do módulo 19 (identificadores de payload): o mesmo valor
# não pode ser MISSION_SECRET no envelope (``target_id``) e PUBLIC no
# payload (``zone_id``). Não entram aqui ``discovery_id`` (identidade
# pública espacial por desenho, módulo 16), ``objective_id`` (rótulo da
# definição da fase) nem rótulos de escopo (``episode_id``,
# ``experiment_id``, ``map_id``, ``context_id``): esses não referenciam
# entidades do mundo.
_IDENTITY_KEYS = frozenset({
    "entity_id", "zone_id", "target_id", "actor_id", "actor_entity_id",
    "target_entity_id", "agent_id", "individual_id", "item_id", "key_id",
    "entity_type", "zone_kind",
    # Módulo 21: "discovery_id" é classificado POR VALOR, como os
    # identificadores do envelope — a mesma string "spatial-cell:..."
    # não pode ser MISSION_SECRET no envelope e PUBLIC no payload
    # (frente B1). Valores opacos ("door-opened:porta-1",
    # "phase-solution:...") continuam PUBLIC por valor.
    "discovery_id",
})


def _parse_spatial_cell_key(text: str) -> tuple[int, int] | None:
    """Coordenada de uma chave "spatial-cell:..." ou None.

    Mesma semântica do parser de ``engine/episode.py`` (os dois precisam
    concordar: o filtro de herança e o sanitizador leem o mesmo formato):
    procura o segmento "spatial-cell" e lê os dois últimos segmentos como
    inteiros — cobre "spatial-cell:7:200",
    "spatial-cell:<mapa>:<camada>:7:200" e a forma embutida
    ("discovery:<fase>:spatial-cell:7:200").
    """
    parts = [part.strip() for part in text.split(":")]
    for index, part in enumerate(parts):
        if part.casefold() != "spatial-cell":
            continue
        if len(parts) - index < 3:
            return None
        x_text, y_text = parts[-2], parts[-1]
        if x_text.lstrip("+-").isdigit() and y_text.lstrip("+-").isdigit():
            return (int(x_text), int(y_text))
        return None
    return None


def _parse_colon_pair(text: str) -> tuple[int, int] | None:
    """Coordenada de uma string "inteiro:inteiro" (ou chave spatial-cell) ou None."""
    cleaned = text.strip()
    spatial = _parse_spatial_cell_key(cleaned)
    if spatial is not None:
        return spatial
    parts = [part.strip() for part in cleaned.split(":")]
    if len(parts) != 2:
        return None
    if parts[0].lstrip("+-").isdigit() and parts[1].lstrip("+-").isdigit():
        return (int(parts[0]), int(parts[1]))
    return None


# Módulo 21 — detecção de coordenadas em texto livre e identificadores.
#
# Um token "spatial-cell:..." é inconfundível com horário, data ou prosa:
# é sempre uma coordenada, em qualquer contexto. Um par "inteiro:inteiro"
# em texto livre é ambíguo com horário — a desambiguação é por faixa:
# um horário tem hora 0–23 e minuto 0–59; "137:211" e "7:200" não podem
# ser horários; "12:30" e "14:00" podem, e sobrevivem em texto livre.
# Em identificadores (sem prosa) não há exceção de horário: o par é
# coordenada, e pares separados por "/" ou "-" e pares nus também são
# ("maps/137/211", "sector-137-211", "137 211") — com guardas de cadeia
# para não confundir datas ("2026-12-08") nem frações ("1/2/3").
_SPATIAL_CELL_TOKEN_RE = re.compile(
    r"spatial-cell(?::[^\s,;\)\]\}]+)+", re.IGNORECASE
)
_COLON_PAIR_RE = re.compile(r"(?<!\d)(\d+)\s*:\s*(\d+)(?!\d)")
_DOT_PAIR_RE = re.compile(r"(?<!\d)\d+\.\d+(?!\d)")
_SLASH_PAIR_RE = re.compile(r"(?<!\d)(\d+)\s*/\s*(\d+)(?!\d)")
_DASH_PAIR_RE = re.compile(r"(?<!\d)(\d+)\s*-\s*(\d+)(?!\d)")
_BARE_PAIR_RE = re.compile(r"(?<![\dA-Za-z])(\d+)\s+(\d+)(?![\dA-Za-z])")


def _is_clock_time(first: int, second: int) -> bool:
    """True se o par pode ser um horário (hora 0–23, minuto 0–59)."""
    return 0 <= first <= 23 and 0 <= second <= 59


def _contains_non_clock_colon_pair(text: str) -> bool:
    """True se o texto tem um par "inteiro:inteiro" que não é horário."""
    for match in _COLON_PAIR_RE.finditer(text):
        if not _is_clock_time(int(match.group(1)), int(match.group(2))):
            return True
    return False


def _scrub_colon_pairs(text: str) -> str:
    """Redige pares "inteiro:inteiro" não-horário em texto livre."""

    def _replace(match: re.Match[str]) -> str:
        if _is_clock_time(int(match.group(1)), int(match.group(2))):
            return match.group(0)
        return _COORDINATE_REDACTION

    return _COLON_PAIR_RE.sub(_replace, text)


def _parse_separated_pair(text: str) -> tuple[int, int] | None:
    """Coordenada de um par separado por "/", "-" ou espaço, ou None.

    Só para identificadores (provenance, envelope): ali não há prosa,
    então um par nu é coordenada. Cadeias mais longas não casam: uma
    data ("2026-12-08") tem três grupos ligados por "-" e uma fração
    ("1/2/3") tem três grupos ligados por "/" — em ambos os casos cada
    par candidato pertence a uma cadeia maior e é descartado.
    """
    for pattern, separator in ((_SLASH_PAIR_RE, "/"), (_DASH_PAIR_RE, "-")):
        for match in pattern.finditer(text):
            before = text[: match.start()]
            after = text[match.end():]
            if re.search(rf"\d{re.escape(separator)}$", before):
                continue
            if re.match(rf"{re.escape(separator)}\d", after):
                continue
            return (int(match.group(1)), int(match.group(2)))
    bare = _BARE_PAIR_RE.search(text.strip())
    if bare is not None and text.strip() == bare.group(0):
        return (int(bare.group(1)), int(bare.group(2)))
    return None


def event_name_carries_coordinates(name: str) -> bool:
    """True se um nome de evento codifica coordenadas (módulo 21, B3).

    Nomes de evento não têm contexto de prosa nem de horário: qualquer
    par "inteiro:inteiro", token "spatial-cell:...", par entre
    parênteses/colchetes, par rotulado ``x=.., y=..`` ou dois segmentos
    numéricos seguidos separados por ponto (``"cell.137.211.entered"``)
    é coordenada. Nomes legítimos do sistema não usam essas formas.
    """
    if not isinstance(name, str):
        return False
    if _SPATIAL_CELL_TOKEN_RE.search(name) is not None:
        return True
    if _COLON_PAIR_RE.search(name) is not None:
        return True
    if _DOT_PAIR_RE.search(name) is not None:
        return True
    return _contains_coordinate_text(name)


# Pares repartidos entre campos irmãos (módulo 21, regra 10 / frente B2):
# dois campos numéricos irmãos cujas chaves denotam, juntas, uma
# coordenada. Prefixos de agregado/centro com sufixos "_x"/"_y" e os
# pares exatos ("u", "v") e ("col", "row"). Lista deliberadamente
# estreita — chaves arbitrárias continuam indetectáveis sem declaração
# semântica (ver o relatório do módulo 21).
_SPLIT_COORDINATE_PREFIXES = frozenset({
    "avg", "average", "mean", "center", "centre", "centroid", "mid",
    "median",
})
_SPLIT_COORDINATE_EXACT_PAIRS = (
    frozenset({"u", "v"}),
    frozenset({"col", "row"}),
    frozenset({"column", "row"}),
)


def _split_coordinate_keys(value: dict[str, Any]) -> frozenset[str]:
    """Chaves de um dicionário que formam pares repartidos de coordenada.

    Devolve o conjunto das chaves envolvidas (vazio quando não há par):
    cada par contribui com as suas duas chaves, para que o sanitizador
    remova as duas juntas — uma metade sozinha não é coordenada, mas
    também não é conhecimento que se preserve sem a outra.
    """
    numeric = {
        _normalize_key(key)
        for key, item in value.items()
        if _is_number(item)
    }
    involved: set[str] = set()
    for pair in _SPLIT_COORDINATE_EXACT_PAIRS:
        if pair.issubset(numeric):
            involved.update(pair)
    by_suffix: dict[str, set[str]] = {}
    for key in numeric:
        if key.endswith("_x") or key.endswith("_y"):
            by_suffix.setdefault(key[:-2], set()).add(key[-1])
    for prefix, suffixes in by_suffix.items():
        if prefix in _SPLIT_COORDINATE_PREFIXES and suffixes == {"x", "y"}:
            involved.update({f"{prefix}_x", f"{prefix}_y"})
    return frozenset(involved)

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


# Sentinela devolvida por :func:`_access_marker_class` quando o dicionário
# carrega um marcador ``access_class`` presente mas inválido (erro de
# digitação, tipo não textual ou classe desconhecida). É distinta de ``None``
# ("sem marcador") de propósito: um marcador inválido nunca pode ser tratado
# como ausência de classificação (módulo 09, falha fechada).
_INVALID_ACCESS_MARKER = object()


def is_deliverable(
    access_class: AccessClass,
    *,
    owner_id: str | None = None,
    recipient_id: str | None = None,
) -> bool:
    """Decisão única de entrega por classe + dono (módulo 09).

    É a mesma regra usada pelo sanitizador (:func:`sanitize_for_agent`) e
    pelos caminhos de leitura do chat (``WorldKnowledgeMemory``), para não
    haver duas lógicas divergentes de "quem pode ver o quê":

    - ``PUBLIC``: entregável a qualquer destinatário.
    - ``INDIVIDUAL``: entregável só ao próprio indivíduo — ``owner_id`` e
      ``recipient_id`` precisam ser ambos conhecidos e iguais. Sem prova de
      propriedade (qualquer um dos dois ausente, ou diferentes), NÃO é
      entregável: o padrão é bloquear.
    - ``RESTRICTED``/``MISSION_SECRET``/``DEBUG``: nunca entregáveis a um
      agente por este caminho.
    """
    if access_class is AccessClass.PUBLIC:
        return True
    if access_class is AccessClass.INDIVIDUAL:
        return (
            owner_id is not None
            and recipient_id is not None
            and owner_id == recipient_id
        )
    return False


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
        # Módulo 21: token spatial-cell (inconfundível) e par
        # "inteiro:inteiro" não-horário em qualquer texto livre.
        or _SPATIAL_CELL_TOKEN_RE.search(value) is not None
        or _contains_non_clock_colon_pair(value)
    )


def _scrub_free_text(value: str) -> str:
    """Redige pares de coordenadas inequívocos em texto livre.

    Cobre pares entre parênteses/colchetes, pares rotulados ``x=.., y=..``,
    pares precedidos por rótulo de destino/objetivo, tokens
    ``spatial-cell:...`` e pares ``"inteiro:inteiro"`` que não podem ser
    horários (módulo 21). Horários (``"12:30"``, ``"14:00"``) sobrevivem;
    coordenadas por extenso e sem delimitadores nem rótulo continuam fora
    do escopo (ver docstring do módulo).
    """
    scrubbed = _PARENTHESIZED_PAIR_RE.sub(_COORDINATE_REDACTION, value)
    scrubbed = _BRACKETED_PAIR_RE.sub(_COORDINATE_REDACTION, scrubbed)
    scrubbed = _LABELLED_XY_RE.sub(_COORDINATE_REDACTION, scrubbed)
    scrubbed = _LABELLED_PAIR_RE.sub(
        lambda match: f"{match.group(1)} {_COORDINATE_REDACTION}", scrubbed
    )
    scrubbed = _SPATIAL_CELL_TOKEN_RE.sub(_COORDINATE_REDACTION, scrubbed)
    scrubbed = _scrub_colon_pairs(scrubbed)
    return scrubbed


def _access_marker_class(value: dict[str, Any]) -> Any:
    """Classe explícita de um dicionário com marcador ``access_class``.

    Devolve ``None`` quando não há marcador, a classe quando o marcador é
    válido, e :data:`_INVALID_ACCESS_MARKER` quando há marcador mas o valor
    não corresponde a nenhuma classe conhecida — erro de digitação
    (``"misson_secret"``), tipo não textual ou classe futura não
    reconhecida. Um marcador inválido nunca é tratado como "sem marcador".
    A chave do marcador é comparada normalizada (``Access_Class`` vale).
    """
    for key, raw in value.items():
        if _normalize_key(key) != "access_class":
            continue
        if isinstance(raw, AccessClass):
            return raw
        if isinstance(raw, str):
            try:
                return AccessClass(raw.strip().casefold())
            except ValueError:
                return _INVALID_ACCESS_MARKER
        return _INVALID_ACCESS_MARKER
    return None


def _marker_deliverable(
    value: dict[str, Any],
    *,
    owner_id: str | None,
    recipient_id: str | None,
) -> bool:
    """True se um dicionário marcado pode ser entregue neste contexto.

    Sem marcador, ou com marcador ``PUBLIC``, é entregável. Marcador
    inválido nunca é entregável; ``INDIVIDUAL`` só com prova de propriedade
    (:func:`is_deliverable`); demais classes restritas, nunca.
    """
    marker = _access_marker_class(value)
    if marker is _INVALID_ACCESS_MARKER:
        return False
    if marker is None:
        return True
    return is_deliverable(marker, owner_id=owner_id, recipient_id=recipient_id)


def _most_restrictive(*classes: AccessClass) -> AccessClass:
    return max(classes, key=lambda cls: _CLASS_RANK[cls])


def _identifier_value_is_secret(value: Any) -> bool:
    """True se um valor de identificador denota ou codifica o segredo (módulo 20).

    Texto é classificado por valor (:func:`classify_identifier`, módulo
    19); lista/tupla é secreta quando algum item é; dicionário é secreto
    quando seu conteúdo não é PUBLIC (coordenadas, marcador restrito).
    Escalar não-texto (número, booleano, ``None``) nunca é segredo por si só.
    """
    if isinstance(value, str):
        return classify_identifier(value) is AccessClass.MISSION_SECRET
    if isinstance(value, (list, tuple)):
        return any(_identifier_value_is_secret(item) for item in value)
    if isinstance(value, dict):
        return classify_payload(value) is not AccessClass.PUBLIC
    return False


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
    if normalized in _IDENTITY_KEYS:
        # Módulo 20 (regra 9): o valor é uma referência a entidade/zona
        # — classifica por valor, como os identificadores do envelope
        # (módulo 19). Dicionário ou escalar não-texto cai nas regras
        # gerais abaixo (coordenadas → MISSION_SECRET; escalar → PUBLIC).
        if isinstance(value, str):
            return classify_identifier(value)
        if isinstance(value, (list, tuple)):
            if _identifier_value_is_secret(value):
                return AccessClass.MISSION_SECRET
            return classify_payload(value)
    if isinstance(value, str):
        # Módulo 11: valor "x:y" sob chave de identidade espacial, ou
        # chave de conhecimento com coordenadas, é a célula em si.
        if normalized in _SPATIAL_ID_KEYS and _parse_colon_pair(value) is not None:
            return AccessClass.MISSION_SECRET
        if normalized == "knowledge_key" and _parse_spatial_cell_key(value) is not None:
            return AccessClass.MISSION_SECRET
    if isinstance(value, dict):
        marker = _access_marker_class(value)
        if marker is _INVALID_ACCESS_MARKER:
            # Marcador inválido: falha fechada — a classe mais restritiva,
            # nunca PUBLIC (módulo 09).
            return AccessClass.MISSION_SECRET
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
    """Classe mais restritiva encontrada num valor (dicionário, lista ou escalar).

    Um marcador ``access_class`` inválido classifica o valor como
    ``MISSION_SECRET`` (falha fechada, módulo 09), nunca como ``PUBLIC``.
    """
    if isinstance(value, dict):
        marker = _access_marker_class(value)
        if marker is _INVALID_ACCESS_MARKER:
            return AccessClass.MISSION_SECRET
        # Módulo 21 (regra 10): pares repartidos entre campos irmãos
        # (avg_x/avg_y, u/v, ...) são, juntos, a coordenada de B.
        if _split_coordinate_keys(value):
            return AccessClass.MISSION_SECRET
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


def classify_identifier(value: Any) -> AccessClass:
    """Classifica o VALOR de um identificador de envelope (módulo 19).

    Um identificador é PUBLIC somente quando é opaco — um rótulo que
    permite correlacionar e auditar eventos sem codificar conteúdo: um
    identificador que codifica a posição (par de coordenadas em qualquer
    forma — ``"137:211"``, ``"spatial-cell:<mapa>:<camada>:137:211"``,
    ``"(137, 211)"``, ``"x=137, y=211"``) ou que denota o segredo da
    missão (rótulo com token de :data:`MISSION_SECRET_KEYS` — ``"goal"``,
    ``"GoalVectorSensor"``, ``"cell-7"``) é ``MISSION_SECRET`` e não viaja
    em visões não autorizadas. A classificação é por VALOR, não por
    campo: o campo ``target_id`` com ``"door-1"`` é público, com
    ``"cell:137:211"`` é segredo — o campo em si não decide nada.

    Regras (reuso, sem segunda denylist):

    - ``None`` (ausente) é PUBLIC;
    - texto com par ``"inteiro:inteiro"`` ou chave ``spatial-cell`` é
      segredo (mesmos parsers do módulo 11, :func:`_parse_colon_pair`);
    - texto com coordenadas inequívocas é segredo (mesma varredura de
      :func:`_contains_coordinate_text`, módulo 01);
    - texto cujo rótulo denota segredo é segredo
      (:func:`label_denotes_secret`, módulo 08 — quebra em tokens e
      confere contra :data:`MISSION_SECRET_KEYS`);
    - qualquer outro valor é classificado como conteúdo
      (:func:`classify_payload`): um número isolado é PUBLIC, um
      dicionário/lista é classificado pelo que contém (falha fechada
      para formas espaciais).

    O sanitizador não sabe dizer se uma coordenada é a célula de B ou
    uma célula pública — por isso remove sempre, como o módulo 11 já
    fazia para ``block_id``: um identificador que codifica *qualquer*
    coordenada é tratado como segredo em visões não autorizadas.
    """
    if value is None:
        return AccessClass.PUBLIC
    if isinstance(value, str):
        if _parse_colon_pair(value) is not None:
            return AccessClass.MISSION_SECRET
        if _contains_coordinate_text(value):
            return AccessClass.MISSION_SECRET
        # Módulo 21 (B4): pares separados por "/" ou "-" e pares nus
        # ("maps/137/211", "sector-137-211", "137 211") — em
        # identificador não há contexto de prosa; datas e frações são
        # excluídas pelas guardas de cadeia de _parse_separated_pair.
        if _parse_separated_pair(value) is not None:
            return AccessClass.MISSION_SECRET
        if label_denotes_secret(value):
            return AccessClass.MISSION_SECRET
        return AccessClass.PUBLIC
    return classify_payload(value)


def sanitize_for_agent(
    value: Any,
    *,
    recipient_id: str | None = None,
    owner_id: str | None = None,
) -> Any:
    """Ponto único de sanitização de payloads coletivos antes da entrega a um agente.

    Remove recursivamente chaves da denylist, dicionários só de coordenadas e
    vetores numéricos sob qualquer chave, descarta subárvores com marcador de
    classe restrita ou inválido e redige coordenadas inequívocas em texto
    livre. Preserva escalares seguros (inclusive contagens numéricas) e
    estruturas sem conteúdo sensível. A mesma função serve ao chat coletivo,
    à memória coletiva (``query_for_agent``) e ao depósito de experiências.

    Contexto de entrega (módulo 09): ``recipient_id`` é quem vai receber o
    conteúdo e ``owner_id`` é o indivíduo a quem pertence o conteúdo marcado
    ``INDIVIDUAL``. Conteúdo ``INDIVIDUAL`` só é entregue quando os dois
    são conhecidos e iguais (:func:`is_deliverable`); sem contexto — o
    padrão — ele é bloqueado, assim como qualquer marcador inválido. Os
    chamadores que conhecem o destinatário (leitura do chat, validação de
    publicação) passam o contexto; os demais ficam no comportamento seguro.
    """
    if isinstance(value, dict):
        if not _marker_deliverable(value, owner_id=owner_id, recipient_id=recipient_id):
            return {}
        # Módulo 21 (regra 10): pares repartidos de coordenada entre
        # campos irmãos são removidos juntos — uma metade sozinha não é
        # coordenada, mas também não é conhecimento que se preserve sem
        # a outra.
        split_keys = _split_coordinate_keys(value)
        result: dict[str, Any] = {}
        for key, item in value.items():
            normalized = _normalize_key(key)
            if normalized == "access_class":
                continue
            if normalized in split_keys:
                continue
            if normalized in PRIVATE_KEYS:
                continue
            # Módulo 20 (regra 9): identificador de payload cujo valor
            # denota o segredo ou codifica coordenadas — o campo é
            # removido inteiro (o identificador sem o valor não identifica
            # nada). Valores opacos (``"door-1"``) sobrevivem: a decisão
            # é por valor, como no envelope (módulo 19).
            if normalized in _IDENTITY_KEYS and _identifier_value_is_secret(item):
                continue
            # Módulo 11: valor "x:y" sob chave de identidade espacial é
            # uma coordenada — o campo é removido (o sanitizador não sabe
            # se a célula é secreta ou pública). Idem para uma chave de
            # conhecimento com coordenadas (o campo é descartado inteiro,
            # não redigido). Valores não coordenados sob essas chaves
            # sobrevivem; horários em texto livre não são tocados.
            if normalized in _SPATIAL_ID_KEYS and isinstance(item, str):
                if _parse_colon_pair(item) is not None:
                    continue
            if normalized == "knowledge_key" and isinstance(item, str):
                if _parse_spatial_cell_key(item) is not None:
                    continue
            if isinstance(item, dict) and not _marker_deliverable(
                item, owner_id=owner_id, recipient_id=recipient_id
            ):
                continue
            if _is_sensitive_shape(item):
                continue
            if normalized == "consequence" and isinstance(item, dict):
                # Módulo 26 (E2): a consequência de uma descoberta diz O QUE
                # aconteceu, não QUANDO no episódio do relator. O tick é
                # granularidade temporal do avaliador: combinado com o mapa
                # herdado, alimenta a correlação temporal da vitória (E3)
                # sem ensinar estratégia nenhuma. A visão segura do agente
                # mantém o rótulo do resultado (p.ex. phase_state "won") e
                # remove o instante — em qualquer consequência, não só na
                # de fase-solution. A recursão abaixo alcança também a
                # consequência aninhada em "metadata".
                item = {
                    key: value for key, value in item.items()
                    if _normalize_key(key) != "tick"
                }
            result[str(key)] = sanitize_for_agent(
                item, recipient_id=recipient_id, owner_id=owner_id
            )
        return result
    if isinstance(value, list):
        if _is_numeric_vector(value):
            return []
        return [
            sanitize_for_agent(item, recipient_id=recipient_id, owner_id=owner_id)
            for item in value
        ]
    if isinstance(value, tuple):
        if _is_numeric_vector(value):
            return []
        return [
            sanitize_for_agent(item, recipient_id=recipient_id, owner_id=owner_id)
            for item in value
        ]
    if isinstance(value, str):
        return _scrub_free_text(value)
    return value
