"""Execução headless de episódios de referência."""

from collections import deque
from dataclasses import dataclass
from math import hypot
from typing import TYPE_CHECKING
import hashlib
import json
from typing import Any, Callable
from uuid import uuid4

from neural_link_game.core.config import SimulationConfig
from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.collider import CircleCollider
from neural_link_game.domain.rectangle_collider import RectangleCollider
from neural_link_game.domain.experience import ExperienceBuffer, ExperienceStep
from neural_link_game.domain.individual_snapshot import IndividualSnapshot
from neural_link_game.domain.movement import DirectionalMovement
from neural_link_game.domain.rectangle_movement import DifferentialDriveMovement
from neural_link_game.domain.scoring import ScoreTracker
from neural_link_game.domain.objectives import (
    ObjectiveDefinition,
    ObjectiveGraph,
    ObjectiveKind,
)
from neural_link_game.contracts import BrainPort
from neural_link_game.engine.events import AccessClass, issue_evaluator_authorization
from neural_link_game.engine.entity import is_goal_entity
from neural_link_game.engine.controllers import Controller
from neural_link_game.engine.spatial_grid import (
    MINI_GRID_SUBDIVISIONS,
    minicell_to_grid_cell,
    semantic_cell_center_world,
    world_to_cell,
    world_to_grid_cell,
)
from neural_link_game.engine.individual_map import (
    MAP_FEATURE_COUNT,
    ORIGIN_CHAT,
    ORIGIN_MEMORY,
    IndividualSpatialMap,
)
from neural_link_game.engine.individual_planning import (
    PLAN_MODE_FOLLOW_KNOWN,
    IndividualPlanner,
    decode_plan_mode,
    has_movement_command,
    produced_information,
)
from neural_link_game.engine.route_planning import (
    LANDMARK_DOOR,
    LANDMARK_ENEMY,
    LANDMARK_GOAL,
    LANDMARK_KEY,
    LANDMARK_TELEPORT,
    LANDMARK_TRAP,
    ROUTE_FEATURE_COUNT,
    ROUTE_TARGET_PRIORITY,
    Route,
    plan_route,
    waypoint_direction,
)
from neural_link_game.engine.objectives import ObjectiveSystem
from neural_link_game.engine.phase_loader import PhaseLoader
from neural_link_game.engine.physics import PhysicsSystem, WorldBounds
from neural_link_game.engine.recording import EpisodeRecorder
from neural_link_game.engine.scenario import ScenarioSystem

from neural_link_game.domain.individual import ModularIndividual
from neural_link_game.domain.interface_contract import (
    build_interface,
    interface_signature,
)
from neural_link_game.domain.sensors import SensorSuite
from neural_link_game.domain.phase import PhaseDocument
from neural_link_game.cooperation.team import SharedObjectiveBoard
if TYPE_CHECKING:
    from neural_link_game.cooperation.codec import CooperativeDecisionCodec
from neural_link_game.domain.observation import ObservationMask
from neural_link_game.evolution.lifecycle import IndividualLifePolicy, LifeEndReason
from neural_link_game.evolution.exploration import ExplorationPressureTracker

# Autorização do runner (módulo 17): o EpisodeRunner é o AVALIADOR — ele
# define a missão (B), calcula o escore, publica descobertas (sanitizadas
# pelos módulos 01/04 na publicação) e alimenta a memória de
# aprendizagem. Para isso ele precisa ver os eventos do tick, inclusive
# ``collision.resolved`` (conteúdo MISSION_SECRET por causa do vetor
# ``"normal"``) e ``goal.reached`` (declarado MISSION_SECRET). A
# autorização é declarada explicitamente em cada ponto de leitura, com
# o conjunto completo — o mesmo padrão da assinatura de auditoria do
# EpisodeRecorder (módulo 16). Não é bypass: nada do que o runner lê
# chega ao indivíduo sem passar por um portão — sensores (saída
# escalar), escore (escalar), memória coletiva (sanitizada, módulo 01)
# e chat (sanitizado, módulos 01/04). O que este módulo fecha é o
# acesso SEM declaração: qualquer leitor novo recebe a visão redigida.
_EVALUATOR_ACCESS = frozenset(AccessClass)

# Entradas finais de contexto da oferta espacial: distância, célula já conhecida, fração de vizinhos
# desconhecidos, idade da oferta e quantidade de ofertas pendentes.
# Prioridade das famílias na fila de publicação voluntária (C-B6):
# a transition-evidence é a mais valiosa — é o único registo que
# carrega teleporte/armadilha — e por isso é a ÚLTIMA a cair no
# descarte por teto e a PRIMEIRA a ser despachada pelo voto neural.
# Tipos desconhecidos ficam no fim (prioridade 3).
_COLLECTIVE_PUBLICATION_FAMILY_PRIORITY = {
    "transition-evidence": 0,
    "interaction-result": 1,
    "experience-note": 2,
}


def _collective_publication_priority(message_type: str) -> int:
    return _COLLECTIVE_PUBLICATION_FAMILY_PRIORITY.get(str(message_type), 3)


COLLECTIVE_RECEIVE_MODES = ("off", "continuous", "batch")
OFFER_CONTEXT_FEATURE_COUNT = 5
OFFER_AGE_NORMALIZATION_TICKS = 400
OFFER_PENDING_SATURATION = 5

PENALTY_REGIMES = ("legacy", "contextual")

# Fase C — aprendizagem individual (missão pós-forense 12×12):
# - STAGNATION_FEATURE_COUNT: entradas de estagnação na observação neural.
# - STAGNATION_CELL_LIMIT_TICKS: limite de ticks na mesma célula semântica
#   1×1 para "moving_without_progress" (Fase A; travessia medida em sonda:
#   10 ticks ortogonal, 14 diagonal — 20 é conservador, com margem).
# - INACTIVITY_WINDOW_TICKS / INACTIVITY_PROGRESS_DISTANCE: a inatividade é
#   medida por PROGRESSO LÍQUIDO na janela, não por deslocamento bruto do
#   tick (ver step()): deslocamento líquido >= 0,3 unidades em 10 ticks
#   (medido em sonda: ruído sem progresso <= 0,200 — oscilação, deslize
#   raso, empurrão reto; viagem real >= 0,510 — andar, deslize diagonal,
#   circular) ou interação relevante no tick.
STAGNATION_FEATURE_COUNT = 4
STAGNATION_CELL_LIMIT_TICKS = 20
STAGNATION_STATIONARY_LIMIT_TICKS = 10
STAGNATION_COLLISION_LIMIT_TICKS = 10
INACTIVITY_WINDOW_TICKS = 10
INACTIVITY_PROGRESS_DISTANCE = 0.3

# Fase E — mundo e interações (missão pós-forense 12×12):
# - ENEMY_FOUND_DISTANCE: um inimigo a esta distância do agente é
#   "descoberto" (primeira vez por vida/inimigo) — o envelope de
#   percepção do sensor de proximidade (max_distance 8,0).
# - FINAL_POINT_RECHECK_TICKS: a célula de B validada é re-verificada
#   no máximo 1× a cada N ticks (o custo é uma consulta indexada).
# - TELEPORT_HARM_WINDOW_TICKS: janela para atribuir dano/morte a um
#   teleporte recente (correlação, não causalidade provada).
ENEMY_FOUND_DISTANCE = 8.0
FINAL_POINT_RECHECK_TICKS = 25
TELEPORT_HARM_WINDOW_TICKS = 10


# Chaves que denotam a identidade espacial de um registro — a célula de que
# o registro trata — nos formatos que o código produz (``cell`` como
# dicionário, ``block_id`` como "x:y", ``knowledge_key`` como
# "spatial-cell:<mapa>:<camada>:<x>:<y>") e em variantes plausíveis de
# registros antigos/importados (os mesmos campos, em formatos alternativos:
# ``cell`` como lista/tupla ou string, ``cell_id``/``tile_id`` e similares).
# "cell", "coordinates", "coordinate" e "position" já estão na denylist do
# sanitizador e são tratados pela mesma regra aqui; as demais chaves são as
# que o sanitizador ainda não cobria (módulo 11).
_SPATIAL_ID_KEYS = frozenset({
    "cell", "area", "block_id", "cell_id", "tile_id", "block", "tile",
    "cell_key", "block_key", "coordinates", "coordinate", "position",
})

# Chaves que denotam de onde o indivíduo veio, não a célula do registro.
# Um par de coordenadas sob uma dessas chaves (ex.: ``previous_cell`` igual
# à célula secreta num registro cuja célula é legítima) não identifica o
# registro como secreto: a visita à célula secreta nunca é registrada
# (módulo 04), então um registro antigo pode legitimamente ter vindo de lá.
# A extração não desce nessas subárvores.
_PREVIOUS_CELL_KEYS = frozenset({
    "previous_cell", "last_entry_from", "entry_from", "from_cell",
    "previous", "origin", "entry_direction",
})

# Pares de componentes que, juntos, formam uma coordenada (chave de x,
# chave de y, nesta ordem). "dx"/"dy" não entram: um par (dx, dy) é um
# deslocamento/direção, não uma posição.
_COORDINATE_PAIRS = (
    ("x", "y"),
    ("target_x", "target_y"),
    ("longitude", "latitude"),
    ("lon", "lat"),
    ("lng", "lat"),
)


def _as_int(value: Any) -> int | None:
    """Inteiro de um valor de coordenada, ou None se não for um inteiro.

    Aceita int, float integral (7.0, comum em importações JSON) e string
    de dígitos ("7"); booleanos nunca são coordenadas.
    """
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value) if value.is_integer() else None
    if isinstance(value, str):
        text = value.strip()
        if text.lstrip("+-").isdigit():
            try:
                return int(text)
            except ValueError:
                return None
    return None


def _parse_spatial_cell_key(text: str) -> tuple[int, int] | None:
    """Coordenada de uma chave "spatial-cell:..." ou None.

    Cobre "spatial-cell:7:200", "spatial-cell:<mapa>:<camada>:7:200" e a
    forma embutida em outra chave ("discovery:<fase>:spatial-cell:7:200"):
    procura o segmento "spatial-cell" e lê os dois últimos segmentos como
    inteiros. Qualquer outra chave terminada em ":<int>:<int>" não casa.
    """
    parts = [part.strip() for part in text.split(":")]
    for index, part in enumerate(parts):
        if part.casefold() != "spatial-cell":
            continue
        if len(parts) - index < 3:
            return None
        x = _as_int(parts[-2])
        y = _as_int(parts[-1])
        if x is None or y is None:
            return None
        return (x, y)
    return None


def _parse_colon_pair(text: str) -> tuple[int, int] | None:
    """Coordenada de uma string "x:y" (ou de uma chave spatial-cell) ou None.

    Só casa quando a string inteira é um par "inteiro:inteiro" — com
    espaços tolerados — ou quando carrega o prefixo "spatial-cell". Um
    horário ("12:30") sob uma chave espacial casa por formato e é tratado
    como coordenada: sob uma chave que denota espaço não há como distinguir,
    e a regra do módulo 11 é que a chave decide.
    """
    cleaned = text.strip()
    spatial = _parse_spatial_cell_key(cleaned)
    if spatial is not None:
        return spatial
    parts = [part.strip() for part in cleaned.split(":")]
    if len(parts) != 2:
        return None
    x = _as_int(parts[0])
    y = _as_int(parts[1])
    if x is None or y is None:
        return None
    return (x, y)


def _extract_cell_coordinates(value: Any) -> frozenset[tuple[int, int]]:
    """Todas as coordenadas de célula codificadas num valor, em qualquer
    representação que o código produz ou que registros antigos/importados
    podem trazer.

    Reconhece, em qualquer profundidade (exceto sob chaves de origem, ver
    ``_PREVIOUS_CELL_KEYS``):

    - dicionário só de componentes de coordenada: ``{"x": 7, "y": 200}``;
    - valor sob chave de identidade espacial (``cell``, ``block_id``,
      ``cell_id``, ``tile_id`` e similares): dicionário ``{"x", "y"}``,
      lista/tupla ``[x, y]`` ou string ``"x:y"``;
    - chave ``knowledge_key`` com coordenadas: ``"spatial-cell:<mapa>:
      <camada>:<x>:<y>"`` e variantes (ver ``_parse_spatial_cell_key``).

    Strings arbitrárias nunca são varridas à procura de "x:y": só valores
    sob chaves que denotam espaço (ou chaves ``knowledge_key`` com o
    prefixo spatial-cell) são interpretados como coordenadas. Um horário
    "12:30" em texto livre não casa com nenhuma regra aqui.
    """
    found: set[tuple[int, int]] = set()
    _collect_cell_coordinates(value, found)
    return frozenset(found)


def _collect_cell_coordinates(value: Any, found: set[tuple[int, int]]) -> None:
    if isinstance(value, dict):
        by_key = {_normalize_cell_key(key): item for key, item in value.items()}
        coordinate = _coordinate_dict_pair(by_key)
        if coordinate is not None:
            found.add(coordinate)
        for key, item in by_key.items():
            if key in _PREVIOUS_CELL_KEYS:
                continue
            if key == "knowledge_key" and isinstance(item, str):
                parsed = _parse_spatial_cell_key(item)
                if parsed is not None:
                    found.add(parsed)
                continue
            if key in _SPATIAL_ID_KEYS:
                parsed = _parse_spatial_value(item)
                if parsed is not None:
                    found.add(parsed)
                else:
                    _collect_cell_coordinates(item, found)
                continue
            _collect_cell_coordinates(item, found)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _collect_cell_coordinates(item, found)


def _normalize_cell_key(key: Any) -> str:
    return str(key).strip().casefold().replace("-", "_").replace(" ", "_")


def _coordinate_dict_pair(by_key: dict[str, Any]) -> tuple[int, int] | None:
    """Par de coordenadas de um dicionário só de componentes, ou None."""
    if not by_key or not set(by_key).issubset(
        {"x", "y", "target_x", "target_y", "latitude", "longitude", "lat", "lon", "lng"}
    ):
        return None
    for x_key, y_key in _COORDINATE_PAIRS:
        if x_key in by_key and y_key in by_key:
            x = _as_int(by_key[x_key])
            y = _as_int(by_key[y_key])
            if x is not None and y is not None:
                return (x, y)
    return None


def _parse_spatial_value(value: Any) -> tuple[int, int] | None:
    """Coordenada de um valor sob chave de identidade espacial, ou None."""
    if isinstance(value, dict):
        by_key = {_normalize_cell_key(key): item for key, item in value.items()}
        return _coordinate_dict_pair(by_key)
    if isinstance(value, (list, tuple)):
        if len(value) != 2:
            return None
        x = _as_int(value[0])
        y = _as_int(value[1])
        if x is None or y is None:
            return None
        return (x, y)
    if isinstance(value, str):
        return _parse_colon_pair(value)
    return None


# Marcador do quadro semântico no namespace de ``knowledge_key``.
# Registros de visita usam minicélulas — ``spatial-cell:<mapa>:default:<x>:<y>``
# — e registros de aceite via chat usam células semânticas 1×1 —
# ``spatial-cell:<mapa>:default:semantic:<x>:<y>``. Sem o marcador, a
# mesma chave misturava os dois quadros: a célula semântica (6, 5) de
# um aceite colidia com a minicélula (6, 5) de uma visita (H-G1).
SEMANTIC_FRAME_MARKER = ":semantic:"


def _record_frame(*, knowledge_key: str | None = None, payload: Any = None) -> str:
    """Quadro de coordenadas de um registro espacial: ``"semantic"`` ou ``"minicell"``.

    O quadro é declarado pelo marcador no ``knowledge_key`` ou pelo
    campo ``"frame": "semantic"`` no payload. Registros sem marcador
    (legado) são minicélula, por convenção — é o quadro das visitas.
    """
    if isinstance(knowledge_key, str) and SEMANTIC_FRAME_MARKER in knowledge_key:
        return "semantic"
    if isinstance(payload, dict) and payload.get("frame") == "semantic":
        return "semantic"
    return "minicell"


def _cell_is_secret(
    cell: tuple[int, int],
    *,
    secret_semantic_cells: frozenset[tuple[int, int]],
    frame: str = "minicell",
) -> bool:
    """Diz se uma coordenada é secreta, no quadro em que ela está escrita.

    O portão de segredo é SEMÂNTICO (H-G2/D7): a célula secreta tem
    100 minicélulas, e bloquear só a minicélula central deixava as
    outras 99 herdarem a forma do quartinho de B/chave/porta. Uma
    coordenada em quadro semântico é secreta se É a célula semântica
    do alvo; em quadro minicélula, se a sua célula semântica é.
    """
    if frame == "semantic":
        return cell in secret_semantic_cells
    return minicell_to_grid_cell(cell) in secret_semantic_cells


# Tipo de registro de herança para paredes inferidas (H-G10).
INFERRED_WALL_KIND = "inferred-wall"


def _wall_is_secret_or_adjacent(
    cell: tuple[int, int],
    *,
    secret_semantic_cells: frozenset[tuple[int, int]],
) -> bool:
    """Diz se uma parede inferida pode revelar um alvo de objetivo (H-G10).

    Além da própria célula secreta (a porta fechada É a célula secreta
    da porta), QUALQUER vizinha dela — ortogonal ou diagonal (distância
    de Chebyshev ≤ 1) — é excluída da herança. O motivo é a triangulação:
    no 12×12, B (11, 0) tem como vizinhas a porta (10, 0) e a parede do
    quartinho (11, 1); herdar as duas permitiria identificar B como a
    única célula ortogonalmente adjacente a ambas, sem nenhuma validação
    coletiva. O filtro é conservador de propósito: uma parede legítima
    vizinha da chave também não viaja (custo pequeno — no 12×12, só 1
    das 11 paredes reais cai na zona de exclusão — contra o risco de
    vazar a forma do quartinho). Marcos continuam fora da herança
    (D8, decisão 3 pendente); só paredes viajam aqui.
    """
    if cell in secret_semantic_cells:
        return True
    return any(
        max(abs(cell[0] - secret_x), abs(cell[1] - secret_y)) <= 1
        for secret_x, secret_y in secret_semantic_cells
    )


def _payload_cell_is_secret(
    payload: dict[str, Any] | None,
    secret_cells: frozenset[tuple[int, int]],
    *,
    knowledge_key: str | None = None,
) -> bool:
    """Diz se o payload de um registro espacial aponta para uma célula secreta.

    Usado pela visão espacial do runner para filtrar registros herdados ou
    importados de antes do módulo 04. Uma célula só é secreta se estiver no
    conjunto calculado a partir dos objetivos da fase; qualquer outro
    registro passa intacto. As coordenadas são extraídas por
    :func:`_extract_cell_coordinates`, que reconhece todas as representações
    que o código produz (``cell`` como dicionário, ``block_id`` "x:y",
    ``knowledge_key`` "spatial-cell:...") e variantes plausíveis de
    registros importados (``cell`` como lista/tupla ou string "x:y",
    coordenadas em subdicionário). ``knowledge_key`` é a chave do próprio
    registro na visão espacial — que nem sempre está dentro do payload — e
    é conferida junto quando fornecida.

    O portão é semântico (H-G2/D7) e respeita o quadro do registro
    (H-G1): coordenadas em quadro minicélula são convertidas para a
    célula semântica que as contém; coordenadas em quadro semântico
    (aceites via chat, chave ``...:semantic:<x>:<y>``) são comparadas
    diretamente. Assim, nenhuma das 100 minicélulas do quartinho de
    B/chave/porta passa — nem como visita, nem como aceite.
    """
    if not secret_cells:
        return False
    coordinates = _extract_cell_coordinates(payload)
    if knowledge_key is not None:
        coordinates = coordinates | _extract_cell_coordinates(knowledge_key)
    if not coordinates:
        return False
    secret_semantic = frozenset(
        minicell_to_grid_cell(cell) for cell in secret_cells
    )
    frame = _record_frame(knowledge_key=knowledge_key, payload=payload)
    return any(
        _cell_is_secret(cell, secret_semantic_cells=secret_semantic, frame=frame)
        for cell in coordinates
    )


_COLLECTIVE_SUCCESS_OUTCOMES = frozenset({
    "success", "successful", "opened", "destroyed", "killed", "true",
})
_COLLECTIVE_FAILURE_OUTCOMES = frozenset({
    "failure", "failed", "no_effect", "false",
})
_COLLECTIVE_PARTIAL_OUTCOMES = frozenset({
    "partial", "wounded", "partially_successful",
})


def _normalize_collective_outcome(value: Any) -> str:
    """Normaliza o desfecho de uma mensagem recebida (C-B3).

    Mesmos conjuntos de ``SemanticKnowledgeMemory``: o efeito deriva do
    campo ``result``/``outcome`` do payload, nunca de uma lista fixa de
    nomes de evento — por isso falhas e vitórias recebidas contam como
    tal mesmo sem estarem na lista do publicador automático.
    """
    text = str(value).strip().lower() if value is not None else ""
    if text in _COLLECTIVE_SUCCESS_OUTCOMES:
        return "success"
    if text in _COLLECTIVE_FAILURE_OUTCOMES:
        return "failure"
    if text in _COLLECTIVE_PARTIAL_OUTCOMES:
        return "partial"
    return "unknown" if not text else text


@dataclass(frozen=True, slots=True)
class EpisodeResult:
    phase_id: str
    status: str
    final_tick: int
    reason: str | None
    trajectory: tuple[Vector2, ...]
    events: tuple[dict[str, Any], ...]
    record_json: str
    score: int
    metrics: dict[str, Any]
    experience: dict[str, Any]
    initial_state: dict[str, Any]
    final_state: dict[str, Any]
    network_traces: tuple[dict[str, Any], ...] = ()
    # Módulo 28 (G-1): assinatura da interface de observação sob a qual o
    # episódio foi vivido (None = sem carimbo, legado). Último campo por
    # compatibilidade: construções posicionais existentes não mudam.
    interface_signature: str | None = None


class EpisodeRunner:
    def __init__(
        self,
        phase: PhaseDocument,
        config: SimulationConfig | None = None,
        *,
        individual_id: str = "manual-agent",
        experiment_id: str | None = None,
        shared_objective_board: SharedObjectiveBoard | None = None,
        observation_mask: ObservationMask | None = None,
    ) -> None:
        self.phase = phase
        self.config = config or SimulationConfig()
        self.shared_objective_board = shared_objective_board
        if experiment_id is not None and (not isinstance(experiment_id, str) or not experiment_id.strip()):
            raise ValueError("experiment_id deve ser texto não vazio ou None.")
        self.experiment_id = experiment_id
        self.observation_mask = observation_mask
        self.cooperative_codec: CooperativeDecisionCodec | None = None
        # Entradas e saídas neurais da interface cooperativa (mensagens e papéis), declaradas pela
        # fábrica de populações; o codec só é anexado depois e não entra em ``extra_*_size``.
        self.cooperative_input_size = 0
        self.cooperative_output_size = 0
        self.loaded = PhaseLoader().load(
            phase,
            spawn_individual=True,
            individual_id=individual_id,
        )
        if self.loaded.agent_entity_id is None:
            raise ValueError("A fase precisa de um ponto inicial para criar o indivíduo.")
        self.world = self.loaded.world
        self.agent_id = self.loaded.agent_entity_id
        self.agent = self.world.get_entity(self.agent_id)
        self.brain_id: str | None = None
        self.generation = 0
        # Papel de avaliador (módulo 23): o runner É o avaliador — emite
        # a capability para si e a entrega, na construção, aos sistemas
        # que constrói (objetivos, física) e ao gravador auditor.
        # Cérebros e sensores nunca a recebem: é por isso que a
        # auto-autorização deixa de ser expressável pela API pública.
        self._evaluator_authorization = issue_evaluator_authorization()
        if not isinstance(self.agent, ModularIndividual):
            raise TypeError("O indivíduo carregado não implementa ModularIndividual.")
        self._normalize_spawn_inside_world()
        self.spawn_position = self.agent.transform.position
        self._configure_mini_grid_movement()

        objective_graph = phase.objectives
        if not objective_graph.objectives:
            if not self.loaded.goal_entity_ids:
                raise ValueError("A fase precisa de uma chegada ou objetivo explícito.")
            objective_graph = ObjectiveGraph(
                objectives=[
                    ObjectiveDefinition(
                        objective_id="reach-goal",
                        kind=ObjectiveKind.REACH,
                        target_entity_id=self.loaded.goal_entity_ids[0],
                        description="Alcançar a chegada.",
                    )
                ]
            )
        self.objectives = ObjectiveSystem(
            objective_graph,
            self.agent_id,
            shared_objective_board=shared_objective_board,
            member_id=individual_id,
            authorization=self._evaluator_authorization,
        )
        self.physics = PhysicsSystem(
            WorldBounds(0, 0, phase.world_width, phase.world_height),
            authorization=self._evaluator_authorization,
        )
        self.scenario = ScenarioSystem()
        self.episode_id = uuid4().hex
        self.world.configure_event_context(
            experiment_id=self.experiment_id, episode_id=self.episode_id,
            phase_id=phase.phase_id, phase_revision=phase.revision,
        )
        if self.experiment_id is not None:
            self.world.events.require_context = True
        self.recorder = EpisodeRecorder(
            phase_id=phase.phase_id,
            phase_version=str(phase.revision),
            seed=self.config.seed,
            code_version="0.1.0",
            episode_id=self.episode_id,
        )
        self.recorder.set_metadata("individual_id", individual_id)
        self.recorder.set_metadata(
            "phase_sha256",
            hashlib.sha256(json.dumps(
                phase.to_dict(), ensure_ascii=False, sort_keys=True,
                separators=(",", ":"), allow_nan=False,
            ).encode("utf-8")).hexdigest(),
        )
        self.recorder.set_metadata("fixed_delta_seconds", self.config.fixed_delta_seconds)
        self.recorder.set_metadata("max_steps_per_episode", self.config.max_steps_per_episode)
        self.recorder.set_metadata("max_duration_seconds", self.config.max_duration_seconds)
        self.recorder.attach(self.world.events, authorization=self._evaluator_authorization)
        self.score_tracker = ScoreTracker(self.agent_id)
        self.experience = ExperienceBuffer()
        # Captura do __init__: as flags de interface ainda não existem
        # (são inicializadas abaixo), então o layout de extras é vazio por
        # definição. O attach_brain recaptura o estado inicial com o layout
        # real quando o cérebro é conectado.
        self.initial_state = IndividualSnapshot.capture(
            self.agent,
            brain_id=self.brain_id,
            generation=self.generation,
            score=self.score_tracker.score,
        ).to_dict()
        self.recorder.record_individual_states(initial=self.initial_state)
        self.trajectory: list[Vector2] = [self.agent.transform.position]
        self.recorder.record_position(
            tick=0, individual_id=self.agent_id,
            x=self.agent.transform.position.x, y=self.agent.transform.position.y,
        )
        self.status = "running"
        self.reason: str | None = None
        self._finished = False
        self.discovery_classifier: Callable[..., bool] | None = None
        self.discovery_validation_checker: Callable[..., bool] | None = None
        self.collective_memory: Any | None = None
        self.completion_handler: Callable[[], None] | None = None
        self.episode_memory_repository: Any | None = None
        self.semantic_memory: Any | None = None
        self.learning_memory: Any | None = None
        self.semantic_memory_base_size: int | None = None
        self.memory_decision_policy: Any | None = None
        self.episodic_replay_policy: Any | None = None
        self.memory_retention_policy: Any | None = None
        self.memory_context_resolver: Callable[..., str | None] | None = None
        self.last_memory_decision: dict[str, Any] | None = None
        self._episodic_replay_cache: tuple[dict[str, Any], ...] | None = None
        self._last_decision_context_id: str | None = None
        self.life_policy: IndividualLifePolicy | None = None
        self.progress_feedback_target: Vector2 | None = None
        self._cell_entry_counts: dict[tuple[int, int], int] = {}
        self._penalized_repeat_cells: set[tuple[int, int]] = set()
        self._cell_discovery_observed: set[tuple[int, int]] = set()
        self._collective_cell_warnings: dict[str, list[dict[str, Any]]] = {}
        self.exploration_pressure = ExplorationPressureTracker(
            world_units_per_step=1.0 / MINI_GRID_SUBDIVISIONS
        )
        self._stationary_steps = 0
        self._stationary_penalty_applied = False
        # Fase C: progresso líquido da inatividade — posições dos últimos
        # INACTIVITY_WINDOW_TICKS passos (mais a posição de nascimento como
        # referência inicial). O deslocamento líquido é |posição atual -
        # posição há 10 ticks|; ver step().
        self._recent_positions: deque[Vector2] = deque(
            [self.agent.transform.position],
            maxlen=INACTIVITY_WINDOW_TICKS + 1,
        )
        # Estagnação observável (Fase A, diagnóstico — sem punição, sem
        # exigir deslocamento): contadores por tick para o sinal de
        # estagnação. ``_consecutive_collision_ticks`` conta ticks seguidos
        # com colisão do agente; ``_ticks_in_current_grid_cell`` conta
        # ticks seguidos na mesma célula semântica 1×1; a interação
        # relevante do último tick distingue ação sem deslocamento de
        # parada. Só leitura externa via ``stagnation_signal``.
        self._consecutive_collision_ticks = 0
        self._current_grid_cell: tuple[int, int] | None = None
        self._ticks_in_current_grid_cell = 0
        self._last_tick_relevant_interaction = False
        self._last_tick_collided = False
        # Última ação física e deslocamento: diagnóstico leve do ciclo decisão→movimento.
        self.last_observation_norm: float | None = None
        self.last_neural_action: tuple[float, ...] | None = None
        self.last_action: tuple[float, ...] | None = None
        self.last_displacement: tuple[float, float] | None = None
        self.shared_episodic_memory = False
        self.world_knowledge_memory: Any | None = None
        self.collective_publish_enabled = False
        # Quando ativo, uma saída neural decide se a experiência pendente será compartilhada.
        self.collective_publish_decision_enabled = False
        self._pending_collective_publications: list[dict[str, Any]] = []
        # Escalonamento da consulta à memória coletiva validada: dentro de uma janela de N ticks
        # o resultado do mesmo contexto é reaproveitado. 1 = consultar a cada tick.
        self.collective_query_interval_ticks: int = 5
        self._collective_query_cache: tuple[str, int, tuple[dict[str, Any], ...]] | None = None
        self.collective_query_stats = {"executed": 0, "reused": 0}
        # Idade máxima (em ticks lógicos) de uma oportunidade de partilha pendente;
        # None desativa a expiração. Evidência antiga demais deixa de ser oferecida.
        # LIMITE (C-B6): a expiração é por idade, não por relevância — uma
        # transition-evidence ainda relevante (ex.: teleporte) é descartada
        # aos 256 ticks se o dreno de 1/decide() não a alcançou. A perda é
        # contabilizada por família (discards_by_type["expired"]) e o
        # evento collective_publication.expired carrega o tipo; mudar o
        # desenho (sem-fila) é decisão posterior ligada à decisão 5.
        self.collective_publication_max_age_ticks: int | None = 256
        self.collective_publication_stats = {
            "queued": 0, "published": 0, "withheld": 0, "expired": 0,
            "overflow_dropped": 0, "max_queue_length": 0, "wait_ticks_total": 0,
        }
        # C-B6: descarte contabilizado POR FAMÍLIA — "overflow"/"expired"/
        # "reset" → {família: n}. Ao contrário das métricas acima (por
        # episódio), estes contadores são ACUMULADOS entre resets: o
        # reset() leva-os para o episódio novo, para o descarte no reset
        # não desaparecer junto com a fila descartada.
        self.collective_publication_discards_by_type: dict[str, dict[str, int]] = {
            "overflow": {}, "expired": {}, "reset": {},
        }
        self._neural_decision_for_next_step = False
        self._decision_sequence = 0
        self._action_sequence = 0
        self._pending_action_identity: tuple[
            int, tuple[float, ...], str | None, str, str
        ] | None = None
        self.collective_receive_mode = "off"
        # 2+X (Onda 2, C-B4): a evidência recebida vira sobreposição
        # somente leitura em QUALQUER modo de recebimento — o modo
        # ``batch`` já tinha esse efeito, e o ``continuous`` (o do
        # experimento) passa a tê-lo também. O flag abaixo continua
        # aceito por compatibilidade, mas não é mais necessário.
        self.collective_evidence_overlay = False
        # Linha de base do depósito durável carregada no nascimento (agregados e eventos, sem a própria linhagem).
        self.collective_baseline: dict[str, Any] | None = None
        # Remetentes cuja experiência já chega por herança (pai e ancestrais): fora do overlay coletivo.
        self.collective_excluded_senders: tuple[str, ...] = ()
        self._penalty_regime = "legacy"
        self._collective_message_cursor = 0
        # C-B5: dedup da evidência de transição por message_id — sem ele,
        # a re-ingestão (ex.: após reset(), com o cursor perdido) dobrava
        # os agregados. Herdado pelo substituto e preservado no reset(),
        # como o cursor.
        self._collective_transition_evidence_message_ids: set[int] = set()
        # C-B3: aceite genérico — message_id → aceito/recusado + efeito
        # aplicado. É o registro que faltava: antes, o interaction-result
        # recebido parava numa lista sem consumidor.
        self._collective_interaction_acceptance: dict[int, dict[str, Any]] = {}
        # Controle de custo por tick: uma leitura do chat e uma observação reaproveitada por tick.
        self._chat_ingested_tick: int | None = None
        self._observation_cache: tuple[Any, tuple[float, ...]] | None = None
        self._last_decision_observation: tuple[int, tuple[float, ...]] | None = None
        self._observation_version = 0
        self._collective_context_evidence: dict[
            str, dict[str, Any]
        ] = {}
        self._collective_chat_knowledge: list[dict[str, Any]] = []
        self._collective_chat_message_ids: set[int] = set()
        self._collective_chat_messages: dict[int, dict[str, Any]] = {}
        # Tipos desconhecidos são preservados como recebidos e ficam observáveis; não
        # podem desaparecer silenciosamente nem ser tratados como conhecimento aceito.
        self._unhandled_collective_messages: list[dict[str, Any]] = []
        self._accepted_collective_semantic_message_ids: set[int] = set()
        self._interpreted_collective_message_ids: set[int] = set()
        # Descobertas recebidas pelo chat ficam pendentes: cada cérebro decide incorporá-las ou ignorá-las.
        self._pending_collective_map_messages: dict[int, dict[str, Any]] = {}
        self._resolved_collective_map_message_ids: set[int] = set()
        self.spatial_chat_decision_enabled = False
        # Sensor de mapa individual: 20 entradas derivadas somente do mapa conhecido por esta vida.
        self.individual_map_sensor_enabled = False
        # Planejamento próprio de rota (mudança de desenho 2026-12-10):
        # 12 entradas ao final da observação — 8 direcionais de marcos
        # com identidade + 4 da rota proposta pelo próprio agente.
        # Parte PERMANENTE da interface do cérebro por decisão de
        # Alexandre (2026-12-11): não existe flag nem opção de desligar
        # — o bloco de rota sempre entra na observação. O mapa
        # navegável existe em todo episódio e é populado por marcos de
        # experiência própria e por locais compartilhados validados,
        # independentemente da aprendizagem individual (as features de
        # rota leem o MAPA, não o sensor de mapa).
        self._route_cache_tick: int | None = None
        self._route_cache: Route | None = None
        # Fase C: features de estagnação na observação neural (4 entradas —
        # ver _stagnation_features). Desligado por padrão: muda a interface
        # do cérebro e só é ligado pela fiação de aprendizagem individual.
        self.stagnation_features_enabled = False
        # Decisão enriquecida sobre ofertas espaciais: 5 entradas finais e escolha sobre a oferta em vista.
        self.spatial_chat_enriched_enabled = False
        self._viewed_offer_id: int | None = None
        self._individual_map = IndividualSpatialMap(
            self.phase.world_width * MINI_GRID_SUBDIVISIONS,
            self.phase.world_height * MINI_GRID_SUBDIVISIONS,
        )
        self._individual_map_seeded = False
        # Células secretas de objetivo (módulo 04): células ocupadas pelas
        # entidades-alvo dos objetivos da fase, calculadas sob demanda e
        # cacheadas em _secret_cells_cache. Genérico: qualquer célula que
        # contenha o alvo de um objetivo é secreta, qualquer que seja a
        # missão — não há regra específica para A→B nem para uma fase.
        self._secret_cells_cache: frozenset[tuple[int, int]] | None = None
        # Fase B (B_FOUND): células semânticas que contêm o ponto final B
        # (alvo de objetivo REACH que é entidade de chegada), calculadas
        # sob demanda e cacheadas em _goal_semantic_cells_cache; e se esta
        # vida já relatou ter encontrado B (uma única vez por vida).
        self._goal_semantic_cells_cache: frozenset[tuple[int, int]] | None = None
        self._goal_found_reported = False
        # Fase E — funil da missão e métricas de teleporte (diagnóstico,
        # não seleção): ticks do primeiro marco de cada estado — chave
        # coletada, porta destrancada, porta aberta, chegada à porta,
        # travessia da porta, B_FOUND, B_ENTERED. None = o marco ainda
        # não aconteceu nesta vida. Uso ≠ útil ≠ seguro: os contadores
        # de teleporte separam usos, usos para região desconhecida e
        # danos/mortes até 10 ticks após um teleporte (correlação, não
        # causalidade provada — ver o relatório da fase).
        self._mission_funnel: dict[str, int | None] = {
            "key_collected_tick": None,
            "door_unlocked_tick": None,
            "door_opened_tick": None,
            "door_approached_tick": None,
            "door_crossed_tick": None,
            "goal_found_tick": None,
            "goal_entered_tick": None,
        }
        self._key_entity_ids = frozenset(
            entity.entity_id for entity in self.phase.entities
            if entity.entity_type == "key"
        )
        self._door_entity_ids = frozenset(
            entity.entity_id for entity in self.phase.entities
            if entity.entity_type == "door"
        )
        self._door_cells = frozenset(
            world_to_grid_cell(
                entity.transform.position.x, entity.transform.position.y
            )
            for entity in self.phase.entities
            if entity.entity_type == "door"
        )
        self._enemies_seen: set[str] = set()
        self._traps_seen: set[str] = set()
        self._items_used_reported: set[str] = set()
        self._teleport_uses = 0
        self._teleport_uses_to_unknown_region = 0
        self._teleport_harm_within_10_ticks = 0
        self._last_teleport_tick: int | None = None
        self._final_point_check_tick = 0
        # Fase 1 (chat dos vivos): ofertas de mapa validadas são puxadas no
        # máximo 1× a cada FINAL_POINT_RECHECK_TICKS ticks, como a
        # semeadura de B. O valor inicial negativo faz a primeira ingestão
        # puxar de imediato, em vez de esperar o primeiro intervalo.
        self._map_offer_check_tick = -FINAL_POINT_RECHECK_TICKS
        # Planejamento contextual (D8/D9): saída neural plan_mode, janela de 10 passos e penalidade por repetição.
        self.contextual_planning_enabled = False
        self.planning_penalty = -1
        self._planner: IndividualPlanner | None = None
        self.individual_memory: Any | None = None
        self.inherited_knowledge: tuple[Any, ...] = ()
        self.spatial_map_id = (
            f"{self.phase.phase_id}:revision:{self.phase.revision}"
            f":grid:{MINI_GRID_SUBDIVISIONS}"
        )
        self.semantic_knowledge_memory: Any | None = None
        self._interpreted_collective_knowledge: list[dict[str, Any]] = []
        self.collective_communication_stats = {
            "messages_sent": 0, "messages_received": 0, "unknown_messages": 0,
            "actions_reused": 0,
            # C-B8(iii): evidências de transição inválidas descartadas na
            # ingestão (o cursor já avançou — nunca são relidas).
            "transition_evidence_invalid": 0,
        }
        # C-B8(iii): rasto limitado das evidências inválidas descartadas
        # (message_id + motivo), para diagnóstico — no máximo 32 entradas.
        self._invalid_transition_evidence: list[dict[str, Any]] = []

    def _evaluator_events(self) -> tuple[Any, ...]:
        """Eventos recentes com a autorização do avaliador (módulo 23).

        O conjunto declarado (``_EVALUATOR_ACCESS``) diz O QUÊ o runner
        pede; a capability guardada na construção diz QUEM ele é. Sem
        ela, o teto efetivo seria PUBLIC e o ``ScoreTracker``/a memória
        de aprendizagem deixariam de ver os eventos inteiros.
        """
        return self.world.recent_events_for(
            _EVALUATOR_ACCESS, authorization=self._evaluator_authorization
        )

    def _normalize_spawn_inside_world(self) -> None:
        """Evita que a correção de borda no primeiro tick conte como caminhada."""
        transform = self.agent.transform
        shift_x = 0.0
        shift_y = 0.0
        circle = self.agent.components.try_get(CircleCollider)
        rectangle = self.agent.components.try_get(RectangleCollider)
        if circle is not None:
            center = circle.world_center(transform)
            radius = circle.world_radius(transform)
            if center.x - radius < 0.0:
                shift_x = radius - center.x
            elif center.x + radius > self.phase.world_width:
                shift_x = self.phase.world_width - radius - center.x
            if center.y - radius < 0.0:
                shift_y = radius - center.y
            elif center.y + radius > self.phase.world_height:
                shift_y = self.phase.world_height - radius - center.y
        elif rectangle is not None:
            corners = rectangle.world_corners(transform)
            min_x, max_x = min(p.x for p in corners), max(p.x for p in corners)
            min_y, max_y = min(p.y for p in corners), max(p.y for p in corners)
            if min_x < 0.0:
                shift_x = -min_x
            elif max_x > self.phase.world_width:
                shift_x = self.phase.world_width - max_x
            if min_y < 0.0:
                shift_y = -min_y
            elif max_y > self.phase.world_height:
                shift_y = self.phase.world_height - max_y
        if shift_x or shift_y:
            self.agent.transform = Transform2D(
                position=transform.position + Vector2(shift_x, shift_y),
                rotation_radians=transform.rotation_radians,
                scale=transform.scale,
            )

    def _configure_mini_grid_movement(self) -> None:
        """Converte a velocidade de referência para uma mini-célula por tick."""
        # max_speed na fase é um fator relativo. A velocidade física precisa
        # avançar 1/N unidade por tick, qualquer que seja fixed_delta_seconds.
        scale = 1.0 / (
            MINI_GRID_SUBDIVISIONS * self.config.fixed_delta_seconds
        )
        directional = self.agent.components.try_get(DirectionalMovement)
        if directional is not None:
            directional.max_speed *= scale
        differential = self.agent.components.try_get(DifferentialDriveMovement)
        if differential is not None:
            differential.max_wheel_speed *= scale

    def observe(self) -> tuple[float, ...]:
        """Observação do tick, com no máximo uma leitura do chat e reaproveitada por ``step``."""
        return self._observe(ingest=True, remember=True)

    def _observation_key(self) -> tuple[Any, ...]:
        return (
            self.world.tick,
            self._observation_version,
            self.spatial_chat_decision_enabled,
            self.individual_map_sensor_enabled,
            self.spatial_chat_enriched_enabled,
            self.collective_publish_decision_enabled,
            len(self._pending_collective_publications),
            id(self.observation_mask),
            id(self.cooperative_codec),
        )

    def _touch_observation(self) -> None:
        """Invalida a observação guardada quando o estado individual muda dentro do tick."""
        self._observation_version += 1
        self._observation_cache = None

    def _observe(self, *, ingest: bool, remember: bool) -> tuple[float, ...]:
        # Ingesta antes da leitura dos sensores: o cérebro já recebe a evidência
        # recém-chegada na observação que será usada nesta decisão. Apenas uma leitura por tick.
        if (
            ingest
            and self.collective_receive_mode == "continuous"
            and self._chat_ingested_tick != self.world.tick
        ):
            self._chat_ingested_tick = self.world.tick
            self._ingest_collective_messages()
        values = self._compute_observation()
        # Com codec cooperativo a observação depende do barramento da rodada: não é reaproveitada.
        if remember and self.cooperative_codec is None:
            self._observation_cache = (self._observation_key(), values)
        return values

    def _compute_observation(self) -> tuple[float, ...]:
        values = self.agent.observe(self.world)
        if self.observation_mask is not None:
            values = self.observation_mask.apply(
                values, tick=self.world.tick, member_id=self.agent_id
            )
        if self.cooperative_codec is not None:
            values = self.cooperative_codec.encode_observation(
                values, tick=self.world.tick
            )
        # Ordem fixa: sensores, decisão do chat (3), mapa individual (20). Novas entradas ficam
        # sempre ao final para que a expansão de cérebros herdados preserve o significado.
        if self.spatial_chat_decision_enabled:
            values = tuple(values) + self._spatial_chat_decision_features()
        if self.individual_map_sensor_enabled:
            values = tuple(values) + self._individual_map_features()
        if self._enriched_offer_enabled:
            values = tuple(values) + self._spatial_offer_context_features()
        if self.collective_publish_decision_enabled:
            self._expire_collective_publications()
            values = tuple(values) + (
                1.0 if self._pending_collective_publications else 0.0,
            )
        if self.stagnation_features_enabled:
            values = tuple(values) + self._stagnation_features()
        # Bloco de rota: sempre presente — não existe opção de desligar
        # (decisão de Alexandre, 2026-12-11).
        values = tuple(values) + self._route_features()
        # Consulta de contrato em observe() (módulo 07): a interface atual
        # precisa continuar idêntica àquela para a qual o cérebro conectado
        # foi construído. Uma flag ligada depois do attach sem expansão do
        # cérebro mudaria o significado das entradas — isso falha alto aqui
        # em vez de reinterpretar pesos silenciosamente. Cérebros legados
        # sem interface não são verificáveis por este caminho.
        brain = getattr(self.agent, "brain", None)
        brain_interface = getattr(brain, "interface", None) if brain is not None else None
        if brain_interface is not None:
            current = self.observation_interface_signature()
            if interface_signature(brain_interface) != current:
                raise RuntimeError(
                    "Interface de observação mudou após a conexão do cérebro "
                    f"(cérebro {interface_signature(brain_interface)[:12]}, "
                    f"atual {current[:12]}); expanda o cérebro e reconecte."
                )
        return tuple(values)

    def _observation_for_step(self) -> tuple[float, ...]:
        """Reaproveita a observação já calculada neste tick, se nada mudou desde então."""
        cached = self._observation_cache
        if cached is not None and cached[0] == self._observation_key():
            return cached[1]
        return self._observe(ingest=False, remember=False)

    @property
    def _enriched_offer_enabled(self) -> bool:
        return self.spatial_chat_decision_enabled and self.spatial_chat_enriched_enabled

    @property
    def extra_input_size(self) -> int:
        """Entradas neurais adicionais além dos sensores: mapa individual e decisão do chat."""
        return (
            (MAP_FEATURE_COUNT if self.individual_map_sensor_enabled else 0)
            + (3 if self.spatial_chat_decision_enabled else 0)
            + (OFFER_CONTEXT_FEATURE_COUNT if self._enriched_offer_enabled else 0)
            + (1 if self.collective_publish_decision_enabled else 0)
            + (STAGNATION_FEATURE_COUNT if self.stagnation_features_enabled else 0)
            + ROUTE_FEATURE_COUNT
        )

    def observation_extra_layout(self) -> tuple[dict[str, Any], ...]:
        """Blocos extras da observação, na ordem em que `_compute_observation`
        os monta. O bloco cooperativo vem primeiro (o codec envolve os valores
        dos sensores); os demais são anexados depois, sempre ao final."""
        layout: list[dict[str, Any]] = []
        if self.cooperative_input_size:
            layout.append({"name": "cooperative", "width": self.cooperative_input_size})
        if self.spatial_chat_decision_enabled:
            layout.append({"name": "spatial_chat_decision", "width": 3})
        if self.individual_map_sensor_enabled:
            layout.append({"name": "individual_map", "width": MAP_FEATURE_COUNT})
        if self._enriched_offer_enabled:
            layout.append({"name": "spatial_offer_context", "width": OFFER_CONTEXT_FEATURE_COUNT})
        if self.collective_publish_decision_enabled:
            layout.append({"name": "collective_publish", "width": 1})
        if self.stagnation_features_enabled:
            layout.append({"name": "stagnation", "width": STAGNATION_FEATURE_COUNT})
        layout.append({"name": "route_planning", "width": ROUTE_FEATURE_COUNT})
        return tuple(layout)

    def observation_interface(self) -> dict[str, Any]:
        """Interface observável deste episódio: contratos de sensores + ação
        + blocos extras. É a identidade semântica da observação que o cérebro
        recebe neste tick."""
        sensors = self.agent.get_component(SensorSuite)
        return build_interface(
            tuple(descriptor.contract for descriptor in sensors.descriptors),
            self.agent.body_profile.resolved_action_contract,
            self.observation_extra_layout(),
        )

    def observation_interface_signature(self) -> str:
        """Assinatura canônica da interface de observação atual."""
        return interface_signature(self.observation_interface())

    def sensor_layout(self) -> list[dict[str, Any]]:
        """Blocos da observação na ordem em que ``_compute_observation`` os monta (nome e tamanho).

        Só descreve; não altera a observação. O leitor deve conferir a soma dos tamanhos com o
        vetor gravado, porque máscara e codec cooperativo podem mudar a dimensão.
        """
        layout = [
            {"name": name, "output_size": size}
            for name, size in self.agent.body_profile.sensor_schema
        ]
        if self.spatial_chat_decision_enabled:
            layout.append({"name": "spatial_chat_decision", "output_size": 3})
        if self.individual_map_sensor_enabled:
            layout.append({"name": "individual_map", "output_size": MAP_FEATURE_COUNT})
        if self._enriched_offer_enabled:
            layout.append({"name": "spatial_offer_context", "output_size": OFFER_CONTEXT_FEATURE_COUNT})
        if self.collective_publish_decision_enabled:
            layout.append({"name": "collective_publish_pending", "output_size": 1})
        if self.stagnation_features_enabled:
            layout.append({"name": "stagnation", "output_size": STAGNATION_FEATURE_COUNT})
        layout.append({"name": "route_planning", "output_size": ROUTE_FEATURE_COUNT})
        return layout

    @property
    def extra_output_size(self) -> int:
        """Saídas extras: aceitar chat, publicar experiência e modo de plano, nessa ordem."""
        return (
            (1 if self.spatial_chat_decision_enabled else 0)
            + (1 if self.collective_publish_decision_enabled else 0)
            + (1 if self.contextual_planning_enabled else 0)
        )

    @property
    def individual_map(self) -> IndividualSpatialMap:
        """Mapa individual (somente leitura por convenção); semeado sob demanda."""
        self._ensure_individual_map_seeded()
        return self._individual_map

    def _secret_cells(self) -> frozenset[tuple[int, int]]:
        """Células ocupadas pelas entidades-alvo dos objetivos da fase.

        É a definição genérica de "célula secreta de objetivo": a célula
        onde B está, qualquer que seja a missão. Essas células nunca podem
        entrar no conhecimento espacial compartilhável/herdável — nem por
        visita, nem por descoberta, nem por oferta de chat, nem por herança
        de registros antigos. A experiência do próprio indivíduo (transições
        em ExperienceStep/learning_memory) não passa por aqui e não é
        afetada: o agente continua sabendo que venceu, só não ganha um
        alfinete no mapa onde B está.
        """
        cached = self._secret_cells_cache
        if cached is None:
            entities = {entity.entity_id: entity for entity in self.phase.entities}
            cells: set[tuple[int, int]] = set()
            for objective in self.phase.objectives.objectives:
                target = entities.get(objective.target_entity_id)
                if target is None:
                    continue
                cells.add(world_to_cell(
                    target.transform.position.x, target.transform.position.y
                ))
            cached = frozenset(cells)
            self._secret_cells_cache = cached
        return cached

    def _secret_semantic_cells(self) -> frozenset[tuple[int, int]]:
        """Células semânticas 1×1 que contêm uma célula secreta de objetivo.

        Fase A: a identidade da descoberta espacial é a célula semântica,
        por isso o portão de segredo também é semântico — publicar a
        célula semântica de B revelaria B na granularidade da descoberta.
        Toda a célula semântica que contém um alvo de objetivo é secreta
        para descobertas; a visita em si continua na experiência do
        próprio indivíduo (ExperienceStep/learning_memory), que não passa
        por aqui.
        """
        return frozenset(
            minicell_to_grid_cell(cell) for cell in self._secret_cells()
        )

    def _goal_semantic_cells(self) -> frozenset[tuple[int, int]]:
        """Células semânticas 1×1 que contêm o ponto final B (Fase B).

        Só os alvos de objetivos REACH que são entidades de chegada
        (``is_goal_entity``) contam: a chave e a porta têm células
        secretas, mas não são B. O conjunto é usado só para detectar o
        evento B_FOUND — entrar na célula de B — e nunca é publicado:
        a célula vai na consequência do registro ``final-point-found``
        na memória coletiva (Fase E), nunca no bus nem na visão do
        agente, e o portão de segredo espacial continua bloqueando a
        publicação da célula em si como descoberta espacial.
        """
        cached = self._goal_semantic_cells_cache
        if cached is None:
            entities = {entity.entity_id: entity for entity in self.phase.entities}
            cells: set[tuple[int, int]] = set()
            for objective in self.phase.objectives.objectives:
                if objective.kind != ObjectiveKind.REACH:
                    continue
                target = entities.get(objective.target_entity_id)
                if target is None or not is_goal_entity(target):
                    continue
                cells.add(
                    minicell_to_grid_cell(
                        world_to_cell(
                            target.transform.position.x,
                            target.transform.position.y,
                        )
                    )
                )
            cached = frozenset(cells)
            self._goal_semantic_cells_cache = cached
        return cached

    def _report_goal_found(self, decision_context_id: str, *, observation: Any, action: Any) -> None:
        """Relata B_FOUND uma única vez por vida (Fase B, +50 na tabela).

        Encontrar ≠ concluir (regra 7): entrar na célula semântica de B
        registra a descoberta da localização; a conclusão (B_ENTERED,
        +100) é outro evento — a ``phase-solution`` na vitória. Os dois
        podem acontecer no mesmo tick (entrar em B com os pré-requisitos
        cumpridos vence no mesmo passo) e continuam sendo dois registros
        distintos. A descoberta não carrega coordenadas em nenhuma parte
        pública: o id é ``final-point-found:<fase>:<revisão>`` (o token
        "goal" é segredo de missão e não pode viajar no id) e a observação
        é a do agente — os sensores ignoram a entidade de chegada, então
        ela não revela B. A célula viaja como parâmetro dedicado
        (Fase E) até a coluna ``spatial_cell_json`` da memória coletiva —
        nunca na consequência, no payload, no bus ou na memória
        individual — e só o episódio (avaliador) a lê de volta por
        ``validated_final_point`` para semear o mapa da população.
        """
        if self._goal_found_reported:
            return
        # Fase G: o funil é diagnóstico do episódio, não da memória
        # coletiva — entrar na célula de B é o marco, com ou sem
        # classificador ligado. Só o RELATO continua a exigi-lo.
        if self._mission_funnel["goal_found_tick"] is None:
            self._mission_funnel["goal_found_tick"] = self.world.tick
        # Experiência própria: o indivíduo ESTÁ em B — o marco é dele,
        # sem depender do classificador nem do coletivo. A célula nunca
        # entra como visita (portão do módulo 04), mas a identidade do
        # marco é conhecimento próprio legítimo.
        position = self.agent.transform.position
        cell = minicell_to_grid_cell(world_to_cell(position.x, position.y))
        self._individual_map.add_landmark(cell, LANDMARK_GOAL)
        if self.discovery_classifier is None or not decision_context_id:
            return
        self._goal_found_reported = True
        self.report_discovery(
            f"final-point-found:{self.phase.phase_id}:{self.phase.revision}",
            context_id=decision_context_id,
            metadata={
                "state": list(observation),
                "action": list(action),
                "consequence": {
                    "event": "final-point-found",
                    "tick": self.world.tick,
                },
            },
            spatial_cell=cell,
        )
        # Se este relato foi a segunda fonte, o registro acabou de
        # validar — a semeadura imediata entrega a célula ao próprio
        # descobridor pelo mesmo canal coletivo dos demais.
        self._seed_validated_final_point()

    def _seed_validated_final_point(self) -> bool:
        """Semeia a célula de B no mapa individual a partir do registro validado (Fase E).

        Retorna True quando a célula passou a ser conhecida (ou já era).
        Só o episódio (avaliador) lê a célula bruta, pela capability do
        avaliador; o mapa recebe só a célula, com origem ``"memory"`` —
        conhecimento espacial, não rota, direção ou vetor. O mapa do
        descobridor continua sem a célula por visita (o portão do módulo
        04 é mantido em ``_record_spatial_visit``); a partilha é o canal
        coletivo, após validação por duas fontes.

        Granularidade: o mapa individual é de MINICÉLULAS (10× por
        célula semântica) — a célula semântica de B é semeada como as
        suas 100 minicélulas. Semear a coordenada semântica diretamente
        marcaria o lugar errado (a minicélula (7, 0) é o mundo (0,7;
        0,0), não a célula (7, 0)).
        """
        collective_memory = getattr(self, "collective_memory", None)
        seed = getattr(collective_memory, "validated_final_point", None)
        if seed is None:
            return False
        try:
            point = seed(
                phase_id=self.phase.phase_id,
                phase_revision=self.phase.revision,
                authorization=self._evaluator_authorization,
            )
        except (ValueError, KeyError):
            return False
        if point is None:
            return False
        # Defesa: o contrato é ``tuple[int, int] | None``. Um valor de
        # outro formato (ex.: mock em teste) não semeia nada — nem
        # célula, nem marco — em vez de falhar dentro do ``range`` ou
        # registrar identidade sobre lixo.
        if (
            not isinstance(point, tuple)
            or len(point) != 2
            or any(
                isinstance(value, bool) or not isinstance(value, int)
                for value in point
            )
        ):
            return False
        if not self._seed_semantic_cell(point):
            return False
        # A célula semeada ganha IDENTIDADE: B validado é um marco, não
        # "conhecido genérico" — é o que permite planejar uma rota até
        # ele. Só existe aqui porque o registro foi validado por duas
        # fontes; antes disso, nenhum marco de B existe em lugar nenhum.
        self.register_validated_landmark(LANDMARK_GOAL, point)
        return True

    def _seed_semantic_cell(self, point: tuple[int, int], *, origin: str = ORIGIN_MEMORY) -> bool:
        """Semeia uma célula semântica (as suas 100 minicélulas) no mapa individual.

        Granularidade: o mapa individual é de MINICÉLULAS (10× por
        célula semântica). Semear a coordenada semântica diretamente
        marcaria o lugar errado (a minicélula (7, 0) é o mundo (0,7;
        0,0), não a célula (7, 0)).

        A origem é a da primeira informação sobre cada minicélula:
        ``"memory"`` para semeadura coletiva validada, ``"chat"`` para
        aceite de oferta (H-G1 — o aceite semeia a célula semântica
        certa, com origem "chat", e não uma única minicélula deslocada).
        """
        cells = (
            (mx, my)
            for mx in range(
                point[0] * MINI_GRID_SUBDIVISIONS,
                (point[0] + 1) * MINI_GRID_SUBDIVISIONS,
            )
            for my in range(
                point[1] * MINI_GRID_SUBDIVISIONS,
                (point[1] + 1) * MINI_GRID_SUBDIVISIONS,
            )
        )
        self._individual_map.add_known_many(cells, origin=origin)
        return True

    def _shared_location_discovery_ids(self) -> tuple[str, ...]:
        """IDs das descobertas de localização compartilhada desta fase.

        Chave (``item-collected`` do item-chave), inimigos
        (``enemy-found``) e armadilhas (``trap-found``) — um registro
        por entidade. B (``final-point-found``) e teleporte
        (``teleporter-link``) têm leitores próprios e não entram aqui.

        A PORTA não entra aqui — deliberadamente (Fase 2): nenhuma
        descoberta de porta (``door-opened``) carrega célula validada
        no coletivo, e a porta é a única entrada do quartinho de B —
        semear a sua localização compartilhada revelaria B por
        adjacência. O marco de porta continua só por experiência
        própria (quem está ao lado dela / quem a abriu), como no
        mapa-branch.
        """
        phase_id = self.phase.phase_id
        revision = self.phase.revision
        discovery_ids: list[str] = []
        for entity in self.phase.entities:
            if entity.entity_type == "key":
                item_key = str(entity.properties.get("key_id") or entity.entity_id)
                discovery_ids.append(
                    f"item-collected:{phase_id}:{revision}:{item_key}"
                )
            elif entity.entity_type == "enemy":
                discovery_ids.append(
                    f"enemy-found:{phase_id}:{revision}:{entity.entity_id}"
                )
            elif entity.entity_type == "trap":
                discovery_ids.append(
                    f"trap-found:{phase_id}:{revision}:{entity.entity_id}"
                )
        return tuple(discovery_ids)

    @staticmethod
    def _landmark_kind_for_discovery_id(discovery_id: str) -> str | None:
        """Tipo do marco de uma descoberta de localização compartilhada.

        Chave → KEY, inimigo → ENEMY, armadilha → TRAP. B e teleporte
        têm caminhos próprios (GOAL via ``_seed_validated_final_point``,
        TELEPORT via ``validated_teleporter_links``) e não passam aqui.
        A porta não tem tipo aqui: não existe descoberta validada de
        porta com localização (ver ``_shared_location_discovery_ids``).
        """
        if discovery_id.startswith("item-collected:"):
            return LANDMARK_KEY
        if discovery_id.startswith("enemy-found:"):
            return LANDMARK_ENEMY
        if discovery_id.startswith("trap-found:"):
            return LANDMARK_TRAP
        return None

    def _seed_validated_shared_locations(self) -> bool:
        """Semeia no mapa individual TODAS as localizações validadas no coletivo.

        Decisão do usuário (2026-12-10): todo o aprendizado é
        compartilhado — B, chave, inimigos, armadilhas e teleporte.
        Cada localização validada por duas fontes entra no mapa como
        célula conhecida (origem ``"memory"``): só a localização, sem
        rota, direção, vetor ou comando — o cérebro recebe a informação
        e decide o que fazer com ela.

        Fase 2 (sensor tipado): a célula semeada ganha também a
        IDENTIDADE do marco, via ``register_validated_landmark`` —
        chave→KEY, inimigo→ENEMY, armadilha→TRAP, pads de
        teleporte→TELEPORT, B→GOAL (este último já vinha por
        ``_seed_validated_final_point``). É a fiação que faltava: o
        tipo da célula compartilhada passa a chegar à decisão pelas
        features de marcos/rota do mapa individual. Sem validação,
        nenhum marco existe — o gancho só é chamado com a célula que
        o leitor coletivo devolveu como validada.

        Inimigos se movem: a célula semeada é a ÚLTIMA localização
        conhecida validada — células antigas permanecem conhecidas (o
        mapa nunca esquece), e a nova é acrescentada. A re-verificação
        periódica (ver ``_route_features``) mantém o mapa
        atualizado durante a vida. O marco antigo do inimigo permanece
        no mapa (o mapa nunca esquece); a última localização é a que
        ganha o marco novo.
        """
        collective_memory = getattr(self, "collective_memory", None)
        if collective_memory is None:
            return False
        seeded = self._seed_validated_final_point()
        location_reader = getattr(
            collective_memory, "validated_discovery_location", None
        )
        if location_reader is not None:
            for discovery_id in self._shared_location_discovery_ids():
                try:
                    point = location_reader(
                        discovery_id=discovery_id,
                        phase_id=self.phase.phase_id,
                        phase_revision=self.phase.revision,
                        authorization=self._evaluator_authorization,
                    )
                except (ValueError, KeyError):
                    continue
                if point is None:
                    continue
                if self._seed_semantic_cell(point):
                    seeded = True
                    kind = self._landmark_kind_for_discovery_id(discovery_id)
                    if kind is not None:
                        self.register_validated_landmark(kind, point)
        links_reader = getattr(
            collective_memory, "validated_teleporter_links", None
        )
        if links_reader is not None:
            try:
                links = links_reader(
                    phase_id=self.phase.phase_id,
                    phase_revision=self.phase.revision,
                    authorization=self._evaluator_authorization,
                )
            except (ValueError, KeyError):
                links = ()
            for source_cell, destination_cell in links or ():
                if self._seed_semantic_cell(source_cell):
                    seeded = True
                    self.register_validated_landmark(LANDMARK_TELEPORT, source_cell)
                if self._seed_semantic_cell(destination_cell):
                    seeded = True
                    self.register_validated_landmark(
                        LANDMARK_TELEPORT, destination_cell
                    )
        return seeded

    def _ensure_individual_map_seeded(self) -> None:
        """Carrega herança, memória própria e chat aceito uma única vez; depois é incremental."""
        if self._individual_map_seeded:
            return
        self._individual_map_seeded = True
        map_id = getattr(self, "spatial_map_id", None)
        for record in self.spatial_map_knowledge:
            payload = record.get("payload", {})
            if not isinstance(payload, dict):
                continue
            if map_id is not None and payload.get("map_id") not in (None, map_id):
                continue
            # A visão já foi filtrada (módulo 04): nenhuma coordenada aqui
            # é secreta. A extração única (módulo 11) semeia também células
            # herdadas em formatos alternativos (block_id "x:y", cell como
            # lista/string, knowledge_key) — antes só o dicionário
            # {"x", "y"} semeava, e o conhecimento legítimo se perdia.
            # O quadro do registro decide a semeadura (H-G1): um registro
            # semântico (aceite via chat) expande nas 100 minicélulas da
            # célula; um registro minicélula (visita) semeia a minicélula.
            for cell in _extract_cell_coordinates(payload):
                if _record_frame(
                    knowledge_key=record.get("knowledge_key"), payload=payload
                ) == "semantic":
                    self._seed_semantic_cell(cell)
                else:
                    self._individual_map.add_known(cell)
        # H-G10: paredes inferidas herdadas (registros "inferred-wall")
        # semeiam o mapa do filho no nascimento, com o mesmo filtro de
        # segredo (célula secreta ou adjacente a ela) aplicado de novo
        # aqui, em profundidade. ``add_wall`` é idempotente: a
        # transferência já as aplicou no ``breed``; este caminho cobre
        # heranças montadas sem ``transfer_inheritance``.
        secret_semantic = self._secret_semantic_cells()
        for inherited in getattr(self, "inherited_knowledge", ()):
            if getattr(inherited, "kind", None) != INFERRED_WALL_KIND:
                continue
            payload = (
                inherited.payload
                if isinstance(getattr(inherited, "payload", None), dict)
                else None
            )
            for cell in _extract_cell_coordinates(payload):
                if _wall_is_secret_or_adjacent(
                    cell, secret_semantic_cells=secret_semantic
                ):
                    continue
                self._individual_map.add_wall(cell)
        # Fase E: a célula de B, quando já validada pela população, é
        # semeada aqui também (origem "memory") — o nascimento seguinte
        # já conhece B sem precisar redescobri-lo. O mesmo vale para
        # todas as localizações compartilhadas (chave, inimigos,
        # armadilhas, teleporte): ver _seed_validated_shared_locations.
        self._final_point_check_tick = self.world.tick
        self._seed_validated_shared_locations()

    def _recheck_validated_locations(self) -> None:
        """Re-verifica as localizações validadas no coletivo, no máximo
        1× a cada FINAL_POINT_RECHECK_TICKS ticks (H-G4).

        Fase E: a célula de B validada durante esta vida é re-verificada
        — dentro da mesma geração, só quem ainda relata descobertas a
        recebe em vida; os demais a recebem no nascimento seguinte. O
        mesmo vale para as demais localizações compartilhadas (chave,
        inimigos, armadilhas, teleporte) — em particular a do inimigo,
        que se move e cuja última localização conhecida é re-semeada.

        H-G4: esta re-verificação vivia em ``_individual_map_features``,
        chamada só com o sensor de mapa ligado (aprendizagem individual).
        Vive agora aqui, chamada por ``_route_features`` — bloco sempre
        ligado — de modo que o vivo recebe localizações validadas em vida
        independentemente da flag de aprendizagem individual. Frequência
        (25 ticks) e conteúdo semeado não mudam; o portão em memória
        garante que fora da janela não há consulta ao coletivo.
        """
        if self.world.tick - self._final_point_check_tick >= FINAL_POINT_RECHECK_TICKS:
            self._final_point_check_tick = self.world.tick
            self._seed_validated_shared_locations()

    def _individual_map_features(self) -> tuple[float, ...]:
        self._ensure_individual_map_seeded()
        position = self.agent.transform.position
        return self._individual_map.features(
            position.x * MINI_GRID_SUBDIVISIONS,
            position.y * MINI_GRID_SUBDIVISIONS,
        )

    def _stagnation_features(self) -> tuple[float, ...]:
        """Estagnação como contexto neural (Fase C, 4 entradas).

        O sinal é o do tick anterior (``stagnation_signal``): o cérebro
        decide o próximo passo sabendo o que aconteceu no último — tempo
        na mesma célula semântica, passos sem progresso líquido, colisões
        seguidas e se houve progresso. Nenhuma entrada carrega posição,
        coordenada ou direção: só contadores normalizados e um binário de
        progresso. Não há punição aqui — o sinal chega ao cérebro para
        que ele aprenda; a inatividade continua sendo cobrada só pelo
        mecanismo próprio (ver step()).
        """
        signal = self.stagnation_signal
        return (
            min(1.0, signal["ticks_in_current_cell"] / STAGNATION_CELL_LIMIT_TICKS),
            min(1.0, signal["stationary_steps"] / STAGNATION_STATIONARY_LIMIT_TICKS),
            min(1.0, signal["consecutive_collision_ticks"] / STAGNATION_COLLISION_LIMIT_TICKS),
            1.0 if signal["kind"] in ("moving", "interacting") else 0.0,
        )

    # ------------------------------------------------------- mapa navegável
    def register_validated_landmark(
        self, kind: str, cell: tuple[int, int]
    ) -> bool:
        """Registra um marco de conhecimento VALIDADO compartilhado.

        Gancho para a semeadura coletiva: quem chama já validou (duas
        fontes) — aqui só se registra a identidade no mapa DESTE
        indivíduo. Nunca é chamado antes da validação: B só chega por
        ``_seed_validated_final_point``; chave/inimigo/armadilha/
        teleporte, pela semeadura de localizações validadas
        (``_seed_validated_shared_locations``, Fase 2). Devolve se era novo.
        """
        cols = max(int(self.phase.world_width), 1)
        rows = max(int(self.phase.world_height), 1)
        if not (0 <= cell[0] < cols and 0 <= cell[1] < rows):
            raise ValueError(f"Marco validado fora da grade: {cell!r}.")
        return self._individual_map.add_landmark(cell, kind)

    def _semantic_cell_of_entity(self, entity_id: str) -> tuple[int, int] | None:
        """Célula semântica (quadro do motor) de uma entidade da fase, ou None."""
        for entity in self.phase.entities:
            if entity.entity_id != entity_id:
                continue
            return minicell_to_grid_cell(
                world_to_cell(
                    entity.transform.position.x, entity.transform.position.y
                )
            )
        return None

    def _route_candidates(self) -> tuple[tuple[str, tuple[int, int]], ...]:
        """Alvos da rota própria, em ordem de prioridade, do mapa DESTE indivíduo.

        B primeiro; a porta como passagem quando B é inalcançável; a
        chave quando ainda não foi coletada nesta vida (com a chave no
        bolso, voltar até ela não faz sentido). Só marcos legítimos
        entram aqui — sem marco de B, não há rota para B.
        """
        spatial = self.individual_map
        candidates: list[tuple[str, tuple[int, int]]] = []
        for kind in ROUTE_TARGET_PRIORITY:
            if (
                kind == LANDMARK_KEY
                and self._mission_funnel["key_collected_tick"] is not None
            ):
                continue
            for cell in sorted(spatial.landmark_cells(kind)):
                candidates.append((kind, cell))
        return tuple(candidates)

    def _current_route(self) -> Route | None:
        """Rota própria vigente neste tick (cache por tick; None sem rota)."""
        tick = self.world.tick
        if self._route_cache_tick == tick:
            return self._route_cache
        self._route_cache_tick = tick
        start = minicell_to_grid_cell(self._agent_cell())
        cols = max(int(self.phase.world_width), 1)
        rows = max(int(self.phase.world_height), 1)
        self._route_cache = plan_route(
            start=start,
            candidates=self._route_candidates(),
            walls=self.individual_map.walls(),
            cols=cols,
            rows=rows,
        )
        return self._route_cache

    def _route_features(self) -> tuple[float, ...]:
        """12 entradas ao final da observação: 8 de marcos + 4 da rota própria.

        Os marcos são só os que este indivíduo conhece de forma legítima;
        sem marco, o bloco direcional é zero — nenhuma direção
        privilegiada vaza. A rota é a busca DESTE agente sobre o SEU mapa
        (paredes inferidas por ele, desconhecido otimista); o cérebro
        recebe a proposta (existe? direção do próximo waypoint? quanto
        falta?) e decide a cada passo se a segue.

        H-G4: a re-verificação periódica das localizações validadas
        (``_recheck_validated_locations``, 1× a cada 25 ticks) vive
        aqui — este bloco é sempre ligado, por isso o vivo recebe em
        vida um B validado por outros mesmo com a aprendizagem
        individual desligada.
        """
        self._ensure_individual_map_seeded()
        self._recheck_validated_locations()
        semantic_cell = minicell_to_grid_cell(self._agent_cell())
        landmark_values = self._individual_map.landmark_features(semantic_cell)
        route = self._current_route()
        if route is None:
            return landmark_values + (0.0, 0.0, 0.0, 0.0)
        waypoint = route.next_waypoint
        if waypoint is None:
            return landmark_values + (1.0, 0.0, 0.0, 0.0)
        dx, dy = waypoint_direction(current=semantic_cell, waypoint=waypoint)
        cols = max(int(self.phase.world_width), 1)
        rows = max(int(self.phase.world_height), 1)
        remaining = min(len(route) / max(cols + rows, 1), 1.0)
        return landmark_values + (1.0, dx, dy, remaining)

    def _infer_wall_from_blocked_move(
        self, action: tuple[float, ...], displacement: tuple[float, float]
    ) -> tuple[int, int] | None:
        """Célula semântica bloqueada, inferida de uma colisão com comando.

        Um eixo conta como bloqueado quando o comando é forte (|ação| >=
        0,3) e o deslocamento nele é ~nulo (< 0,02). Sem comando de
        movimento, ou sem eixo bloqueado, não há inferência (a colisão
        pode ser outra entidade empurrando este indivíduo). A célula é a
        vizinha na direção do comando, nos eixos bloqueados — provisória:
        entrar nela depois desmarca a parede. Fora da grade, não há o que
        marcar (borda do mundo).
        """
        if not has_movement_command(action):
            return None
        ax, ay = float(action[0]), float(action[1])
        dx, dy = float(displacement[0]), float(displacement[1])
        blocked_x = abs(ax) >= 0.3 and abs(dx) < 0.02
        blocked_y = abs(ay) >= 0.3 and abs(dy) < 0.02
        if not blocked_x and not blocked_y:
            return None
        cell = minicell_to_grid_cell(self._agent_cell())
        wall = (
            cell[0] + (1 if ax > 0 else -1 if ax < 0 else 0) if blocked_x else cell[0],
            cell[1] + (1 if ay > 0 else -1 if ay < 0 else 0) if blocked_y else cell[1],
        )
        cols = max(int(self.phase.world_width), 1)
        rows = max(int(self.phase.world_height), 1)
        if not (0 <= wall[0] < cols and 0 <= wall[1] < rows):
            return None
        return wall

    def attach_cooperative_codec(self, codec: "CooperativeDecisionCodec") -> None:
        if codec.member_id != self.agent_id:
            raise ValueError("Codec cooperativo pertence a outro indivíduo.")
        if codec.local_input_size != len(self.agent.observe(self.world)):
            raise ValueError("Codec cooperativo possui dimensão sensorial incompatível.")
        if codec.action_size != self.agent.action_size:
            raise ValueError("Codec cooperativo possui dimensão de ação incompatível.")
        self.cooperative_codec = codec

    @property
    def penalty_regime(self) -> str:
        """Regime operacional; a penalidade de -30 nunca é ativada por visitas."""
        return self._penalty_regime

    @penalty_regime.setter
    def penalty_regime(self, value: str) -> None:
        if value not in PENALTY_REGIMES:
            raise ValueError(f"penalty_regime deve ser um de {PENALTY_REGIMES}.")
        self._penalty_regime = value

    @property
    def collective_communication_enabled(self) -> bool:
        """Atalho legado: publica e recebe de forma contínua."""
        return self.collective_publish_enabled and self.collective_receive_mode == "continuous"

    @collective_communication_enabled.setter
    def collective_communication_enabled(self, value: bool) -> None:
        self.collective_publish_enabled = bool(value)
        self.collective_receive_mode = "continuous" if value else "off"

    @property
    def collective_receive_mode(self) -> str:
        """Recebimento do chat: ``off`` (nunca ingere em vida), ``continuous``
        (ingere antes de cada observação/decisão) ou ``batch`` (ingere em
        lote 1× por tick, no fechamento do ciclo — fim do step() — para a
        PRÓXIMA decisão; ver C-B8(i))."""
        return self._collective_receive_mode

    @collective_receive_mode.setter
    def collective_receive_mode(self, value: str) -> None:
        if value not in COLLECTIVE_RECEIVE_MODES:
            raise ValueError(f"collective_receive_mode deve ser um de {COLLECTIVE_RECEIVE_MODES}.")
        self._collective_receive_mode = value

    def step(self, action: tuple[float, float]) -> bool:
        if self.status != "running":
            return False
        decision_observation = self._last_decision_observation
        self._last_decision_observation = None
        if decision_observation is not None and decision_observation[0] == self.world.tick:
            # A decisão pode consumir uma publicação pendente e invalidar o cache
            # no mesmo tick. A entrada usada pelo cérebro continua sendo a fonte
            # da transição, do trace e da experiência persistida.
            observation = decision_observation[1]
        else:
            observation = self._observation_for_step()
        decision_context_id = (
            self._last_decision_context_id
            if self._last_decision_context_id is not None
            else self.resolve_memory_context(observation)
        )
        self._last_decision_context_id = None
        pending_action = self._pending_action_identity
        # Só correlaciona a mesma tupla devolvida por decide(); valores iguais não
        # provam que uma ação externa veio daquela decisão.
        if (
            pending_action is not None
            and pending_action[0] == self.world.tick
            and pending_action[1] is action
        ):
            _, _, decision_id, action_id, action_source = pending_action
        else:
            decision_id = None
            action_id = self._new_action_id()
            action_source = None
        self._pending_action_identity = None
        previous_position = self.agent.transform.position
        previous_score = self.score_tracker.score
        self.world.begin_step()
        self.agent.act(action, self.config.fixed_delta_seconds)
        self.scenario.update(self.world, self.config.fixed_delta_seconds)
        self.physics.update(self.world, self.config.fixed_delta_seconds)
        self.objectives.update(self.world, self.config.fixed_delta_seconds)
        self.recorder.record_observation(
            tick=self.world.tick,
            individual_id=self.agent_id,
            values=observation,
        )
        self.recorder.record_action(
            tick=self.world.tick,
            individual_id=self.agent_id,
            values=action,
            decision_id=decision_id,
            action_id=action_id,
            source=action_source,
        )
        self.world.finish_step()
        # Fase A (corrida de 1 tick na morte, forense 12×12 módulo 06 §3.8):
        # o ``entity.died`` emitido neste tick só fica visível após
        # ``finish_step`` — finalizá-lo aqui, no mesmo tick, evita que o
        # episódio fique "running" para sempre (o membro sai de
        # ``active_members`` no mesmo tick, pois ``metrics.deaths > 0``, e
        # o tick N+1 nunca chega pelo fluxo oficial). Se houve morte, o
        # evento ``phase.failed`` emitido pela finalização é despachado no
        # mesmo tick, como nos ramos de timeout abaixo.
        if self.objectives.finalize_pending_death(self.world):
            # Despacha o ``phase.failed`` emitido pela finalização para que
            # ele entre no registro do tick (o gravador é assinante do
            # barramento). NÃO consumir aqui: ``ScoreTracker.consume``
            # deduz por sequência, e consumir o evento posterior primeiro
            # faria o ``entity.died`` (de sequência menor) ser ignorado
            # pelo consumo principal abaixo — a morte perderia o −1 e o
            # ``metrics.deaths``. O consumo principal vem logo depois.
            self.world.dispatch_reported_events(
                allowed_access=_EVALUATOR_ACCESS,
                authorization=self._evaluator_authorization,
            )
        self.score_tracker.consume(self._evaluator_events(), self.world)
        previous_cell = world_to_cell(previous_position.x, previous_position.y)
        current_position = self.agent.transform.position
        current_cell = world_to_cell(current_position.x, current_position.y)
        # Novidade para o indivíduo é medida antes de registrar a visita no mapa individual.
        individual_cell_was_unknown = (
            current_cell != previous_cell
            and not self.individual_map.knows(current_cell)
        )
        planning_novel_cell = self.contextual_planning_enabled and individual_cell_was_unknown
        # Estagnação observável (Fase A): ticks seguidos na mesma célula
        # semântica 1×1. Atravessar uma célula a 0,1 unidade/tick leva no
        # máximo ~15 ticks (diagonal); o sinal usa 20 como limite
        # conservador (ver ``stagnation_signal``).
        semantic_cell = minicell_to_grid_cell(current_cell)
        if semantic_cell == self._current_grid_cell:
            self._ticks_in_current_grid_cell += 1
        else:
            self._current_grid_cell = semantic_cell
            self._ticks_in_current_grid_cell = 1
        if current_cell != previous_cell:
            visit_count = self._cell_entry_counts.get(current_cell, 0) + 1
            self._cell_entry_counts[current_cell] = visit_count
            self._record_spatial_visit(previous_cell, current_cell)
            # Uma célula nova para a população rende +2 somente ao primeiro descobridor.
            # A célula-objetivo não é descoberta coletiva: entrar em B não
            # pode publicar a célula de B na memória coletiva (módulo 04).
            # Fase A: a IDENTIDADE da descoberta é a célula semântica 1×1,
            # não a minicélula — a minicélula continua sendo a unidade de
            # movimento e do mapa individual, mas uma mesma área não pode
            # gerar recompensas artificiais por subdivisão (no experimento
            # 12×12, 106 descobertas em 12 células fizeram o score 142).
            # O portão de segredo é semântico pelo mesmo motivo: publicar
            # a célula semântica de B revelaria B na granularidade da
            # descoberta.
            previous_semantic_cell = minicell_to_grid_cell(previous_cell)
            if (
                self.discovery_classifier is not None
                and decision_context_id
                and semantic_cell not in self._secret_semantic_cells()
            ):
                cell_x, cell_y = semantic_cell
                self.report_discovery(
                    f"spatial-cell:{cell_x}:{cell_y}",
                    context_id=decision_context_id,
                    metadata={
                        "state": list(observation),
                        "action": list(action),
                        "consequence": {
                            "event": "spatial-cell-entered",
                            "cell": {"x": cell_x, "y": cell_y},
                            "previous_cell": {"x": previous_semantic_cell[0], "y": previous_semantic_cell[1]},
                            "tick": self.world.tick,
                        },
                    },
                    # Fase 1 (chat dos vivos): a célula viaja como parâmetro
                    # dedicado até a coluna spatial_cell_json da memória
                    # coletiva — nunca no payload — para que a descoberta,
                    # depois de validada por duas fontes, vire oferta de
                    # mapa aos vivos. Células secretas nem chegam aqui.
                    spatial_cell=semantic_cell,
                )
            # Uma terceira entrada não prova repetição improdutiva. A
            # penalidade de -30 permanece suspensa; a repetição contextual
            # comprovada é avaliada exclusivamente pela D9.
        # Fase B (B_FOUND): entrar na célula semântica de B é achar o
        # ponto final — evento distinto da conclusão. Não depende de a
        # fase já estar vencida: com os pré-requisitos por cumprir, o
        # agente pode entrar na célula de B sem vencer (encontrou, não
        # concluiu); com eles cumpridos, a vitória é decidida no mesmo
        # passo e os dois eventos são registrados juntos, separados.
        if (
            not self._goal_found_reported
            and semantic_cell in self._goal_semantic_cells()
        ):
            self._report_goal_found(
                decision_context_id, observation=observation, action=action
            )
        # Fase E (enemy-found): um inimigo a <= ENEMY_FOUND_DISTANCE do
        # agente é descoberto — primeira vez por vida e por inimigo
        # (+2 na tabela, uma única vez por descoberta global). Sem dano
        # por contato: é o comportamento atual, não um bug — a descoberta
        # registra a existência do inimigo, não o combate.
        if self.discovery_classifier is not None and decision_context_id:
            agent_position = self.agent.transform.position
            for enemy in self.world.entities:
                if not enemy.enabled or enemy.entity_type != "enemy":
                    continue
                if enemy.entity_id in self._enemies_seen:
                    continue
                offset = enemy.transform.position - agent_position
                if hypot(offset.x, offset.y) > ENEMY_FOUND_DISTANCE:
                    continue
                self._enemies_seen.add(enemy.entity_id)
                # Localização compartilhada (decisão 2026-12-10): a célula
                # do inimigo é a ÚLTIMA localização conhecida — inimigos
                # se movem; o registro guarda a observação mais recente
                # (o instante/geração vive na evidência). Só a célula,
                # sem rota, direção ou vetor.
                self.report_discovery(
                    f"enemy-found:{self.phase.phase_id}:{self.phase.revision}:{enemy.entity_id}",
                    context_id=decision_context_id,
                    metadata={
                        "state": list(observation),
                        "action": list(action),
                        "consequence": {
                            "event": "enemy-found",
                            "enemy_id": enemy.entity_id,
                            "tick": self.world.tick,
                        },
                    },
                    spatial_cell=minicell_to_grid_cell(
                        world_to_cell(
                            enemy.transform.position.x, enemy.transform.position.y
                        )
                    ),
                )
                # Se este relato foi a segunda fonte, o registro acabou
                # de validar — a semeadura imediata entrega a célula ao
                # próprio descobridor pelo mesmo canal coletivo dos demais.
                self._seed_validated_shared_locations()
        # Marcos de inimigo por experiência própria (padrão Fase G: o
        # marco é diagnóstico, só o RELATO depende do classificador):
        # um inimigo ao alcance de visão é um marco na última localização
        # conhecida dele. Inimigos se movem — o marco pode desatualizar.
        agent_position = self.agent.transform.position
        for enemy in self.world.entities:
            if not enemy.enabled or enemy.entity_type != "enemy":
                continue
            offset = enemy.transform.position - agent_position
            if hypot(offset.x, offset.y) > ENEMY_FOUND_DISTANCE:
                continue
            enemy_cell = minicell_to_grid_cell(
                world_to_cell(
                    enemy.transform.position.x, enemy.transform.position.y
                )
            )
            self._individual_map.add_landmark(enemy_cell, LANDMARK_ENEMY)
        # Fase E (funil da missão): chegada à porta é a célula
        # semanticamente vizinha à porta (vizinhança-8, incluindo as
        # diagonais — o agente pode chegar na diagonal e abrir a porta
        # a 1,5 de distância sem nunca ocupar uma célula ortogonal) com
        # a porta destrancada; travessia é a célula do agente == célula
        # da porta com a porta aberta. Coletou ≠ abriu ≠ chegou ≠
        # atravessou.
        if self._door_cells:
            if (
                self._mission_funnel["door_approached_tick"] is None
                and self._mission_funnel["door_unlocked_tick"] is not None
                and any(
                    max(
                        abs(door_cell[0] - semantic_cell[0]),
                        abs(door_cell[1] - semantic_cell[1]),
                    ) == 1
                    for door_cell in self._door_cells
                )
            ):
                self._mission_funnel["door_approached_tick"] = self.world.tick
                # Experiência própria: estou ao lado da porta — o marco é
                # meu (só as células adjacentes a mim, não "a porta" em
                # abstrato).
                for door_cell in self._door_cells:
                    if (
                        max(
                            abs(door_cell[0] - semantic_cell[0]),
                            abs(door_cell[1] - semantic_cell[1]),
                        )
                        == 1
                    ):
                        self._individual_map.add_landmark(door_cell, LANDMARK_DOOR)
            if (
                self._mission_funnel["door_crossed_tick"] is None
                and self._mission_funnel["door_opened_tick"] is not None
                and semantic_cell in self._door_cells
            ):
                self._mission_funnel["door_crossed_tick"] = self.world.tick
        if self.contextual_planning_enabled:
            self._assess_planning(
                action, previous_cell, current_cell, planning_novel_cell
            )
        # Interações bem-sucedidas com itens são descobertas semânticas próprias:
        # não dependem da conclusão da fase nem da sobrevivência posterior do agente.
        # Fase G: o funil é diagnóstico do episódio, não da memória
        # coletiva — os marcos são registrados mesmo sem classificador
        # ligado; só o RELATO da descoberta continua a exigi-lo. Sem
        # isto, uma corrida sem memória coletiva relatava "nada
        # aconteceu" apesar de a missão progredir (itens coletados,
        # porta aberta). O laço é único: o marco é incondicional e o
        # relato é o que é condicionado.
        for event in self._evaluator_events():
            if (
                event.name != "item.collected"
                or event.payload.get("agent_id") != self.agent_id
            ):
                continue
            item_id = str(event.payload.get("item_id") or "unknown-item")
            item_key = str(event.payload.get("key_id") or item_id)
            # Fase E (funil): a chave coletada é o primeiro marco —
            # só conta quando o item é uma chave da fase.
            if (
                self._mission_funnel["key_collected_tick"] is None
                and item_id in self._key_entity_ids
            ):
                self._mission_funnel["key_collected_tick"] = self.world.tick
                # Experiência própria: peguei a chave AQUI — o marco é
                # meu, sem depender do classificador nem do coletivo.
                key_cell = self._semantic_cell_of_entity(item_id)
                if key_cell is not None:
                    self._individual_map.add_landmark(key_cell, LANDMARK_KEY)
            if self.discovery_classifier is None or not decision_context_id:
                continue
            # Localização compartilhada (decisão 2026-12-10): quando a
            # chave é descoberta, a sua localização entra no conhecimento
            # compartilhado como a de B — "tal local tem tal item". Só a
            # célula (a da entidade-chave, não a do agente), sem rota,
            # direção, vetor ou comando: cada um decide se vai buscá-la.
            key_cell = (
                self._semantic_cell_of_entity(item_id)
                if item_id in self._key_entity_ids
                else None
            )
            self.report_discovery(
                f"item-collected:{self.phase.phase_id}:{self.phase.revision}:{item_key}",
                context_id=decision_context_id,
                metadata={
                    "state": list(observation),
                    "action": list(action),
                    "consequence": {
                        "event": "item.collected",
                        "item_id": item_id,
                        "item_key": item_key,
                        "tick": self.world.tick,
                    },
                },
                spatial_cell=key_cell,
            )
            # Se este relato foi a segunda fonte, o registro acabou de
            # validar — a semeadura imediata entrega a célula ao próprio
            # descobridor pelo mesmo canal coletivo dos demais.
            if key_cell is not None:
                self._seed_validated_shared_locations()
        # Localização compartilhada (decisão 2026-12-10): uma armadilha
        # é descoberta quando o agente a dispara (contato) — primeira
        # vez por vida e por armadilha. Armadilhas são fixas: a primeira
        # célula relatada vence. Só a célula, sem rota, direção ou vetor.
        if self.discovery_classifier is not None and decision_context_id:
            for event in self._evaluator_events():
                if (
                    event.name != "trap.triggered"
                    or event.payload.get("agent_id") != self.agent_id
                ):
                    continue
                trap_id = str(event.payload.get("entity_id") or "unknown-trap")
                if trap_id in self._traps_seen:
                    continue
                self._traps_seen.add(trap_id)
                trap_cell = self._semantic_cell_of_entity(trap_id)
                self.report_discovery(
                    f"trap-found:{self.phase.phase_id}:{self.phase.revision}:{trap_id}",
                    context_id=decision_context_id,
                    metadata={
                        "state": list(observation),
                        "action": list(action),
                        "consequence": {
                            "event": "trap-found",
                            "trap_id": trap_id,
                            "tick": self.world.tick,
                        },
                    },
                    spatial_cell=trap_cell,
                )
                # Se este relato foi a segunda fonte, o registro acabou
                # de validar — a semeadura imediata entrega a célula ao
                # próprio descobridor pelo mesmo canal coletivo dos demais.
                if trap_cell is not None:
                    self._seed_validated_shared_locations()
        for event in self._evaluator_events():
            if (
                event.name != "door.opened"
                or event.payload.get("actor_entity_id") != self.agent_id
            ):
                continue
            door_id = str(event.payload.get("entity_id") or "unknown-door")
            # Fase E (funil): a porta aberta é outro marco — distinto
            # de destrancada, de chegada e de travessia. Fase G: o marco
            # é diagnóstico e não depende da memória coletiva.
            if self._mission_funnel["door_opened_tick"] is None:
                self._mission_funnel["door_opened_tick"] = self.world.tick
                # Experiência própria: EU abri esta porta — o marco é meu.
                door_cell = self._semantic_cell_of_entity(door_id)
                if door_cell is not None:
                    self._individual_map.add_landmark(door_cell, LANDMARK_DOOR)
            if self.discovery_classifier is None or not decision_context_id:
                continue
            self.report_discovery(
                f"door-opened:{self.phase.phase_id}:{self.phase.revision}:{door_id}",
                context_id=decision_context_id,
                metadata={
                    "state": list(observation),
                    "action": list(action),
                    "consequence": {
                        "event": "door.opened",
                        "door_id": door_id,
                        "tick": self.world.tick,
                    },
                },
            )
        if self.discovery_classifier is not None and decision_context_id:
            for event in self._evaluator_events():
                if (
                    event.name != "entity.activated"
                    or event.payload.get("actor_entity_id") != self.agent_id
                ):
                    continue
                target_id = str(event.payload.get("entity_id") or "unknown-entity")
                self.report_discovery(
                    f"entity-activated:{self.phase.phase_id}:{self.phase.revision}:{target_id}",
                    context_id=decision_context_id,
                    metadata={
                        "state": list(observation),
                        "action": list(action),
                        "consequence": {
                            "event": "entity.activated",
                            "entity_id": target_id,
                            "tick": self.world.tick,
                        },
                    },
                )
        # Fase E (item-used): destrancar a porta com a chave é USAR o
        # item (+3 na tabela, uma única vez por chave e por vida). O
        # produtor é o evento door.unlocked — a transição própria do
        # destrancar, distinta da abertura. Fase G: o marco do funil é
        # diagnóstico e não depende da memória coletiva; só o relato é
        # condicionado (e a dedup por chave continua a valer para ele).
        for event in self._evaluator_events():
            if (
                event.name != "door.unlocked"
                or event.payload.get("actor_entity_id") != self.agent_id
            ):
                continue
            key_id = str(event.payload.get("key_id") or "unknown-key")
            if self._mission_funnel["door_unlocked_tick"] is None:
                self._mission_funnel["door_unlocked_tick"] = self.world.tick
            if self.discovery_classifier is None or not decision_context_id:
                continue
            if key_id in self._items_used_reported:
                continue
            self._items_used_reported.add(key_id)
            self.report_discovery(
                f"item-used:{self.phase.phase_id}:{self.phase.revision}:{key_id}",
                context_id=decision_context_id,
                metadata={
                    "state": list(observation),
                    "action": list(action),
                    "consequence": {
                        "event": "door.unlocked",
                        "key_id": key_id,
                        "door_id": str(event.payload.get("entity_id") or "unknown-door"),
                        "tick": self.world.tick,
                    },
                },
            )
        # Fase E (teleporter-link): a ligação é UMA descoberta por par
        # de pads (ids ordenados — as duas direções são o mesmo registro),
        # sem valor na tabela: só conhecimento, sem claim. A consequência
        # carrega origem/destino/tick — a relação aprendida, não a rota.
        if self.discovery_classifier is not None and decision_context_id:
            for event in self._evaluator_events():
                if (
                    event.name != "entity.teleported"
                    or event.payload.get("entity_id") != self.agent_id
                ):
                    continue
                source = str(event.payload.get("source_entity_id") or "unknown-source")
                destination = str(event.payload.get("destination_entity_id") or "unknown-destination")
                link_id = "-".join(sorted((source, destination)))
                # Métricas de teleporte (uso ≠ útil ≠ seguro): o uso é
                # contado aqui; "para região desconhecida" usa o fato de
                # a célula de destino ser nova para o indivíduo NESTE
                # tick (medido antes do registro da visita).
                self._teleport_uses += 1
                if individual_cell_was_unknown:
                    self._teleport_uses_to_unknown_region += 1
                self._last_teleport_tick = self.world.tick
                # Localização compartilhada (decisão 2026-12-10): a
                # LIGAÇÃO entre os dois pads é o aprendizado — as duas
                # células viajam juntas (spatial_link), sem rota,
                # direção, vetor ou comando.
                source_cell = self._semantic_cell_of_entity(source)
                destination_cell = self._semantic_cell_of_entity(destination)
                spatial_link = (
                    (source_cell, destination_cell)
                    if source_cell is not None and destination_cell is not None
                    else None
                )
                self.report_discovery(
                    f"teleporter-link:{self.phase.phase_id}:{self.phase.revision}:{link_id}",
                    context_id=decision_context_id,
                    metadata={
                        "state": list(observation),
                        "action": list(action),
                        "consequence": {
                            "event": "entity.teleported",
                            "source": source,
                            "destination": destination,
                            "tick": self.world.tick,
                        },
                    },
                    spatial_link=spatial_link,
                )
                # Se este relato foi a segunda fonte, o registro acabou
                # de validar — a semeadura imediata entrega os dois pads
                # ao próprio descobridor pelo mesmo canal dos demais.
                if spatial_link is not None:
                    self._seed_validated_shared_locations()
        # Marcos de teleporte e de armadilha por experiência própria
        # (padrão Fase G: o marco é diagnóstico, só o RELATO depende do
        # classificador). O indivíduo USOU a ligação — os dois pads são
        # marcos dele. A armadilha que ele DISPAROU é um marco na célula
        # dela. Nenhum dos dois relata descoberta aqui: sem mudança de
        # pontuação, só identidade no mapa próprio.
        for event in self._evaluator_events():
            if (
                event.name != "entity.teleported"
                or event.payload.get("entity_id") != self.agent_id
            ):
                continue
            for entity_id in (
                str(event.payload.get("source_entity_id") or ""),
                str(event.payload.get("destination_entity_id") or ""),
            ):
                pad_cell = (
                    self._semantic_cell_of_entity(entity_id) if entity_id else None
                )
                if pad_cell is not None:
                    self._individual_map.add_landmark(pad_cell, LANDMARK_TELEPORT)
        for event in self._evaluator_events():
            if (
                event.name != "trap.triggered"
                or event.payload.get("agent_id") != self.agent_id
            ):
                continue
            trap_id = str(event.payload.get("entity_id") or "")
            trap_cell = (
                self._semantic_cell_of_entity(trap_id) if trap_id else None
            )
            if trap_cell is not None:
                self._individual_map.add_landmark(trap_cell, LANDMARK_TRAP)
        if self.discovery_classifier is not None and decision_context_id and self.objectives.phase_state != "won":
            for event in self._evaluator_events():
                if (
                    event.name == "objective.completed"
                    and event.payload.get("agent_id") == self.agent_id
                ):
                    objective_id = str(event.payload["objective_id"])
                    self.report_discovery(
                        f"objective-completion:{self.phase.phase_id}:{self.phase.revision}:{objective_id}",
                        context_id=decision_context_id,
                        metadata={
                            "state": list(observation),
                            "action": list(action),
                            "consequence": {
                                "event": "objective.completed",
                                "objective_id": objective_id,
                                "tick": self.world.tick,
                            },
                        },
                    )
        # O próximo ``observe()`` do runner lê o chat; aqui só se calculam os sensores.
        next_observation = self._observe(ingest=False, remember=False)
        displacement = self.agent.transform.position - previous_position
        self.last_action = tuple(float(value) for value in action)
        self.last_displacement = (float(displacement.x), float(displacement.y))
        distance = (displacement.x * displacement.x + displacement.y * displacement.y) ** 0.5
        relevant_interaction = any(
            event.name in {
                "item.collected",
                "door.opened",
                "entity.activated",
                "objective.completed",
            }
            and (
                event.payload.get("agent_id") == self.agent_id
                or event.payload.get("actor_entity_id") == self.agent_id
            )
            for event in self._evaluator_events()
        )
        # Estagnação observável (Fase A): contadores só de leitura, sem
        # efeito em score, observação ou ação. A colisão é lida dos eventos
        # do tick (mesma fonte do ContactSensor).
        self._last_tick_relevant_interaction = relevant_interaction
        self._last_tick_collided = any(
            event.name == "collision.resolved"
            and self.agent_id in {event.payload.get("entity_a"), event.payload.get("entity_b")}
            for event in self._evaluator_events()
        )
        if self._last_tick_collided:
            self._consecutive_collision_ticks += 1
        else:
            self._consecutive_collision_ticks = 0
        # Mapa navegável: colisão com comando é parede inferida por ESTE
        # indivíduo — a única fonte de obstáculos do mapa próprio. Sem
        # comando, ou sem eixo bloqueado, não há inferência. O mapa
        # navegável (e a rota) existe em todo episódio, por isso a
        # inferência não depende de nenhuma flag.
        if self._last_tick_collided:
            wall = self._infer_wall_from_blocked_move(
                tuple(action),
                (float(displacement.x), float(displacement.y)),
            )
            if wall is not None:
                self._individual_map.add_wall(wall)
        # Fase C — furo da inatividade fechado: atividade é PROGRESSO
        # LÍQUIDO, não deslocamento bruto do tick. Deslocamento bruto
        # conta oscilação e jitter como atividade (o agente "preso" do
        # experimento 12×12 vivia mais que os demais por isso); o que
        # importa é para onde o agente chegou nos últimos
        # INACTIVITY_WINDOW_TICKS passos. Progresso = deslocamento
        # líquido >= INACTIVITY_PROGRESS_DISTANCE, ou interação relevante
        # neste tick (coletar, abrir, ativar, concluir — ação sem
        # deslocamento, não parada). Sem progresso por 10 passos
        # seguidos, o -50 dispara como antes; só a definição de "se
        # movimentar" mudou (REGRAS §2.2). Deslizar ao longo de uma
        # parede continua sendo progresso (0,707/10 ticks): o agente
        # viaja; o que fecha é a oscilação e o empurrão sem saída
        # (líquido ~0). Observar/esperar/planejar sem deslocar continua
        # contando como parado — a regra de -50 já era essa; o que esta
        # fase corrige é a MEDIÇÃO, não uma exigência de deslocamento.
        self._recent_positions.append(self.agent.transform.position)
        reference = self._recent_positions[0]
        net_displacement = hypot(
            self.agent.transform.position.x - reference.x,
            self.agent.transform.position.y - reference.y,
        )
        progressed = (
            net_displacement >= INACTIVITY_PROGRESS_DISTANCE
            or relevant_interaction
        )
        if progressed:
            self._stationary_steps = 0
            self._stationary_penalty_applied = False
        else:
            self._stationary_steps += 1
        repetition_penalty_applied = any(
            event.kind == "aimless_repetition" and event.tick == self.world.tick
            for event in self.score_tracker.events
        )
        if repetition_penalty_applied:
            # D9 já penalizou a mesma sequência contextual de dez passos;
            # não duplicar a cobrança de inatividade no mesmo comportamento.
            self._stationary_penalty_applied = True
        if (
            self._stationary_steps >= 10
            and not self._stationary_penalty_applied
        ):
            self.score_tracker.apply_penalty(
                kind="inactivity.penalty", delta=-50, tick=self.world.tick,
                details={"stationary_steps": self._stationary_steps, "reason": "no_motion_and_no_relevant_action"},
            )
            self._stationary_penalty_applied = True
            # C-B7: o aviso também respeita o portão collective_publish_enabled
            # (antes publicava sempre que havia memória de chat ligada,
            # furando o portão que o bloco principal respeita).
            if self.collective_publish_enabled and self.world_knowledge_memory is not None:
                self._record_own_publication(
                    knowledge_key=f"inactivity-warning:{self.episode_id}",
                    kind="inactivity-warning",
                    payload={"penalty": -50, "stationary_steps": self._stationary_steps},
                    outcome="warning",
                    evidence={"sender_id": self.agent_id, "origin": "own-publication"},
                )
                self.publish_collective_message("inactivity-warning", {
                    "penalty": -50, "stationary_steps": self._stationary_steps,
                    "lesson": "inactivity-without-action-causes-elimination",
                })
                self.collective_communication_stats["messages_sent"] += 1
        valid_exploration = (
            individual_cell_was_unknown
        ) or bool(produced_information(self._evaluator_events(), self.agent_id))
        try:
            pressure_deltas = self.exploration_pressure.advance(
                tick=self.world.tick,
                valid_exploration=valid_exploration,
            )
        except TypeError as exc:
            # Extensões antigas do tracker só conhecem ``tick``; não esconda
            # outros TypeErrors, mas preserve esse contrato de substituição.
            if "valid_exploration" not in str(exc):
                raise
            pressure_deltas = self.exploration_pressure.advance(tick=self.world.tick)
        for delta in pressure_deltas:
            self.score_tracker.apply_penalty(
                kind="exploration.pressure", delta=delta, tick=self.world.tick,
                details=self.exploration_pressure.to_dict(),
            )
        self.score_tracker.update_motion(
            distance,
            self.config.fixed_delta_seconds,
            self.world.tick,
        )
        self.trajectory.append(self.agent.transform.position)
        self.recorder.record_position(
            tick=self.world.tick, individual_id=self.agent_id,
            x=self.agent.transform.position.x, y=self.agent.transform.position.y,
        )


        life_end = None
        if self.life_policy is not None:
            life_end = self.life_policy.termination_reason(
                life_steps=self.world.tick,
                life_score=self.score_tracker.score,
                goal_reached=self.objectives.phase_state == "won",
            )

        if self.objectives.phase_state == "won":
            self.status = "success"
            self.reason = "objectives_completed"
            self.score_tracker.mark_completed()
            # Fase G: B_ENTERED é entrar na célula de B, não concluir —
            # no modo "radius" a vitória pode acontecer fora da célula e
            # o funil não pode afirmar a entrada. O marco é diagnóstico
            # e não depende da memória coletiva.
            if (
                self._mission_funnel["goal_entered_tick"] is None
                and self._current_grid_cell is not None
                and self._current_grid_cell in self._goal_semantic_cells()
            ):
                self._mission_funnel["goal_entered_tick"] = self.world.tick
            if self.discovery_classifier is not None and decision_context_id:
                # Fase B: quem vence estando na célula de B encontrou B —
                # o movimento do passo já relatou B_FOUND no caso comum;
                # este é só o fallback para a vitória sem troca de célula
                # no passo (ex.: spawn sobre B). B_FOUND e B_ENTERED
                # continuam sendo dois registros distintos; aqui só se
                # garante que o primeiro não se perca no caso degenerado.
                if (
                    not self._goal_found_reported
                    and self._current_grid_cell is not None
                    and self._current_grid_cell in self._goal_semantic_cells()
                ):
                    self._report_goal_found(
                        decision_context_id, observation=observation, action=action
                    )
                # A consequência registra só o fato da vitória (phase_state
                # + tick). A observação posterior à vitória NÃO é guardada
                # aqui: ela é a impressão digital sensorial do local de B
                # e, como evidência coletiva, revelaria B por campo
                # indireto (módulo 03). A transição vencedora já está
                # registrada como aprendizado real em ExperienceStep /
                # learning_memory (observação → ação → recompensa), onde a
                # observação seguinte pertence à experiência do próprio
                # indivíduo — não à evidência coletiva.
                # Fase B (B_ENTERED): a phase-solution é o evento de
                # conclusão efetiva do final (+100 na tabela oficial).
                # Encontrar B (+50, B_FOUND) não conclui; concluir sem
                # entrar na célula de B (vitória pelo raio do REACH)
                # registra só a conclusão.
                # Fase E (funil): com o modo "cell", entrar na célula de
                # B e concluir acontecem no mesmo tick; com o modo
                # "radius", a conclusão pode anteceder a entrada — o
                # funil registra os dois marcos separadamente (o marco
                # de entrada é marcado acima, só quando o agente está
                # de fato na célula de B).
                self.report_discovery(
                    f"phase-solution:{self.phase.phase_id}:{self.phase.revision}",
                    context_id=decision_context_id,
                    metadata={
                        "state": list(observation),
                        "action": list(action),
                        "consequence": {
                            "phase_state": "won",
                            "tick": self.world.tick,
                        },
                    },
                )
        elif self.objectives.phase_state == "failed":
            self.status = "failure"
            self.reason = "objective_or_agent_failure"
        elif life_end == LifeEndReason.SCORE_FLOOR:
            self.status = "failure"
            self.reason = LifeEndReason.SCORE_FLOOR.value
        elif (
            self.config.max_duration_seconds is not None
            and self.world.tick * self.config.fixed_delta_seconds
            >= self.config.max_duration_seconds
        ):
            self.status = "timeout"
            self.reason = "time_limit"
            self.world.emit_event(
                "episode.timeout",
                {
                    "agent_id": self.agent_id,
                    "reason": "time_limit",
                    "elapsed_seconds": self.world.tick * self.config.fixed_delta_seconds,
                    "max_duration_seconds": self.config.max_duration_seconds,
                    "max_steps_per_episode": self.config.max_steps_per_episode,
                },
                access_class=AccessClass.RESTRICTED,
            )
            timeout_events = self.world.dispatch_reported_events(allowed_access=_EVALUATOR_ACCESS, authorization=self._evaluator_authorization)
            self.score_tracker.consume(timeout_events, self.world)
        elif life_end == LifeEndReason.STEP_LIMIT or self.world.tick >= self.config.max_steps_per_episode:
            self.status = "timeout"
            self.reason = "step_limit"
            self.world.emit_event(
                "episode.timeout",
                {
                    "agent_id": self.agent_id,
                    "reason": "step_limit",
                    "elapsed_seconds": self.world.tick * self.config.fixed_delta_seconds,
                    "max_duration_seconds": self.config.max_duration_seconds,
                    "max_steps_per_episode": self.config.max_steps_per_episode,
                },
                access_class=AccessClass.RESTRICTED,
            )
            # Autorização do avaliador declarada no ponto de chamada
            # (módulo 18): o retorno de ``dispatch_pending()`` sem
            # declaração é a visão redigida — o ``ScoreTracker`` precisa
            # do evento inteiro (``collision.resolved`` com o vetor
            # ``"normal"``, ``discovery.new``), como no ramo
            # ``time_limit`` acima, que já usava
            # ``dispatch_reported_events(allowed_access=_EVALUATOR_ACCESS)``.
            timeout_events = self.world.events.dispatch_pending(allowed_access=_EVALUATOR_ACCESS, authorization=self._evaluator_authorization)
            self.score_tracker.consume(timeout_events, self.world)

        reward = self.score_tracker.score - previous_score
        if self.learning_memory is not None:
            learning_effects = {
                event.name for event in self._evaluator_events()
                if event.name in {
                    "collision.resolved", "discovery.new", "discovery.known",
                    "item.collected", "door.opened", "entity.activated",
                    "inactivity.penalty", "exploration.pressure", "objective.completed",
                    # Fase E: teleporte e armadilha são consequências
                    # reais da ação — o teleporte como positiva (a ação
                    # produziu o deslocamento) e a armadilha como
                    # negativa (a ação levou ao dano).
                    "entity.teleported", "trap.triggered",
                }
            }
            # Fase C: entrar numa célula nova para o indivíduo é a
            # consequência positiva cotidiana da exploração — é ela que
            # alimenta a formação de hipóteses dentro da vida (ver
            # LearningMemoryRepository). Sem ela, só eventos de missão
            # (raros) chegariam à memória e nenhuma habilidade validaria
            # numa vida comum.
            if individual_cell_was_unknown:
                learning_effects.add("cell.new_for_individual")
            # Fase C: a colisão só é evidência CONTRA a ação quando ela
            # impediu o movimento neste tick (distance == 0 — empurrão
            # reto na parede). Deslizar ao longo da parede colide em
            # todo tick E desloca o agente (0,0707/tick): a colisão só
            # aparou parte do deslocamento, a ação funcionou — contar
            # esses ticks como falha envenena a hipótese (cada sucesso
            # traz uma falha junto, failure >= success para sempre) e
            # nenhuma habilidade de seguir parede validaria. A evidência
            # negativa do empurrão sem saída continua chegando nos ticks
            # em que o agente colide e não sai do lugar.
            if distance > 1e-9:
                learning_effects.discard("collision.resolved")
            base_size = self.semantic_memory_base_size or len(observation)
            self.learning_memory.record_outcome(
                observation=observation[:base_size],
                action=action,
                reward=reward,
                individual_id=self.agent_id,
                consequences=learning_effects,
            )
        # Fase E (métrica de teleporte): dano/morte até
        # TELEPORT_HARM_WINDOW_TICKS ticks após um teleporte contam como
        # "associados ao teleporte" — correlação, não causalidade provada:
        # a armadilha pode ter sido pisada por outro caminho, e o
        # teleporte pode ter sido só o transporte até ela. Não presumir
        # que toda morte ligada ao teleporte foi causada pelos pads.
        if self._last_teleport_tick is not None and (
            self.world.tick - self._last_teleport_tick <= TELEPORT_HARM_WINDOW_TICKS
        ):
            for event in self._evaluator_events():
                if event.name == "trap.triggered" and event.payload.get("agent_id") == self.agent_id:
                    self._teleport_harm_within_10_ticks += 1
                    break
                if event.name == "entity.died" and event.payload.get("entity_id") == self.agent_id:
                    self._teleport_harm_within_10_ticks += 1
                    break
        if self.collective_publish_enabled and self.world_knowledge_memory is not None:
            # Compartilha resultados sem coordenadas, comandos ou trajetórias.
            relevant_events = {
                "collision.resolved", "discovery.new", "item.collected",
                "door.opened", "door.unlocked", "entity.activated",
                "entity.teleported", "trap.triggered",
            }
            relevant_events |= {"discovery.known", "inactivity.penalty", "exploration.pressure"}
            consequence_kinds = sorted({
                event.name for event in self._evaluator_events()
                if event.name in relevant_events
            })
            # Fase E (pendência da Fase C): o mesmo filtro de deslocamento
            # da memória individual vale aqui — deslizar ao longo da
            # parede colide em todo tick E desloca o agente; publicar
            # esses ticks como falha envenena a evidência coletiva com o
            # mesmo viés.
            if distance > 1e-9 and "collision.resolved" in consequence_kinds:
                consequence_kinds.remove("collision.resolved")
            if reward != 0.0 or consequence_kinds:
                base_size = self.semantic_memory_base_size or len(observation)
                context_signature = (
                    self.semantic_memory.signature(observation[:base_size])
                    if self.semantic_memory is not None else None
                )
                candidate = {
                    "message_type": "transition-evidence",
                    "payload": {
                        "context_signature": context_signature,
                        "reward": float(reward),
                        "consequences": consequence_kinds,
                        "outcome": (
                            "positive" if reward > 0 else
                            "negative" if reward < 0 else "neutral"
                        ),
                        "step": self.world.tick,
                        "evidence_scope": "observed_transition_without_action_or_coordinates",
                    },
                    "local_record": {
                        "knowledge_key": f"transition:{context_signature}:{self.world.tick}",
                        "kind": "transition-evidence",
                        "payload": {
                            "context_signature": context_signature,
                            "reward": float(reward),
                            "consequences": consequence_kinds,
                            "outcome": (
                                "positive" if reward > 0 else
                                "negative" if reward < 0 else "neutral"
                            ),
                        },
                        "outcome": (
                            "positive" if reward > 0 else
                            "negative" if reward < 0 else "neutral"
                        ),
                        "evidence": {
                            "sender_id": self.agent_id,
                            "origin": "own-observation",
                            "step": self.world.tick,
                        },
                    },
                    "deferred": True,
                }
                if (
                    self.collective_publish_decision_enabled
                    and self._neural_decision_for_next_step
                ):
                    self._queue_collective_publication(**candidate)
                else:
                    # Controladores externos não possuem saída neural de publicação.
                    self._dispatch_collective_publication(candidate)
            for event in self._evaluator_events():
                if event.name not in {"item.collected", "door.opened", "entity.activated"}:
                    continue
                actor_id = (
                    event.payload.get("agent_id")
                    or event.payload.get("actor_entity_id")
                )
                if actor_id != self.agent_id:
                    continue
                target_id = (
                    event.payload.get("entity_id")
                    or event.payload.get("item_id")
                    or event.payload.get("key_id")
                    or "unknown-target"
                )
                local_record = {
                    "knowledge_key": self._interaction_result_knowledge_key(
                        str(target_id), event.name
                    ),
                    "kind": "interaction-result",
                    "payload": {"target_id": str(target_id), "interaction": event.name,
                                "result": "success"},
                    "outcome": "success",
                    "evidence": {"sender_id": self.agent_id, "origin": "own-publication",
                                 "consequence": dict(event.payload)},
                }
                candidate = {
                    "message_type": "interaction-result",
                    "payload": {
                        "target_id": str(target_id),
                        "interaction": event.name,
                        "result": "success",
                        "consequence": dict(event.payload),
                        "evidence_scope": "observed-event",
                    },
                    "local_record": local_record,
                    "deferred": False,
                }
                if (
                    self.collective_publish_decision_enabled
                    and self._neural_decision_for_next_step
                ):
                    self._queue_collective_publication(**candidate)
                else:
                    self._dispatch_collective_publication(candidate)
        if self.semantic_memory is not None:
            base_size = self.semantic_memory_base_size or len(observation)
            self.semantic_memory.record_outcome(
                observation=observation[:base_size],
                reward=reward,
                individual_id=self.agent_id,
                generation=self.generation,
                episode_id=self.episode_id,
                tick=self.world.tick,
            )
        self._neural_decision_for_next_step = False
        done = self.status != "running"
        # C-B8(i): modo batch ingere no fechamento do ciclo (fim do step).
        # Antes, batch nunca ingeria em vida: _observe e decide só ingere
        # em "continuous", e o ramo batch dentro de _ingest (o overlay)
        # era inalcançável — a C-B4 removeu-o. Em batch, as mensagens
        # acumuladas no tick são consumidas em lote 1×, para a PRÓXIMA
        # decisão — o cérebro nunca decide sobre mensagens chegadas a
        # meio-tick. Não é consulta nova por tick: em batch, o observe/
        # decide NÃO ingere; a ingestão só muda de ponto no ciclo.
        if (
            not done
            and self.collective_receive_mode == "batch"
            and self._chat_ingested_tick != self.world.tick
        ):
            self._chat_ingested_tick = self.world.tick
            self._ingest_collective_messages()
        self.experience.append(
            ExperienceStep(
                tick=self.world.tick,
                observation=observation,
                action=tuple(float(value) for value in action),
                reward=float(reward),
                next_observation=next_observation,
                done=done,
                context_id=decision_context_id,
            )
        )
        if done:
            self._finish()
        return not done

    def _planner_for(self, cell: tuple[int, int]) -> IndividualPlanner:
        if self._planner is None:
            self._planner = IndividualPlanner(cell, penalty=self.planning_penalty)
        return self._planner

    def _agent_cell(self) -> tuple[int, int]:
        position = self.agent.transform.position
        return world_to_cell(position.x, position.y)

    def _declare_plan(self, mode: str, action: tuple[float, ...]) -> None:
        """Declara (ou mantém) o plano da próxima ação, usando só o mapa individual."""
        cell = self._agent_cell()
        route_waypoint: tuple[int, int] | None = None
        if mode == PLAN_MODE_FOLLOW_KNOWN:
            route = self._current_route()
            if route is not None:
                route_waypoint = route.next_waypoint
        self._planner_for(cell).declare(
            tick_before=self.world.tick,
            cell=cell,
            action=action,
            mode=mode,
            individual_map=self.individual_map,
            route_waypoint=route_waypoint,
        )

    def _assess_planning(
        self,
        action: tuple[float, ...],
        previous_cell: tuple[int, int],
        current_cell: tuple[int, int],
        novel_cell: bool,
    ) -> None:
        planner = self._planner_for(previous_cell)
        tick_before = self.world.tick - 1
        if not planner.is_ready_for(tick_before):
            # Passo sem decisão neural (controlador externo): plano livre, sem alvo.
            planner.declare(
                tick_before=tick_before,
                cell=previous_cell,
                action=action,
                mode="free",
                individual_map=self.individual_map,
            )
        result = planner.assess(
            tick=self.world.tick,
            cell_before=previous_cell,
            cell_after=current_cell,
            action=tuple(action),
            novel_for_individual=novel_cell,
            produced_new_information=produced_information(
                self._evaluator_events(), self.agent_id
            ),
            individual_map=self.individual_map,
        )
        if result.penalty_delta:
            self.score_tracker.apply_penalty(
                kind="aimless_repetition",
                delta=result.penalty_delta,
                tick=self.world.tick,
                details={
                    "plan_id": result.plan_id,
                    "reason": result.reason,
                    "window": planner.planning.penalty_window,
                },
            )

    def individual_diagnostics(self) -> dict[str, Any]:
        """Diagnóstico somente leitura desta vida: mapa por origem e penalidades.

        Complementa a visualização da população sem consultar nem alterar o mapa
        global, a memória coletiva ou o cérebro.
        """
        spatial = self.individual_map
        penalties: dict[str, dict[str, int]] = {}
        for event in self.score_tracker.events:
            if event.delta < 0:
                entry = penalties.setdefault(event.kind, {"count": 0, "total": 0})
                entry["count"] += 1
                entry["total"] += event.delta
        return {
            "known_cells": len(spatial),
            "known_cells_by_origin": spatial.origin_counts(),
            "visited_cells": spatial.visited_cells(),
            "pending_map_offers": len(self._pending_collective_map_messages),
            "penalties_by_kind": penalties,
            "penalty_regime": self._penalty_regime,
            "planning": self.planning_summary,
            "stagnation": self.stagnation_signal,
            # Fase E (funil da missão e métricas de teleporte): ticks do
            # primeiro marco de cada estado e contadores brutos — coletou
            # ≠ abriu ≠ chegou ≠ atravessou ≠ alcançou B; uso ≠ útil ≠
            # seguro. Diagnóstico, não seleção.
            "mission_funnel": dict(self._mission_funnel),
            "teleport_metrics": {
                "uses": self._teleport_uses,
                "uses_to_unknown_region": self._teleport_uses_to_unknown_region,
                "harm_within_10_ticks_after_teleport": self._teleport_harm_within_10_ticks,
            },
        }

    @property
    def stagnation_signal(self) -> dict[str, Any]:
        """Sinal observável de estagnação desta vida (somente leitura).

        Fase A (diagnóstico da forense 12×12, módulos 03/06 — sem punição,
        sem exigir deslocamento e sem entrar na observação neural): distingue
        o que é observável no último tick e no histórico curto da vida, para
        servir de base a uma decisão futura (Fase C). A intenção NÃO é
        observável de fora: espera intencional, observação, planejamento e
        ausência de decisão útil produzem o mesmo fato externo quando não há
        ação de espera nem plano declarado — o sinal registra o fato, com os
        contadores brutos, e não infere intenção.

        ``kind``:
        - ``"moving"``: deslocou-se neste tick e trocou de célula semântica
          recentemente;
        - ``"moving_without_progress"``: desloca-se mas está há >=
          ``STAGNATION_CELL_LIMIT_TICKS`` ticks na mesma célula 1×1
          (oscilação ou deslize sem progresso líquido — atravessar uma
          célula a 0,1 unidade/tick leva no máximo ~15 ticks na diagonal;
          20 é o limite conservador, validado em sonda na Fase C: 10 ticks
          ortogonal, 14 diagonal);
        - ``"interacting"``: sem deslocamento, mas com interação relevante
          no último tick (item/porta/entidade/objetivo) — ação sem
          deslocamento, não parada;
        - ``"pushing_obstacle"``: ação não-nula, sem deslocamento, com
          colisão em ticks seguidos (pressiona parede, limite ou inimigo);
        - ``"idle"``: ação nula e sem deslocamento (espera, observação ou
          ausência de decisão útil — indistinguíveis de fora);
        - ``"stationary"``: ação não-nula, sem deslocamento e sem colisão
          registrada (nenhum contato explica a parada).

        ``stationary_steps`` conta passos sem PROGRESSO LÍQUIDO (Fase C),
        não sem deslocamento bruto: progresso é deslocamento líquido >=
        ``INACTIVITY_PROGRESS_DISTANCE`` nos últimos
        ``INACTIVITY_WINDOW_TICKS`` ticks, ou interação relevante no tick
        (ver step()). Empurrar a parede em linha reta, oscilar sem sair
        do lugar e deslizar raso contam como parados; andar, deslizar na
        diagonal e circular contam como progresso.

        Nada aqui altera score, observação ou ação. Antes do primeiro passo,
        o sinal descreve o nascimento (``"idle"``, contadores zerados).
        """
        displacement = self.last_displacement or (0.0, 0.0)
        distance = hypot(displacement[0], displacement[1])
        action = self.last_action or (0.0, 0.0)
        action_magnitude = (
            hypot(float(action[0]), float(action[1])) if len(action) >= 2 else 0.0
        )
        if self._last_tick_relevant_interaction:
            kind = "interacting"
        elif distance >= 1e-4:
            kind = (
                "moving_without_progress"
                if self._ticks_in_current_grid_cell >= STAGNATION_CELL_LIMIT_TICKS
                else "moving"
            )
        elif action_magnitude <= 1e-12:
            kind = "idle"
        elif self._consecutive_collision_ticks > 0:
            kind = "pushing_obstacle"
        else:
            kind = "stationary"
        aimless_repetitions = sum(
            1
            for event in self.score_tracker.events
            if event.kind == "aimless_repetition"
        )
        return {
            "kind": kind,
            "stationary_steps": self._stationary_steps,
            "ticks_in_current_cell": self._ticks_in_current_grid_cell,
            "consecutive_collision_ticks": self._consecutive_collision_ticks,
            "entries_in_current_cell": self._cell_entry_counts.get(
                self._agent_cell(), 0
            ),
            "last_displacement": (float(displacement[0]), float(displacement[1])),
            "last_action": tuple(float(value) for value in action),
            "collided_last_tick": self._last_tick_collided,
            "relevant_interaction_last_tick": self._last_tick_relevant_interaction,
            "aimless_repetition_penalties": aimless_repetitions,
            "planning_enabled": self.contextual_planning_enabled,
            "planning": self.planning_summary,
        }

    @property
    def planning_summary(self) -> dict[str, Any] | None:
        """Resumo do planejamento desta vida; ``None`` se o recurso está desligado."""
        if not self.contextual_planning_enabled:
            return None
        summary = self._planner_for(self._agent_cell()).summary()
        route = self._current_route()
        # Diagnóstico sem coordenadas: só o tipo do alvo e o tamanho
        # da rota — a célula de B nunca viaja em resumo.
        summary["route"] = {
            "enabled": True,
            "has_route": route is not None,
            "target_kind": route.target_kind if route is not None else None,
            "waypoints_remaining": len(route) if route is not None else 0,
        }
        return summary

    def decide(self, observation: tuple[float, ...]) -> tuple[float, ...]:
        """Consulta memória validada e episódica antes de recorrer ao cérebro."""
        if self.agent.brain is None:
            raise RuntimeError("Nenhum cérebro está conectado ao indivíduo.")
        decision_id = self._new_decision_id()
        self._pending_action_identity = None
        if (
            self.collective_receive_mode == "continuous"
            and self._chat_ingested_tick != self.world.tick
        ):
            # Só lê aqui se ``observe()`` não leu neste tick (decisão chamada sem observar antes).
            self._chat_ingested_tick = self.world.tick
            self._ingest_collective_messages()
            self._touch_observation()
        decision_observation = tuple(float(value) for value in observation)
        self._last_decision_observation = (self.world.tick, decision_observation)
        self._neural_decision_for_next_step = True
        if hasattr(self.agent.brain, "forward_with_trace"):
            trace = self.agent.brain.forward_with_trace(decision_observation)
            self.recorder.record_network_trace(
                tick=self.world.tick + 1,
                individual_id=self.agent_id,
                trace=trace,
                decision_id=decision_id,
            )
            neural_outputs = trace.outputs
        else:
            neural_outputs = self.agent.brain.decide(decision_observation)
        # Saídas cooperativas (payload) ficam entre a ação e as decisões
        # extras na ordem da fábrica (ação + payload + extras). Sem codec
        # anexado não há quem consuma o payload: preserva-se o comportamento
        # antigo (só a ação) para run_brain()/experimento unitário.
        cooperative_outputs = (
            self.cooperative_output_size if self.cooperative_codec is not None else 0
        )
        if self.extra_output_size:
            if len(neural_outputs) != (
                self.agent.action_size + cooperative_outputs + self.extra_output_size
            ):
                raise RuntimeError(
                    "Cérebro precisa de uma saída extra para cada decisão adicional "
                    "(aceite do chat, publicação voluntária e modo de plano)."
                )
            extra = self.agent.action_size + cooperative_outputs
            if self.spatial_chat_decision_enabled:
                self._resolve_spatial_chat_choice(
                    neural_outputs[extra], decision_id=decision_id
                )
                extra += 1
            if self.collective_publish_decision_enabled:
                self._resolve_collective_publication_choice(
                    neural_outputs[extra], decision_id=decision_id
                )
                extra += 1
            neural_action = tuple(
                neural_outputs[: self.agent.action_size + cooperative_outputs]
            )
            if self.contextual_planning_enabled:
                self._declare_plan(decode_plan_mode(neural_outputs[extra]), neural_action)
        else:
            neural_action = tuple(neural_outputs)
        self.last_observation_norm = sum(value ** 2 for value in decision_observation) ** 0.5
        self.last_neural_action = tuple(float(value) for value in neural_action)
        self.last_memory_decision = None
        self._last_decision_context_id = None
        # A comunicação compartilha evidências, nunca substitui a decisão
        # neural do indivíduo por um comando executado por outro agente.
        context_id = self.resolve_memory_context(observation)
        self._last_decision_context_id = context_id
        if not context_id:
            self._track_selected_action(
                neural_action, decision_id=decision_id, source="neural"
            )
            return neural_action

        if self.collective_memory is not None and self.memory_decision_policy is not None:
            memories = self._scheduled_collective_memory(context_id)
            if memories:
                decision = self.memory_decision_policy.select_action(
                    observation,
                    neural_action,
                    memories,
                    interface_signature=self.observation_interface_signature(),
                )
                if decision is None:
                    return neural_action
                self.last_memory_decision = {
                    **decision.to_dict(),
                    "source": "collective",
                }
                action_id = self._track_selected_action(
                    decision.action, decision_id=None, source="collective-memory"
                )
                self.world.emit_event(
                    "memory.action_replayed",
                    {
                        "individual_id": self.agent_id,
                        "record_id": decision.record_id,
                        "distance": decision.distance,
                        "context_id": context_id,
                        "source": "collective",
                    },
                    actor_id=self.agent_id,
                    action_id=action_id,
                    provenance=("memory-policy", "collective"),
                    access_class=AccessClass.INDIVIDUAL,
                    recipient_id=self.agent_id,
                )
                self._dispatch_reported_events()
                return decision.action

        if (
            self.episode_memory_repository is not None
            and self.episodic_replay_policy is not None
        ):
            if self._episodic_replay_cache is None:
                self._episodic_replay_cache = self.query_episodic_memory()
            episodes = self._episodic_replay_cache
            # Módulo 28 (G-1): o portão de interface do módulo 07 não
            # estava fiado aqui — a chamada episódica não passava a
            # assinatura, então o parâmetro caía no default None e
            # episódios sem carimbo (None == None) passavam sempre. O
            # episódio fornece sempre a sua assinatura; episódios legados
            # sem carimbo nunca são reutilizados por ele.
            decision = self.episodic_replay_policy.select_action(
                observation,
                neural_action,
                episodes,
                context_id=context_id,
                interface_signature=self.observation_interface_signature(),
            )
            if decision is not None:
                self.last_memory_decision = {
                    **decision.to_dict(),
                    "source": "episodic",
                }
                action_id = self._track_selected_action(
                    decision.action, decision_id=None, source="episodic-memory"
                )
                self.world.emit_event(
                    "memory.action_replayed",
                    {
                        "individual_id": self.agent_id,
                        "record_id": decision.record_id,
                        "distance": decision.distance,
                        "context_id": context_id,
                        "source": "episodic",
                    },
                    actor_id=self.agent_id,
                    action_id=action_id,
                    provenance=("memory-policy", "episodic"),
                    access_class=AccessClass.INDIVIDUAL,
                    recipient_id=self.agent_id,
                )
                self._dispatch_reported_events()
                return decision.action
        self._track_selected_action(
            neural_action, decision_id=decision_id, source="neural"
        )
        return neural_action

    def _new_decision_id(self) -> str:
        self._decision_sequence += 1
        return f"{self.episode_id}:decision:{self._decision_sequence}"

    def _new_action_id(self) -> str:
        self._action_sequence += 1
        return f"{self.episode_id}:action:{self._action_sequence}"

    def _track_selected_action(
        self,
        action: tuple[float, ...],
        *,
        decision_id: str | None,
        source: str,
    ) -> str:
        action_id = self._new_action_id()
        self._pending_action_identity = (
            self.world.tick,
            action,
            decision_id,
            action_id,
            source,
        )
        return action_id

    def resolve_memory_context(self, observation: tuple[float, ...]) -> str | None:
        if self.memory_context_resolver is not None:
            return self.memory_context_resolver(self, observation)
        return self.memory_context_id()

    def memory_context_id(self) -> str:
        """Identifica fase, revisão e estado lógico atual dos objetivos."""
        objective_state = "|".join(
            f"{objective_id}={status.value}"
            for objective_id, status in sorted(self.objectives.statuses.items())
        )
        return (
            f"phase:{self.phase.phase_id}:revision:{self.phase.revision}:"
            f"objectives:{objective_state}"
        )

    def query_episodic_memory(self, *, limit: int = 100) -> tuple[dict[str, Any], ...]:
        """Consulta exclusivamente episódios do próprio indivíduo; nunca cruza linhagens."""
        if self.episode_memory_repository is None:
            return ()
        # shared_episodic_memory permanece apenas para ler checkpoints antigos. A consulta
        # é sempre privada, independentemente do valor legado restaurado.
        episodes = self.episode_memory_repository.search(
            individual_id=self.agent_id,
            phase_id=self.phase.phase_id,
            limit=10000 if self.memory_retention_policy is not None else limit,
        )
        if self.memory_retention_policy is not None:
            episodes = self.memory_retention_policy.filter_episodes(
                episodes, current_generation=self.generation
            )
        return episodes

    def record_world_observation(
        self,
        *,
        cell_x: int,
        cell_y: int,
        attributes: dict[str, Any],
        layer_id: str = "default",
        confidence: float = 1.0,
        experience_delta: int | None = None,
        entry_direction: str | None = None,
        experience_note: str | None = None,
    ) -> int:
        """Compartilha observação e resultado da experiência sem impor ação aos herdeiros.

        A célula-objetivo é recusada com erro (módulo 04): uma chamada
        explícita para compartilhar a célula de B é um erro do chamador,
        não um dado a registrar silenciosamente. O portão é semântico
        (H-G2/D7): qualquer minicélula da célula de B/chave/porta é
        recusada, não só a minicélula central do alvo.
        """
        if minicell_to_grid_cell((cell_x, cell_y)) in self._secret_semantic_cells():
            raise ValueError(
                "A célula-objetivo é secreta e não pode ser compartilhada "
                "como observação do mundo."
            )
        if self.world_knowledge_memory is None:
            raise RuntimeError("A memória coletiva do mundo não está conectada.")
        map_id = self.spatial_map_id
        observation_id = self.world_knowledge_memory.record_cell_observation(
            map_id=map_id,
            layer_id=layer_id,
            cell_x=cell_x,
            cell_y=cell_y,
            attributes=attributes,
            individual_id=self.agent_id,
            generation=self.generation,
            episode_id=self.episode_id,
            tick=self.world.tick,
            confidence=confidence,
            experience_delta=experience_delta,
            entry_direction=entry_direction,
            experience_note=experience_note,
        )

        # A observação também pertence à memória desta vida. A memória global
        # serve à pesquisa; somente a memória individual pode seguir pela linhagem.
        memory = getattr(self, "individual_memory", None)
        if memory is not None:
            memory.record_knowledge(
                knowledge_key=f"spatial-cell:{map_id}:{layer_id}:{cell_x}:{cell_y}",
                kind="spatial-cell",
                payload={
                    "map_id": map_id,
                    "layer_id": layer_id,
                    "block_id": f"{cell_x}:{cell_y}",
                    "cell": {"x": cell_x, "y": cell_y},
                    "attributes": dict(attributes),
                    "experience_delta": experience_delta,
                    "entry_direction": entry_direction,
                    "experience_note": experience_note,
                },
                individual_id=self.agent_id,
                generation=self.generation,
                episode_id=self.episode_id,
                tick=self.world.tick,
                outcome="observed",
                evidence={
                    "source": "individual_world_observation",
                    "attributes": dict(attributes),
                    "experience_delta": experience_delta,
                    "entry_direction": entry_direction,
                    "experience_note": experience_note,
                    "confidence": confidence,
                },
            )
        return observation_id

    @property
    def spatial_map_knowledge(self) -> tuple[dict[str, Any], ...]:
        """Mapa parcial conhecido por esta vida: herança ancestral + descobertas próprias + chat aceito."""
        records: dict[str, dict[str, Any]] = {}
        for inherited in getattr(self, "inherited_knowledge", ()):
            if getattr(inherited, "kind", None) == "spatial-cell":
                records[inherited.knowledge_key] = {
                    "knowledge_key": inherited.knowledge_key,
                    "payload": dict(inherited.payload),
                    "source": "ancestral",
                    "original_source_id": inherited.original_source_id,
                    "evidence": getattr(inherited, "evidence", ()),
                }
        memory = getattr(self, "individual_memory", None)
        if memory is not None:
            evidence_by_key: dict[str, list[dict[str, Any]]] = {}
            for evidence in memory.query_local_evidence(kind="spatial-cell"):
                evidence_by_key.setdefault(evidence["knowledge_key"], []).append(evidence)
            for item in memory.query_local_knowledge(kind="spatial-cell"):
                previous = records.get(item["knowledge_key"], {})
                combined_evidence = list(previous.get("evidence", ())) + evidence_by_key.get(item["knowledge_key"], [])
                unique_evidence = {entry["evidence_hash"]: entry for entry in combined_evidence}
                payload = dict(previous.get("payload", {}))
                payload.update(item["payload"])
                records[item["knowledge_key"]] = {
                    "knowledge_key": item["knowledge_key"],
                    "payload": payload,
                    "source": "ancestral+local" if previous else "local_or_chat_accepted",
                    "evidence": tuple(unique_evidence[key] for key in sorted(unique_evidence)),
                }
        # Defesa em profundidade (módulo 04): registros herdados ou
        # importados de antes desta correção podem conter a célula-objetivo.
        # A visão espacial desta vida nunca inclui uma célula secreta —
        # nem para semear o mapa individual, nem para responder consultas.
        # A chave do próprio registro também é conferida (módulo 11): nem
        # todo registro antigo traz a coordenada dentro do payload.
        secret = self._secret_cells()
        visible = []
        for key in sorted(records):
            record = records[key]
            if not _payload_cell_is_secret(
                record.get("payload"), secret, knowledge_key=key
            ):
                visible.append(record)
        return tuple(visible)

    def _record_spatial_visit(
        self, previous_cell: tuple[int, int], current_cell: tuple[int, int]
    ) -> None:
        """Registra apenas células realmente alcançadas pelo indivíduo, sem mapa pré-carregado.

        A célula-objetivo (secreta) nunca é registrada: nem no mapa
        individual, nem na memória coletiva do mundo, nem na memória
        individual (módulo 04). A visita em si continua na experiência do
        próprio indivíduo (ExperienceStep/learning_memory) — o que não se
        registra é o alfinete no mapa compartilhável/herdável. O portão
        é semântico (H-G2/D7): TODAS as 100 minicélulas da célula de
        B/chave/porta são secretas — bloquear só a minicélula central
        deixava as outras 99 herdarem a forma do quartinho. Como a
        visita é registrada antes da checagem de B_FOUND no step(), o
        portão semântico aqui é o que impede o vazamento, em qualquer
        ordem.
        """
        if minicell_to_grid_cell(current_cell) in self._secret_semantic_cells():
            return
        x, y = current_cell
        self._individual_map.record_visit(current_cell)
        previous = {"x": previous_cell[0], "y": previous_cell[1]}
        map_id = getattr(self, "spatial_map_id", f"{self.phase.phase_id}:revision:{self.phase.revision}")
        if self.world_knowledge_memory is not None:
            self.world_knowledge_memory.record_cell_observation(
                map_id=map_id,
                layer_id="default",
                cell_x=x,
                cell_y=y,
                attributes={"block_id": f"{x}:{y}", "observed": True},
                individual_id=self.agent_id,
                generation=self.generation,
                episode_id=self.episode_id,
                tick=self.world.tick,
                confidence=1.0,
                entry_direction=f"{x - previous_cell[0]}:{y - previous_cell[1]}",
                experience_note="individual-traversed-cell",
            )
        memory = getattr(self, "individual_memory", None)
        if memory is not None:
            memory.record_knowledge(
                knowledge_key=f"spatial-cell:{map_id}:default:{x}:{y}",
                kind="spatial-cell",
                payload={
                    "map_id": map_id,
                    "layer_id": "default",
                    "block_id": f"{x}:{y}",
                    "cell": {"x": x, "y": y},
                    "last_entry_from": previous,
                },
                individual_id=self.agent_id,
                generation=self.generation,
                episode_id=self.episode_id,
                tick=self.world.tick,
                outcome="traversed",
                evidence={
                    "previous_cell": previous,
                    "current_cell": {"x": x, "y": y},
                    "source": "own_exploration",
                },
            )

    @staticmethod
    def _offer_cell(message: dict[str, Any]) -> tuple[int, int] | None:
        payload = message.get("payload", {})
        area = payload.get("area", {}) if isinstance(payload, dict) else {}
        if not isinstance(area, dict):
            return None
        x, y = area.get("x"), area.get("y")
        if any(isinstance(value, bool) or not isinstance(value, int) for value in (x, y)):
            return None
        return (x, y)

    def _first_offer_without_secret(self) -> dict[str, Any] | None:
        """Primeira oferta de mapa pendente cuja célula não é secreta (módulo 08).

        O módulo 04 recusou a *aceitação* de célula secreta, mas as features
        alimentavam o cérebro com a direção da oferta apenas pendente. Uma
        oferta de célula secreta nunca vira entrada neural — nem direção
        (aqui) nem distância (``_spatial_offer_context_features``). A
        comparação é semântica (H-G8): a oferta carrega a célula
        semântica, e compará-la com as minicélulas de ``_secret_cells()``
        nunca casava — a defesa estava morta.
        """
        secret_cells = self._secret_semantic_cells()
        for message in self.pending_collective_map_messages():
            cell = self._offer_cell(message)
            if cell is None or cell not in secret_cells:
                return message
        return None

    def _semantic_cell_known(self, cell: tuple[int, int]) -> bool:
        """Se alguma minicélula da célula semântica é conhecida por esta vida.

        A célula semântica é conhecida quando o indivíduo já esteve em
        (ou aceitou/semeou) alguma parte dela; depois de um aceite via
        chat, as 100 minicélulas são conhecidas (H-G1).
        """
        base_x = cell[0] * MINI_GRID_SUBDIVISIONS
        base_y = cell[1] * MINI_GRID_SUBDIVISIONS
        known = self._individual_map.knows
        return any(
            known((mx, my))
            for mx in range(base_x, base_x + MINI_GRID_SUBDIVISIONS)
            for my in range(base_y, base_y + MINI_GRID_SUBDIVISIONS)
        )

    def _spatial_chat_decision_features(self) -> tuple[float, float, float]:
        """Codifica somente a primeira mensagem espacial pendente para a decisão neural.

        A oferta carrega a célula SEMÂNTICA: a direção aponta para o
        centro semântico (×1, não /10) — a oferta (6, 5) vira alvo
        (6.5, 5.5), não (0.65, 0.55) (H-G1).
        """
        offer = self._first_offer_without_secret()
        if offer is None:
            self._viewed_offer_id = None
            return (0.0, 0.0, 0.0)
        self._viewed_offer_id = int(offer["message_id"])
        cell = self._offer_cell(offer)
        if cell is None:
            return (1.0, 0.0, 0.0)
        position = self.agent.transform.position
        width = max(float(self.phase.world_width), 1.0)
        height = max(float(self.phase.world_height), 1.0)
        target_x, target_y = semantic_cell_center_world(cell)
        return (
            1.0,
            (target_x - position.x) / width,
            (target_y - position.y) / height,
        )

    def _spatial_offer_context_features(self) -> tuple[float, ...]:
        """Contexto da oferta em vista, só com o mapa individual (nunca o mapa global).

        A oferta carrega a célula SEMÂNTICA: a distância é até o centro
        semântico, "conhecida" é ter alguma minicélula dela no mapa, e
        os vizinhos são as 8 células semânticas adjacentes (H-G1).
        """
        pending = self._pending_collective_map_messages
        offer = pending.get(self._viewed_offer_id) if self._viewed_offer_id is not None else None
        pending_count = min(len(pending), OFFER_PENDING_SATURATION) / OFFER_PENDING_SATURATION
        if offer is None:
            return (0.0, 0.0, 0.0, 0.0, pending_count)
        cell = self._offer_cell(offer)
        # Módulo 08: a oferta em vista nunca é de célula secreta (a seleção
        # em _spatial_chat_decision_features já a exclui); a guarda aqui é
        # defesa em profundidade — distância até B não vira entrada neural.
        # Comparação semântica (H-G8): a célula da oferta é semântica.
        if cell is not None and cell in self._secret_semantic_cells():
            return (0.0, 0.0, 0.0, 0.0, pending_count)
        age = min(
            max(self.world.tick - int(offer.get("tick", self.world.tick)), 0)
            / OFFER_AGE_NORMALIZATION_TICKS,
            1.0,
        )
        if cell is None:
            return (0.0, 0.0, 0.0, age, pending_count)
        position = self.agent.transform.position
        diagonal = max(hypot(float(self.phase.world_width), float(self.phase.world_height)), 1.0)
        target_x, target_y = semantic_cell_center_world(cell)
        distance = min(hypot(target_x - position.x, target_y - position.y) / diagonal, 1.0)
        neighbors = [
            (cell[0] + dx, cell[1] + dy)
            for dx in (-1, 0, 1) for dy in (-1, 0, 1) if (dx, dy) != (0, 0)
        ]
        unknown = sum(
            1 for neighbor in neighbors if not self._semantic_cell_known(neighbor)
        ) / len(neighbors)
        return (
            distance,
            1.0 if self._semantic_cell_known(cell) else 0.0,
            unknown,
            age,
            pending_count,
        )

    def _resolve_spatial_chat_choice(
        self, choice_value: float, *, decision_id: str | None = None
    ) -> None:
        """A terceira saída neural escolhe aceitar (>0) ou ignorar (<=0) uma mensagem."""
        pending = self.pending_collective_map_messages()
        if not pending:
            return
        if self._enriched_offer_enabled:
            # A decisão vale para a oferta que estava em vista quando a rede decidiu.
            viewed = [item for item in pending if int(item["message_id"]) == self._viewed_offer_id]
            if not viewed:
                return
            message = viewed[0]
        else:
            message = pending[0]
        message_id = int(message["message_id"])
        accepted = float(choice_value) > 0.0
        if accepted:
            resolved = self.accept_collective_map_message(message_id)
        else:
            resolved = self.ignore_collective_map_message(message_id)
        if resolved:
            action_id = self._new_action_id() if decision_id is not None else None
            outcome = "accepted" if accepted else "ignored"
            self.world.emit_event(
                "collective_map_message." + outcome,
                {"individual_id": self.agent_id, "message_id": message_id,
                 "sender_id": message["sender_id"], "decision_value": float(choice_value)},
                actor_id=self.agent_id,
                decision_id=decision_id,
                action_id=action_id,
                consequence={"message_status": outcome, "message_id": message_id},
                provenance=("neural-output",) if decision_id is not None else (),
                access_class=AccessClass.INDIVIDUAL,
                recipient_id=self.agent_id,
            )

    def pending_collective_map_messages(self) -> tuple[dict[str, Any], ...]:
        """Mensagens espaciais recebidas, ainda não incorporadas ao mapa individual."""
        return tuple(dict(self._pending_collective_map_messages[key]) for key in sorted(self._pending_collective_map_messages))

    def accept_collective_map_message(self, message_id: int) -> bool:
        """Incorpora uma descoberta do chat ao mapa pessoal, por decisão explícita do indivíduo."""
        message = self._pending_collective_map_messages.get(message_id)
        if message is None:
            return False
        payload = message["payload"]
        area = payload.get("area") if isinstance(payload, dict) else None
        if not isinstance(area, dict):
            raise ValueError("Mensagem espacial sem área estruturada.")
        x, y = area.get("x"), area.get("y")
        if any(isinstance(value, bool) or not isinstance(value, int) for value in (x, y)):
            raise ValueError("Coordenadas da mensagem espacial devem ser inteiros.")
        # Uma oferta da célula-objetivo não pode ser aceita (módulo 04):
        # a decisão explícita do indivíduo não legitima incorporar B ao
        # mapa. A oferta fica pendente e pode ser descartada com ignore_*.
        # Comparação semântica (H-G8): a oferta carrega a célula
        # semântica, e compará-la com as minicélulas de
        # ``_secret_cells()`` nunca casava — com a semeadura semântica
        # do aceite (H-G1), esta guarda é o que impede o vazamento vivo.
        if (x, y) in self._secret_semantic_cells():
            return False
        memory = getattr(self, "individual_memory", None)
        # Sem memória individual (serviço), a aceitação vale só para o mapa desta vida.
        map_id = getattr(self, "spatial_map_id", f"{self.phase.phase_id}:revision:{self.phase.revision}")
        if memory is not None:
            memory.record_knowledge(
                # Namespace por quadro (H-G1): a chave do aceite carrega
                # o marcador ``:semantic:`` — a mesma chave sem ele é
                # uma visita em minicélulas, e os dois quadros não podem
                # colidir (a semântica (6, 5) não é a minicélula (6, 5)).
                knowledge_key=f"spatial-cell:{map_id}:default:semantic:{x}:{y}",
                kind="spatial-cell",
                payload={
                    "map_id": map_id,
                    "layer_id": "default",
                    "frame": "semantic",
                    "block_id": f"{x}:{y}",
                    "cell": {"x": x, "y": y},
                    "last_entry_from": dict(area.get("previous_cell", {})) if isinstance(area.get("previous_cell"), dict) else None,
                    "entry_direction": area.get("entry_direction"),
                    "shared_by": message["sender_id"],
                    "shared_at_tick": message["tick"],
                    "classification": payload.get("classification"),
                },
                individual_id=self.agent_id,
                generation=self.generation,
                episode_id=self.episode_id,
                tick=self.world.tick,
                outcome="accepted_from_chat",
                evidence={
                    "message_id": message_id,
                    "sender_id": message["sender_id"],
                    "sender_generation": message["generation"],
                    "sender_episode_id": message["episode_id"],
                    "sender_tick": message["tick"],
                    "payload": payload,
                },
            )
        self._collective_chat_knowledge.append(message)
        self._resolved_collective_map_message_ids.add(message_id)
        del self._pending_collective_map_messages[message_id]
        # H-G1: a oferta carrega a célula SEMÂNTICA — semeá-la como
        # minicélula marcava o lugar errado (~10× deslocado, perto do
        # spawn). A semeadura expande nas 100 minicélulas, com origem
        # "chat" em todas elas.
        self._seed_semantic_cell((x, y), origin=ORIGIN_CHAT)
        self._touch_observation()
        return True

    def ignore_collective_map_message(self, message_id: int) -> bool:
        """Descarta a oportunidade de incorporar uma mensagem sem alterar o mapa pessoal."""
        message = self._pending_collective_map_messages.pop(message_id, None)
        if message is None:
            return False
        memory = getattr(self, "individual_memory", None)
        if memory is not None:
            memory.record_knowledge(
                knowledge_key=f"collective-map-choice:{message_id}",
                kind="collective-map-choice",
                payload={"message_id": message_id, "sender_id": message["sender_id"]},
                individual_id=self.agent_id, generation=self.generation,
                episode_id=self.episode_id, tick=self.world.tick,
                outcome="ignored",
                evidence={"message": message, "decision": "ignore"},
            )
        self._resolved_collective_map_message_ids.add(message_id)
        self._touch_observation()
        return True

    def query_world_cell_knowledge(
        self,
        *,
        cell_x: int,
        cell_y: int,
        layer_id: str = "default",
        include_history: bool = True,
    ) -> dict[str, Any] | None:
        """Consulta uma célula somente se ela pertence ao mapa conhecido por esta vida."""
        if self.world_knowledge_memory is None:
            return None
        # Indivíduos não consultam a memória espacial global. Só veem células herdadas,
        # descobertas por si ou explicitamente aceitas a partir do chat.
        for item in self.spatial_map_knowledge:
            payload = item.get("payload", {})
            cell = payload.get("cell", {})
            if payload.get("layer_id", "default") == layer_id and cell.get("x") == cell_x and cell.get("y") == cell_y:
                return {"map_id": payload.get("map_id", self.spatial_map_id), "layer_id": layer_id,
                        "cell": dict(cell), "status": "known_to_individual", "payload": payload,
                        "source": item.get("source"),
                        "evidence": tuple(item.get("evidence", ()))}
        return None

    def send_collective_chat(
        self,
        message_type: str,
        payload: dict[str, Any],
        *,
        recipient_id: str | None = None,
    ) -> int:
        """Publica uma mensagem estruturada para um indivíduo ou para toda a população.

        Tipos são fatos/experiências, nunca comandos ou instruções espaciais:
        interaction-result, object-property, npc-dialogue e experience-note.
        Descobertas espaciais são publicadas como resultados sem coordenadas.
        """
        allowed = {
            "interaction-result", "object-property", "npc-dialogue", "experience-note",
        }
        if message_type not in allowed:
            raise ValueError(f"Tipo de mensagem coletiva não permitido: {message_type}")
        if not isinstance(payload, dict) or not payload:
            raise ValueError("A mensagem precisa conter um payload estruturado.")
        message_id = self.publish_collective_message(
            message_type, payload, recipient_id=recipient_id
        )
        self.collective_communication_stats["messages_sent"] += 1
        return message_id

    def collective_chat_history(
        self, *, limit: int = 100, include_self: bool = False
    ) -> tuple[dict[str, Any], ...]:
        """Retorna mensagens estruturadas já publicadas, inclusive de vidas encerradas."""
        messages = self.recent_collective_messages(limit=limit)
        allowed = {
            # C-B9: green-discovery fica AQUI, só como leitura de
            # auditoria — mensagens legadas desse tipo (produtor
            # area-discovery, descontinuado) continuam visíveis no
            # histórico, mas já não são aceites nem interpretadas
            # (fora das allowlists de ingestão e de efeito).
            "green-discovery", "interaction-result", "object-property",
            "npc-dialogue", "experience-note",
        }
        # Mensagens espaciais antigas permanecem no banco para auditoria, mas não
        # voltam a ser distribuídas como coordenadas para indivíduos.
        return tuple(
            message for message in messages
            if message["message_type"] in allowed
            and (include_self or message["sender_id"] != self.agent_id)
        )

    @property
    def collective_chat_knowledge(self) -> tuple[dict[str, Any], ...]:
        """Conhecimento recebido pelo chat; não contém ações para executar."""
        return tuple(dict(item) for item in self._collective_chat_knowledge)

    @property
    def unhandled_collective_messages(self) -> tuple[dict[str, Any], ...]:
        """Mensagens recebidas cujo tipo ainda não possui consumidor conhecido.

        A mensagem permanece disponível para diagnóstico, mas não é interpretada,
        aceita ou incorporada automaticamente em nenhuma memória individual.
        """
        return tuple(dict(item) for item in self._unhandled_collective_messages)

    def accept_collective_semantic_message(self, message_id: int) -> bool:
        """Aceita explicitamente uma mensagem recebida para interpretação semântica."""
        if isinstance(message_id, bool) or not isinstance(message_id, int):
            raise ValueError("message_id deve ser inteiro.")
        message = self._collective_chat_messages.get(message_id)
        if message is None or message["sender_id"] == self.agent_id:
            return False
        self._accepted_collective_semantic_message_ids.add(message_id)
        self._interpret_collective_semantic_message(message)
        return True

    def _interpret_collective_semantic_message(self, message: dict[str, Any]) -> None:
        message_id = int(message["message_id"])
        if (
            self.semantic_knowledge_memory is None
            or message_id not in self._accepted_collective_semantic_message_ids
            or message_id in self._interpreted_collective_message_ids
        ):
            return
        interpreted = self.semantic_knowledge_memory.interpret(message)
        self._interpreted_collective_message_ids.add(message_id)
        if interpreted is not None:
            self._interpreted_collective_knowledge.append({
                "message_id": message_id,
                "source": message["sender_id"],
                **interpreted,
            })

    # ---- Aceite genérico de mensagens semânticas (C-B3) ---------------------
    # O que chega como interaction-result / experience-note /
    # object-property / npc-dialogue é INFORMAÇÃO, nunca
    # comando — por isso receber é aceitar: o aceite é registrado
    # (message_id → aceito/recusado + efeito aplicado) e o efeito é
    # roteado por família num interpretador único. Só a incorporação
    # ESPACIAL (oferta de mapa) continua exigindo decisão neural
    # explícita: posição muda navegação; um fato semântico só alimenta o
    # sensor coletivo (CollectiveSemanticSensor) e o banco individual.
    # NÃO é o projetor genérico de desfechos (decisão 5, pendente): a
    # lista fixa de 3 nomes do publicador automático não foi ampliada —
    # o que mudou é o lado receptor, que já era genérico por família.

    @property
    def collective_interaction_acceptances(self) -> tuple[dict[str, Any], ...]:
        """Aceites genéricos registrados: message_id → aceito/recusado + efeito."""
        return tuple(dict(item) for item in self._collective_interaction_acceptance.values())

    def accept_collective_interaction_message(self, message_id: int) -> bool:
        """Aceita explicitamente uma mensagem semântica recebida.

        Idempotente: aceitar duas vezes não duplica o registro nem a
        interpretação. Devolve False para id desconhecido, mensagem
        própria ou tipo sem interpretador conhecido.
        """
        if isinstance(message_id, bool) or not isinstance(message_id, int):
            raise ValueError("message_id deve ser inteiro.")
        message = self._collective_chat_messages.get(message_id)
        if message is None or message["sender_id"] == self.agent_id:
            return False
        if message_id in self._collective_interaction_acceptance:
            return True
        effect = self._apply_collective_interaction_effect(message)
        if effect is None:
            return False
        self._record_collective_interaction_acceptance(
            message, effect, outcome="accepted",
        )
        return True

    def ignore_collective_interaction_message(self, message_id: int) -> bool:
        """Recusa explicitamente uma mensagem semântica recebida.

        Registra a recusa (nada é interpretado nem aplicado). Uma
        mensagem já aceita não pode ser recusada depois — a informação já
        foi incorporada.
        """
        if isinstance(message_id, bool) or not isinstance(message_id, int):
            raise ValueError("message_id deve ser inteiro.")
        message = self._collective_chat_messages.get(message_id)
        if message is None or message["sender_id"] == self.agent_id:
            return False
        if message_id in self._collective_interaction_acceptance:
            return False
        effect = {"family": str(message["message_type"]), "applied": False}
        self._record_collective_interaction_acceptance(
            message, effect, outcome="refused",
        )
        return True

    def _apply_collective_interaction_effect(
        self, message: dict[str, Any],
    ) -> dict[str, Any] | None:
        """Interpretador único: roteia o efeito por família (C-B3).

        O efeito deriva dos campos do payload (``interaction``/``result``/
        ``outcome``), nunca de uma lista fixa de nomes — por isso falhas
        (entity.died, objective.failed) e vitórias (objective.completed,
        phase.won) recebidas contam como tal. A interpretação semântica
        (``semantic_knowledge_memory``) é o caminho do cérebro: sem ela
        ligada, o efeito é só o registro — o sensor coletivo não tem o
        que ler. O aceite NUNCA escreve no mapa individual (portão de
        segredo: sem coordenadas no payload, sem posição no efeito).
        """
        message_id = int(message["message_id"])
        message_type = str(message["message_type"])
        payload = message["payload"] if isinstance(message.get("payload"), dict) else {}
        if message_type == "interaction-result":
            effect: dict[str, Any] = {
                "family": "interaction-result",
                "interaction": payload.get("interaction"),
                "target_id": payload.get("target_id"),
                "result": payload.get("result"),
                "outcome": _normalize_collective_outcome(
                    payload.get("result", payload.get("outcome"))
                ),
            }
        elif message_type in {
            "experience-note", "object-property", "npc-dialogue",
        }:
            # C-B9: green-discovery SAIU desta família — não tem produtor
            # (nem o envio manual o aceita) e nunca chega aqui. Fica o
            # ramo genérico para os tipos com canal manual vivo
            # (object-property, npc-dialogue) e o experience-note.
            effect = {
                "family": message_type,
                "result": payload.get("result", payload.get("outcome")),
                "outcome": _normalize_collective_outcome(
                    payload.get("result", payload.get("outcome"))
                ),
            }
        else:
            return None
        # Interpretação semântica: revive o caminho morto em produção —
        # antes, ``accept_collective_semantic_message`` não tinha chamador
        # e isto só acontecia com aceite explícito manual.
        self._accepted_collective_semantic_message_ids.add(message_id)
        self._interpret_collective_semantic_message(message)
        return effect

    def _record_collective_interaction_acceptance(
        self, message: dict[str, Any], effect: dict[str, Any], *, outcome: str,
    ) -> None:
        """Regista o aceite/recusa em memória e, quando ligado, no banco individual (2db+x)."""
        message_id = int(message["message_id"])
        record = {
            "message_id": message_id,
            "message_type": str(message["message_type"]),
            "sender_id": message["sender_id"],
            "outcome": outcome,
            "effect": dict(effect),
        }
        self._collective_interaction_acceptance[message_id] = record
        memory = getattr(self, "individual_memory", None)
        if memory is not None:
            memory.record_knowledge(
                knowledge_key=f"collective-interaction-acceptance:{message_id}",
                kind="collective-interaction-acceptance",
                payload={
                    "message_id": message_id,
                    "message_type": record["message_type"],
                    "effect": dict(effect),
                },
                individual_id=self.agent_id,
                generation=self.generation,
                episode_id=self.episode_id,
                tick=self.world.tick,
                outcome="accepted_from_chat" if outcome == "accepted" else "refused",
                evidence={
                    "message_id": message_id,
                    "sender_id": message["sender_id"],
                    "sender_generation": message["generation"],
                    "sender_episode_id": message["episode_id"],
                    "sender_tick": message["tick"],
                    "payload": dict(message["payload"])
                    if isinstance(message.get("payload"), dict) else message.get("payload"),
                },
            )
        self._touch_observation()

    def _pull_validated_map_offers(self) -> None:
        """Puxa ofertas de mapa de descobertas validadas para este indivíduo vivo.

        Substituto do produtor "area-discovery" (descontinuado em
        ``c851b47c``): em vez de publicar coordenadas no chat semântico —
        o que o sanitizador proíbe por desenho — a oferta nasce do registro
        validado na memória coletiva. Só descobertas com DUAS fontes
        independentes viram oferta; antes da validação, nada é oferecido.
        B nunca entra aqui (é semeado por ``_seed_validated_final_point``,
        nunca via chat) e células secretas são excluídas em defesa em
        profundidade — o consumidor confirma de novo antes de aceitar.

        A oferta usa o formato legado de ``_pending_collective_map_messages``
        (o mesmo que os testes de decisão por chat já exercem): a célula
        viaja em ``payload["area"]`` com a proveniência do primeiro
        descobridor (``sender_id``/``generation``/``episode_id``/``tick``).
        O ``message_id`` deriva do ``record_id`` da descoberta — estável
        entre puxadas e entre episódios, para a deduplicação por
        ``_resolved_collective_map_message_ids`` funcionar. O indivíduo
        nunca recebe oferta de si mesmo; o cérebro decide aceitar ou
        ignorar, como antes — a oferta é informação, nunca comando.
        """
        collective_memory = getattr(self, "collective_memory", None)
        if collective_memory is None:
            return
        if self.world.tick - self._map_offer_check_tick < FINAL_POINT_RECHECK_TICKS:
            return
        self._map_offer_check_tick = self.world.tick
        reader = getattr(collective_memory, "validated_spatial_offers", None)
        if reader is None:
            return
        try:
            offers = reader(
                phase_id=self.phase.phase_id,
                phase_revision=self.phase.revision,
                authorization=self._evaluator_authorization,
            )
        except (ValueError, KeyError):
            return
        secret_cells = self._secret_semantic_cells()
        for offer in offers:
            cell = offer["cell"]
            if cell in secret_cells:
                continue
            if offer["sender_id"] == self.agent_id:
                continue
            message_id = int(offer["record_id"][:12], 16)
            if (
                message_id in self._pending_collective_map_messages
                or message_id in self._resolved_collective_map_message_ids
            ):
                continue
            self._pending_collective_map_messages[message_id] = {
                "message_id": message_id,
                "sender_id": offer["sender_id"],
                "generation": offer["generation"],
                "episode_id": offer["episode_id"],
                "tick": offer["tick"],
                "message_type": "map-offer",
                "payload": {
                    "area": {"x": cell[0], "y": cell[1]},
                    "classification": "green",
                    "discovery_id": offer["discovery_id"],
                },
            }
            self.collective_communication_stats["messages_received"] += 1

    def _drop_invalid_transition_evidence(self, message_id: int, reason: str) -> None:
        """C-B8(iii): regista a evidência inválida antes de a perder.

        O cursor já avançou no topo do laço — a mensagem nunca é relida.
        Sem registo, a perda era silenciosa; com o contador (e o rasto
        limitado a 32 entradas), a perda é observável.
        """
        self.collective_communication_stats["transition_evidence_invalid"] += 1
        dropped = self._invalid_transition_evidence
        dropped.append({"message_id": int(message_id), "reason": reason})
        if len(dropped) > 32:
            del dropped[: len(dropped) - 32]

    def _ingest_collective_messages(self) -> None:
        """Recebe mensagens novas e transforma experiências em evidência local de decisão."""
        # Ofertas de mapa não dependem da memória semântica do chat: o
        # canal vive na memória coletiva validada, e o puxão acontece
        # mesmo quando o chat semântico não está ligado.
        self._pull_validated_map_offers()
        if self.world_knowledge_memory is None:
            return
        messages = self.read_collective_messages(
            after_message_id=self._collective_message_cursor,
            limit=10_000,
        )
        for message in messages:
            self._collective_message_cursor = max(
                self._collective_message_cursor, int(message["message_id"])
            )
            payload = message["payload"]
            message_type = message["message_type"]
            chat_types = {
                # C-B9: green-discovery SAIU da allowlist — não tem
                # produtor em src/ (nem o envio manual o aceita: não está
                # na allowlist de send_collective_chat). Uma mensagem
                # legada desse tipo cai em _unhandled_collective_messages
                # (preservada, sem aceite nem interpretação). Os outros
                # tipos sem produtor AUTOMÁTICO (object-property,
                # npc-dialogue) FICAM: têm canal manual vivo
                # (send_collective_chat + entrega endereçada, testada em
                # test_collective_chat.py) — são manuais, não mortos.
                "interaction-result", "object-property",
                "npc-dialogue", "experience-note",
            }
            if message_type in chat_types:
                if message["sender_id"] != self.agent_id:
                    message_id = int(message["message_id"])
                    if message_id not in self._collective_chat_message_ids:
                        self._collective_chat_message_ids.add(message_id)
                        self._collective_chat_knowledge.append({
                            "message_id": message_id,
                            "sender_id": message["sender_id"],
                            "generation": message["generation"],
                            "episode_id": message["episode_id"],
                            "tick": message["tick"],
                            "message_type": message_type,
                            "payload": payload,
                        })
                        self._collective_chat_messages[message_id] = dict(message)
                        # C-B3: receber é aceitar COMO INFORMAÇÃO (nunca
                        # comando). O aceite genérico é registrado e o
                        # efeito roteado pelo interpretador único — antes,
                        # a mensagem parava nesta lista sem consumidor.
                        self.accept_collective_interaction_message(message_id)
                        self.collective_communication_stats["messages_received"] += 1
                continue
            if message_type == "inactivity-warning":
                # C-B8(ii): antes, só contava — o conteúdo era descartado.
                # O aviso é informação (parado sem acção = eliminação):
                # fica guardado no banco individual com proveniência, como
                # o repeated-cell-warning. Sem banco individual, continua
                # sendo só estatística. O próprio remetente não re-ingere
                # o seu aviso (auto-eco, cf. C-B4).
                if message["sender_id"] != self.agent_id:
                    individual_memory = getattr(self, "individual_memory", None)
                    if individual_memory is not None:
                        individual_memory.record_knowledge(
                            knowledge_key=f"inactivity-warning:{int(message['message_id'])}",
                            kind="inactivity-warning",
                            payload={
                                "penalty": payload.get("penalty"),
                                "stationary_steps": payload.get("stationary_steps"),
                                "lesson": payload.get("lesson"),
                            },
                            individual_id=self.agent_id,
                            generation=self.generation,
                            episode_id=self.episode_id,
                            tick=self.world.tick,
                            outcome="warning",
                            evidence={
                                "sender_id": message["sender_id"],
                                "sender_generation": message["generation"],
                                "sender_episode_id": message["episode_id"],
                                "sender_tick": message["tick"],
                                "message_payload": payload,
                            },
                        )
                    self.collective_communication_stats["messages_received"] += 1
                continue
            if message["message_type"] == "repeated-cell-warning":
                cell_ref = payload.get("cell_ref")
                if isinstance(cell_ref, str) and cell_ref:
                    self._collective_cell_warnings.setdefault(cell_ref, []).append(payload)
                    individual_memory = getattr(self, "individual_memory", None)
                    if individual_memory is not None:
                        individual_memory.record_knowledge(
                            knowledge_key=f"repeated-cell-warning:{cell_ref}",
                            kind="repeated-cell-warning",
                            payload={"cell_ref": cell_ref},
                            individual_id=self.agent_id,
                            generation=self.generation,
                            episode_id=self.episode_id,
                            tick=self.world.tick,
                            outcome="warning",
                            evidence={
                                "sender_id": message["sender_id"],
                                "sender_generation": message["generation"],
                                "sender_episode_id": message["episode_id"],
                                "sender_tick": message["tick"],
                                "message_payload": payload,
                            },
                        )
                    self.collective_communication_stats["messages_received"] += 1
                continue
            if message["message_type"] != "transition-evidence":
                if message["sender_id"] != self.agent_id:
                    self._unhandled_collective_messages.append(dict(message))
                    self.collective_communication_stats["unknown_messages"] += 1
                    self.collective_communication_stats["messages_received"] += 1
                continue
            # C-B4: sem auto-eco — o próprio remetente NÃO re-ingere a
            # evidência que publicou como se fosse coletiva (ao contrário
            # do ramo de chat acima, este ramo não excluía o remetente).
            if message["sender_id"] == self.agent_id:
                continue
            message_id = int(message["message_id"])
            context_signature = payload.get("context_signature")
            reward = payload.get("reward")
            consequences = payload.get("consequences", [])
            if not isinstance(context_signature, str) or not context_signature:
                self._drop_invalid_transition_evidence(message_id, "missing_context_signature")
                continue
            if isinstance(reward, bool) or not isinstance(reward, (int, float)):
                self._drop_invalid_transition_evidence(message_id, "invalid_reward")
                continue
            if not isinstance(consequences, list) or any(
                not isinstance(item, str) for item in consequences
            ):
                self._drop_invalid_transition_evidence(message_id, "invalid_consequences")
                continue
            # C-B5: dedup por message_id — a re-ingestão (ex.: após
            # reset() com o cursor perdido) não pode dobrar os agregados
            # nem o registro no banco individual. Mesmo padrão dos tipos
            # de chat (``_collective_chat_message_ids``).
            if message_id in self._collective_transition_evidence_message_ids:
                continue
            self._collective_transition_evidence_message_ids.add(message_id)
            # Evidência agregada por contexto; nenhuma ação é armazenada ou reproduzida.
            evidence = self._collective_context_evidence.setdefault(
                context_signature, {"reward_sum": 0.0, "count": 0, "consequences": {}}
            )
            evidence["reward_sum"] += float(reward)
            evidence["count"] += 1
            for consequence in consequences:
                evidence["consequences"][consequence] = (
                    evidence["consequences"].get(consequence, 0) + 1
                )
            # C-B4: a evidência coletiva alimenta o cérebro em QUALQUER
            # modo de recepção (``continuous`` incluído — o do
            # experimento), via overlay somente-leitura na memória
            # semântica, lido pelo SemanticMemorySensor. Antes, o
            # overlay só acontecia em ``batch`` ou com o flag ligado.
            # 2+X: a sobreposição é somente leitura (sem gravar na
            # memória individual); a própria experiência e a da linhagem
            # já estão contadas. O registro persistido segue abaixo.
            if self.semantic_memory is not None:
                sender = message["sender_id"]
                if sender not in self.collective_excluded_senders:
                    self.semantic_memory.add_collective_overlay(
                        context_signature, count=1, reward_sum=float(reward),
                        positive_count=1 if float(reward) > 0 else 0,
                        negative_count=1 if float(reward) < 0 else 0,
                    )
            # 2db+x: o efeito é registrado no banco individual (quando
            # ligado); sem ele, o agregado vive só nesta vida — o efeito
            # no cérebro (overlay acima) não depende dele.
            individual_memory = getattr(self, "individual_memory", None)
            if individual_memory is not None:
                individual_memory.record_knowledge(
                    knowledge_key=f"transition-evidence:{context_signature}",
                    kind="transition-evidence",
                    payload={
                        "context_signature": context_signature,
                        "reward_sum": evidence["reward_sum"],
                        "count": evidence["count"],
                        "consequences": evidence["consequences"],
                    },
                    individual_id=self.agent_id,
                    generation=self.generation,
                    episode_id=self.episode_id,
                    tick=self.world.tick,
                    outcome="positive" if float(reward) > 0 else "negative" if float(reward) < 0 else "neutral",
                    evidence={
                        "message_id": message_id,
                        "sender_id": message["sender_id"],
                        "sender_generation": message["generation"],
                        "sender_episode_id": message["episode_id"],
                        "sender_tick": message["tick"],
                        "reward": float(reward),
                        "consequences": consequences,
                    },
                )
            self.collective_communication_stats["messages_received"] += 1

    def _interaction_result_knowledge_key(self, target_id: str, event_name: str) -> str:
        """Chave do registo próprio de um interaction-result — inclui o tick.

        C-B10(ii): sem o tick, interacções repetidas com o mesmo alvo
        sobrescreviam a mesma linha (upsert por knowledge_key: duas
        recolhas da mesma chave em ticks diferentes deixavam 1 linha).
        A transition-evidence já incluía o tick; esta passa a incluir.
        """
        return f"interaction-result:{target_id}:{event_name}:{self.world.tick}"

    def _record_own_publication(
        self, *, knowledge_key: str, kind: str, payload: dict[str, Any], outcome: str,
        evidence: dict[str, Any],
    ) -> None:
        """Guarda no banco do próprio indivíduo o que ele vai publicar, antes de publicar.

        Assim, quando o chat apagar a mensagem, pelo menos o remetente continua com a
        informação. Sem ``individual_memory`` conectada (serviço ao vivo) não há banco
        individual: nesse caso a informação chega ao banco geral pelo arquivamento do chat
        antes da expiração.
        """
        individual_memory = getattr(self, "individual_memory", None)
        if individual_memory is None:
            return
        individual_memory.record_knowledge(
            knowledge_key=knowledge_key, kind=kind, payload=payload,
            individual_id=self.agent_id, generation=self.generation,
            episode_id=self.episode_id, tick=self.world.tick, outcome=outcome,
            evidence=evidence,
        )

    def publish_collective_message(
        self,
        message_type: str,
        payload: dict[str, Any],
        *,
        recipient_id: str | None = None,
        deferred: bool = False,
    ) -> int:
        """Envia informação pelo canal coletivo que também será herdado pelas gerações.

        ``deferred=True`` pede gravação em lote no fim da rodada (devolve 0 enquanto na fila);
        só vale para evidência agregada, nunca para informação que o remetente precise ler já.
        """
        if self.world_knowledge_memory is None:
            raise RuntimeError("A memória coletiva compartilhada não está conectada.")
        send = (
            getattr(self.world_knowledge_memory, "queue_message", None)
            if deferred else None
        ) or self.world_knowledge_memory.publish_message
        return send(
            map_id=self.spatial_map_id,
            sender_id=self.agent_id,
            generation=self.generation,
            episode_id=self.episode_id,
            tick=self.world.tick,
            message_type=message_type,
            payload=payload,
            recipient_id=recipient_id,
        )

    def _queue_collective_publication(
        self,
        message_type: str,
        payload: dict[str, Any],
        *,
        local_record: dict[str, Any] | None = None,
        deferred: bool = True,
    ) -> None:
        """Guarda uma oportunidade de partilha; o cérebro decide no próximo tick.

        C-B10(i): o registo próprio acontece aqui, UMA só vez — o item
        enfileirado guarda ``local_record=None`` para que o despacho
        posterior não volte a registar. A recusa afecta somente o
        compartilhamento: o autor conserva a sua evidência.
        """
        if local_record is not None:
            # A recusa afeta somente o compartilhamento: o autor conserva sua evidência.
            self._record_own_publication(
                knowledge_key=str(local_record["knowledge_key"]),
                kind=str(local_record["kind"]),
                payload=dict(local_record["payload"]),
                outcome=str(local_record["outcome"]),
                evidence=dict(local_record["evidence"]),
            )
        stats = self.collective_publication_stats
        if len(self._pending_collective_publications) >= 32:
            # C-B6: o descarte por teto NÃO leva o mais antigo — leva o
            # mais antigo da família de MENOR prioridade. A
            # transition-evidence só cai quando a fila é só dela.
            victim_index = min(
                range(len(self._pending_collective_publications)),
                key=lambda index: (
                    -_collective_publication_priority(
                        self._pending_collective_publications[index]["message_type"]
                    ),
                    int(self._pending_collective_publications[index].get("queued_tick", 0)),
                ),
            )
            victim = self._pending_collective_publications.pop(victim_index)
            stats["overflow_dropped"] += 1
            dropped = self.collective_publication_discards_by_type["overflow"]
            victim_type = str(victim["message_type"])
            dropped[victim_type] = dropped.get(victim_type, 0) + 1
        self._pending_collective_publications.append({
            "message_type": message_type,
            "payload": dict(payload),
            "local_record": None,
            "deferred": bool(deferred),
            "queued_tick": int(self.world.tick),
        })
        stats["queued"] += 1
        stats["max_queue_length"] = max(
            stats["max_queue_length"], len(self._pending_collective_publications)
        )
        self._touch_observation()

    def _expire_collective_publications(self) -> int:
        """Descarta oportunidades pendentes mais antigas que o limite de idade."""
        limit = self.collective_publication_max_age_ticks
        if limit is None or not self._pending_collective_publications:
            return 0
        now = int(self.world.tick)
        kept: list[dict[str, Any]] = []
        expired: list[dict[str, Any]] = []
        for item in self._pending_collective_publications:
            age = now - int(item.get("queued_tick", now))
            (expired if age > int(limit) else kept).append(item)
        if not expired:
            return 0
        self._pending_collective_publications = kept
        self.collective_publication_stats["expired"] += len(expired)
        # C-B6: a expiração também é contabilizada por família.
        expired_by_type = self.collective_publication_discards_by_type["expired"]
        for item in expired:
            family = str(item["message_type"])
            expired_by_type[family] = expired_by_type.get(family, 0) + 1
        for item in expired:
            self.world.emit_event(
                "collective_publication.expired",
                {
                    "individual_id": self.agent_id,
                    "message_type": item["message_type"],
                    "age_ticks": now - int(item.get("queued_tick", now)),
                },
                access_class=AccessClass.INDIVIDUAL,
                recipient_id=self.agent_id,
            )
        self._touch_observation()
        return len(expired)

    def collective_publication_report(self) -> dict[str, Any]:
        """Métricas de saturação, descarte e latência da fila de partilha voluntária.

        ``discarded_by_type``/``reset_discarded`` são ACUMULADOS entre
        resets (C-B6); as demais métricas são por episódio.
        """
        stats = dict(self.collective_publication_stats)
        decided = stats["published"] + stats["withheld"]
        stats["pending"] = len(self._pending_collective_publications)
        stats["publish_rate"] = stats["published"] / decided if decided else 0.0
        stats["mean_wait_ticks"] = stats["wait_ticks_total"] / decided if decided else 0.0
        stats["discarded_by_type"] = {
            kind: dict(counts)
            for kind, counts in self.collective_publication_discards_by_type.items()
        }
        stats["reset_discarded"] = sum(
            stats["discarded_by_type"].get("reset", {}).values()
        )
        return stats

    def _dispatch_collective_publication(self, candidate: dict[str, Any]) -> int:
        """Publica somente após decisão afirmativa do próprio indivíduo.

        C-B10(i): o registo próprio acontece aqui SÓ para candidatos
        directos (sem fila) — os enfileirados já foram registados em
        ``_queue_collective_publication`` e chegam com
        ``local_record=None``. Uma publicação, um registo.
        """
        local_record = candidate.get("local_record")
        if isinstance(local_record, dict):
            self._record_own_publication(
                knowledge_key=str(local_record["knowledge_key"]),
                kind=str(local_record["kind"]),
                payload=dict(local_record["payload"]),
                outcome=str(local_record["outcome"]),
                evidence=dict(local_record["evidence"]),
            )
        message_id = self.publish_collective_message(
            str(candidate["message_type"]),
            dict(candidate["payload"]),
            deferred=bool(candidate.get("deferred", True)),
        )
        self.collective_communication_stats["messages_sent"] += 1
        return message_id

    def _resolve_collective_publication_choice(
        self, choice_value: float, *, decision_id: str | None = None
    ) -> None:
        """Saída neural: valor positivo compartilha a evidência pendente; zero/negativo descarta.

        C-B6: o voto aplica-se ao item de MAIOR prioridade da fila
        (transition-evidence primeiro, depois interaction-result) — e
        não ao mais antigo. Em ticks densos, a evidência de teleporte/
        armadilha não fica atrás de 30 interaction-results à espera de
        30 decides.
        """
        self._expire_collective_publications()
        if not self._pending_collective_publications:
            return
        candidate_index = min(
            range(len(self._pending_collective_publications)),
            key=lambda index: (
                _collective_publication_priority(
                    self._pending_collective_publications[index]["message_type"]
                ),
                int(self._pending_collective_publications[index].get("queued_tick", self.world.tick)),
            ),
        )
        candidate = self._pending_collective_publications.pop(candidate_index)
        stats = self.collective_publication_stats
        stats["wait_ticks_total"] += max(
            0, int(self.world.tick) - int(candidate.get("queued_tick", self.world.tick))
        )
        if float(choice_value) > 0.0:
            self._dispatch_collective_publication(candidate)
            decision = "published"
        else:
            decision = "withheld"
        stats[decision] += 1
        action_id = self._new_action_id() if decision_id is not None else None
        self.world.emit_event(
            "collective_publication." + decision,
            {
                "individual_id": self.agent_id,
                "message_type": candidate["message_type"],
                "decision_value": float(choice_value),
            },
            actor_id=self.agent_id,
            decision_id=decision_id,
            action_id=action_id,
            consequence={"publication_status": decision},
            provenance=("neural-output",) if decision_id is not None else (),
            access_class=AccessClass.INDIVIDUAL,
            recipient_id=self.agent_id,
        )
        self._touch_observation()

    def read_collective_messages(
        self,
        *,
        after_message_id: int = 0,
        limit: int = 100,
    ) -> tuple[dict[str, Any], ...]:
        """Lê mensagens recentes ou antigas; herdeiros usam exatamente o mesmo canal."""
        if self.world_knowledge_memory is None:
            return ()
        return self.world_knowledge_memory.read_messages(
            map_id=self.spatial_map_id,
            reader_id=self.agent_id,
            after_message_id=after_message_id,
            limit=limit,
        )

    def recent_collective_messages(self, *, limit: int = 100) -> tuple[dict[str, Any], ...]:
        """As ``limit`` mensagens mais recentes visíveis a este indivíduo, em ordem crescente."""
        if self.world_knowledge_memory is None:
            return ()
        return self.world_knowledge_memory.read_recent_messages(
            map_id=self.spatial_map_id,
            reader_id=self.agent_id,
            limit=limit,
        )

    def _scheduled_collective_memory(self, context_id: str) -> tuple[dict[str, Any], ...]:
        """Consulta a memória coletiva respeitando a janela de ticks configurada.

        O cache vale só para o mesmo contexto e dentro da janela; contexto novo ou janela
        vencida consultam de fato. O cache é descartado em ``reset()``.
        """
        interval = int(self.collective_query_interval_ticks)
        if interval < 1:
            raise ValueError("collective_query_interval_ticks deve ser >= 1.")
        now = int(self.world.tick)
        cached = self._collective_query_cache
        if (
            interval > 1
            and cached is not None
            and cached[0] == context_id
            and 0 <= now - cached[1] < interval
        ):
            self.collective_query_stats["reused"] += 1
            return cached[2]
        memories = self.query_collective_memory(context_id)
        self.collective_query_stats["executed"] += 1
        self._collective_query_cache = (context_id, now, memories)
        return memories

    def query_collective_memory(
        self,
        context_id: str,
        *,
        limit: int = 100,
    ) -> tuple[dict[str, Any], ...]:
        """Consulta fatos validados apenas na fase/revisão/contexto atuais."""
        if self.collective_memory is None:
            return ()
        memories = self.collective_memory.query_for_agent(
            phase_id=self.phase.phase_id,
            phase_revision=self.phase.revision,
            context_id=context_id,
            limit=10000 if self.memory_retention_policy is not None else limit,
        )
        if self.memory_retention_policy is not None:
            memories = self.memory_retention_policy.filter_collective(
                memories, current_generation=self.generation
            )
        return memories

    def report_discovery(
        self,
        discovery_id: str,
        *,
        is_new: bool | None = None,
        context_id: str,
        metadata: dict[str, Any],
        spatial_cell: tuple[int, int] | None = None,
        spatial_link: tuple[tuple[int, int], tuple[int, int]] | None = None,
    ) -> None:
        """Registra descoberta e pontua após classificação contextual, quando conectada.

        spatial_cell (Fase E, generalizado na Fase 1): célula semântica de
        uma descoberta com localização — B (``final-point-found``) ou uma
        célula explorada (``spatial-cell:<x>:<y>``). É repassada ao
        classificador como parâmetro dedicado — nunca entra em ``metadata``
        (que vira payload da memória coletiva, memória individual e
        evidência) nem no evento do bus. Classificadores que não a aceitam
        (lambdas de teste, por exemplo) não a recebem: o parâmetro só é
        repassado quando dado. O mesmo vale para ``spatial_link`` (par de
        células de uma ligação de teleporte).
        """
        if self._finished:
            raise RuntimeError("Não é possível reportar descoberta após o encerramento do episódio.")
        if not isinstance(discovery_id, str) or not discovery_id.strip():
            raise ValueError("discovery_id não pode ser vazio.")
        if not isinstance(context_id, str) or not context_id.strip():
            raise ValueError("context_id é obrigatório para reportar uma descoberta.")
        if not isinstance(metadata, dict):
            raise TypeError("metadata deve ser um objeto/dicionário.")
        details = dict(metadata)
        # Guarda de fronteira (módulo 03): a evidência coletiva nunca
        # carrega uma observação posterior — nem da vitória nem de qualquer
        # outro produtor. A observação seguinte é dado da experiência do
        # próprio indivíduo (ExperienceStep/learning_memory); como
        # consequência de uma descoberta coletiva ela vira impressão
        # digital sensorial do local onde a descoberta aconteceu. A
        # remoção é feita aqui, na entrada, para que nenhum caminho
        # abaixo (memória coletiva, memória individual, evento
        # discovery.new) receba o campo — mesmo que um produtor futuro
        # volte a passá-lo.
        consequence = details.get("consequence")
        if isinstance(consequence, dict) and "next_observation" in consequence:
            details["consequence"] = {
                key: value for key, value in consequence.items()
                if key != "next_observation"
            }
        if any(
            key not in details
            or details[key] is None
            or details[key] == ""
            or details[key] == []
            or details[key] == {}
            for key in ("state", "action", "consequence")
        ):
            raise ValueError(
                "Descoberta válida exige evidências de state, action e consequence."
            )
        # Carimbo de interface (módulo 07): o registro guarda sob qual
        # interface de observação/ação a evidência foi produzida, para que
        # o replay só a reutilize sob a mesma interface. É um hash público
        # do contrato — não carrega conteúdo da descoberta.
        details["interface_signature"] = self.observation_interface_signature()
        became_globally_validated = False
        if self.discovery_classifier is not None:
            was_globally_validated = (
                self.discovery_validation_checker(
                    discovery_id,
                    phase_id=self.phase.phase_id,
                    phase_revision=self.phase.revision,
                    context_id=context_id,
                )
                if self.discovery_validation_checker is not None else False
            )
            classified_as_new = self.discovery_classifier(
                discovery_id,
                phase_id=self.phase.phase_id,
                phase_revision=self.phase.revision,
                individual_id=self.agent_id,
                generation=self.generation,
                episode_id=self.episode_id,
                tick=self.world.tick,
                context_id=context_id,
                metadata=details,
                **({"spatial_cell": spatial_cell} if spatial_cell is not None else {}),
                **({"spatial_link": spatial_link} if spatial_link is not None else {}),
            )
            if self.discovery_validation_checker is not None:
                independently_validated = self.discovery_validation_checker(
                    discovery_id,
                    phase_id=self.phase.phase_id,
                    phase_revision=self.phase.revision,
                    context_id=context_id,
                )
                # A confirmação da segunda fonte consolida a memória, mas não
                # transforma o segundo observador no autor da descoberta.
                # A recompensa continua pendente para o primeiro observador.
                is_new = bool(classified_as_new and independently_validated)
                became_globally_validated = bool(
                    independently_validated and not was_globally_validated
                )
            else:
                is_new = classified_as_new
        if not isinstance(is_new, bool):
            raise ValueError(
                "is_new deve ser booleano ou uma memória coletiva deve classificar a descoberta."
            )
        individual_memory = getattr(self, "individual_memory", None)
        if individual_memory is not None:
            individual_memory.record_knowledge(
                knowledge_key=f"discovery:{self.phase.phase_id}:{discovery_id}",
                kind="discovery",
                payload={
                    "discovery_id": discovery_id,
                    "context_id": context_id,
                    "metadata": details,
                },
                individual_id=self.agent_id,
                generation=self.generation,
                episode_id=self.episode_id,
                tick=self.world.tick,
                outcome="new" if is_new else "known",
                evidence={
                    "state": details.get("state"),
                    "action": details.get("action"),
                    "consequence": details.get("consequence"),
                    "metadata": details,
                },
            )
        # O evento no bus carrega só identidade e validação (módulo 11,
        # reparo do efeito colateral do módulo 10). O ``metadata`` completo
        # — state/action/consequence, com a célula — é conteúdo
        # MISSION_SECRET/RESTRICTED e fazia o barramento recusar o evento
        # ao coletor do LiveRunService (PUBLIC+INDIVIDUAL+RESTRICTED), de
        # modo que a geração ao vivo perdia todas as linhas de descoberta.
        # O score projeta só estes quatro campos (módulo 06) e o coletor só
        # usa discovery_id/individual_id; o conteúdo completo permanece no
        # banco de memória individual (record_knowledge acima, com
        # ``metadata`` e evidência) e na memória coletiva (o classificador
        # recebeu ``details``). O arquivo de episódio registra o evento
        # projetado — ver o relatório do módulo 11.
        # Módulo 21 (B1): a identidade espacial "spatial-cell:<x>:<y>" é
        # MISSION_SECRET como valor de payload (a mesma string é segredo
        # no envelope) — por isso o bus NÃO a carrega mais. A identidade
        # que viaja no bus é opaca e estável por descoberta
        # ("cell-discovery:<digest>"): o score continua deduzindo por
        # identidade, o coletor continua contando marcos por
        # ``discovery_kind``, e a célula exata vive só nas memórias, onde
        # já era classificada como segredo. O digest é só da identidade
        # espacial — não há outro conteúdo nele.
        bus_discovery_id = discovery_id
        bus_discovery_kind = discovery_id.partition(":")[0]
        if discovery_id.startswith("spatial-cell:"):
            digest = hashlib.sha256(discovery_id.encode("utf-8")).hexdigest()[:16]
            # O prefixo é neutro por desenho: "cell-discovery" denotaria
            # segredo pelo token "cell" (módulo 08) e classificaria o
            # evento inteiro como MISSION_SECRET — o coletor do operador
            # deixaria de recebê-lo. "discovery-ref" é opaco.
            bus_discovery_id = f"discovery-ref:{digest}"
        bus_payload: dict[str, Any] = {
            "individual_id": self.agent_id,
            "discovery_id": bus_discovery_id,
            "discovery_kind": bus_discovery_kind,
            "context_id": context_id,
            "globally_validated": became_globally_validated,
        }
        self.world.emit_event(
            "discovery.new" if is_new else "discovery.known",
            bus_payload,
            access_class=AccessClass.INDIVIDUAL,
            recipient_id=self.agent_id,
        )
        self._dispatch_reported_events()
        if discovery_id.startswith("spatial-cell:"):
            cell = details.get("consequence", {}).get("cell", {})
            if is_new and isinstance(cell.get("x"), int) and isinstance(cell.get("y"), int):
                self._cell_discovery_observed.add((cell["x"], cell["y"]))
        if (is_new or became_globally_validated) and discovery_id.startswith("spatial-cell:"):
            cell = details.get("consequence", {}).get("cell", {})
            x, y = cell.get("x"), cell.get("y")
            if isinstance(x, int) and isinstance(y, int):
                self.exploration_pressure.record_green(
                    # Uma descoberta pode ser registrada durante a
                    # inicialização, antes do primeiro tick do mundo. O
                    # tracker usa a convenção de ticks positivos.
                    tick=max(1, self.world.tick),
                    cell=(x, y),
                    distance_from_origin=hypot(
                        # A célula da descoberta é SEMÂNTICA: o centro é
                        # (x+0.5, y+0.5) — cell_center_world (minicélula)
                        # media ~10× menos (mesmo erro de quadro do H-G1).
                        semantic_cell_center_world((x, y))[0] - self.spawn_position.x,
                        semantic_cell_center_world((x, y))[1] - self.spawn_position.y,
                    ),
                )
                # C-B7: o experience-note também respeita o portão
                # collective_publish_enabled (antes publicava sempre que
                # havia memória de chat ligada). O voto neural continua a
                # aplicar-se pelo ramo da fila quando a decisão neural está
                # ligada; sem ela, o envio directo é a decisão explícita
                # do controlador — mas só com o portão ligado.
                if self.collective_publish_enabled and self.world_knowledge_memory is not None:
                    previous_cell = details.get("consequence", {}).get("previous_cell", {})
                    message_payload = {
                        "subject": "spatial-cell-discovery",
                        "result": "discovered",
                        "outcome": "positive",
                        "classification": "green",
                        "discovery_tick": self.world.tick,
                        "lesson": "a-new-cell-was-reached-by-this-individual",
                        "evidence": "individual-entered-a-previously-unknown-cell",
                    }
                    if (
                        self.collective_publish_decision_enabled
                        and self._neural_decision_for_next_step
                    ):
                        self._queue_collective_publication(
                            "experience-note",
                            message_payload,
                            local_record={
                                "knowledge_key": f"spatial-discovery:{self.agent_id}:{self.world.tick}",
                                "kind": "experience-note",
                                "payload": dict(message_payload),
                                "outcome": "positive",
                                "evidence": {
                                    "sender_id": self.agent_id,
                                    "origin": "own-observation",
                                },
                            },
                            deferred=False,
                        )
                    else:
                        self.send_collective_chat("experience-note", message_payload)

    def _dispatch_reported_events(self) -> None:
        """Não perde eventos explícitos reportados no último passo do episódio."""
        events = self.world.dispatch_reported_events(allowed_access=_EVALUATOR_ACCESS, authorization=self._evaluator_authorization)
        self.score_tracker.consume(events, self.world)

    def attach_brain(
        self,
        brain: BrainPort,
        *,
        brain_id: str | None = None,
        generation: int = 0,
        allow_legacy_interface: bool = False,
    ) -> None:
        if isinstance(generation, bool) or not isinstance(generation, int) or generation < 0:
            raise ValueError("generation deve ser um inteiro não negativo.")
        self.agent.attach_brain(
            brain,
            additional_input_size=self.extra_input_size + self.cooperative_input_size,
            additional_output_size=self.extra_output_size + self.cooperative_output_size,
            extra_inputs=self.observation_extra_layout(),
            allow_legacy_interface=allow_legacy_interface,
        )
        self.brain_id = brain_id
        self.generation = generation
        self.recorder.set_metadata("brain_id", brain_id)
        self.recorder.set_metadata("generation", generation)
        config = getattr(brain, "config", None)
        if config is not None:
            self.recorder.set_metadata("network_config", {
                "input_size": config.input_size,
                "hidden_layers": list(config.hidden_layers),
                "output_size": config.output_size,
                "hidden_activation": config.hidden_activation,
                "output_activation": config.output_activation,
            })
        if self.world.tick == 0 and not self.experience.steps:
            self.initial_state = IndividualSnapshot.capture(
                self.agent,
                brain_id=self.brain_id,
                generation=self.generation,
                score=self.score_tracker.score,
                extra_inputs=self.observation_extra_layout(),
            ).to_dict()
            self.recorder.record_individual_states(initial=self.initial_state)

    def run_brain(self) -> EpisodeResult:
        if self.agent.brain is None:
            raise RuntimeError("Nenhum cérebro está conectado ao indivíduo.")
        while self.status == "running":
            observation = self.observe()
            action = self.decide(observation)
            self.step(action)
        return self.result()

    def run(self, controller: Controller) -> EpisodeResult:
        while self.status == "running":
            observation = self.observe()
            self.step(controller.decide(observation))
        return self.result()

    def reset(self) -> None:
        brain = self.agent.brain
        brain_id = self.brain_id
        generation = self.generation
        discovery_classifier = self.discovery_classifier
        collective_memory = self.collective_memory
        completion_handler = self.completion_handler
        episode_memory_repository = self.episode_memory_repository
        semantic_memory = self.semantic_memory
        learning_memory = self.learning_memory
        semantic_memory_base_size = self.semantic_memory_base_size
        memory_decision_policy = self.memory_decision_policy
        episodic_replay_policy = self.episodic_replay_policy
        memory_context_resolver = self.memory_context_resolver
        cooperative_codec = self.cooperative_codec
        life_policy = self.life_policy
        progress_feedback_target = self.progress_feedback_target
        shared_episodic_memory = self.shared_episodic_memory
        world_knowledge_memory = self.world_knowledge_memory
        collective_publish_enabled = self.collective_publish_enabled
        collective_publication_max_age_ticks = self.collective_publication_max_age_ticks
        # C-B6: os contadores de descarte por família viajam para o episódio
        # novo (acumulados); as métricas por episódio recomeçam por desenho.
        collective_publication_discards_by_type = self.collective_publication_discards_by_type
        collective_query_interval_ticks = self.collective_query_interval_ticks
        collective_receive_mode = self.collective_receive_mode
        collective_evidence_overlay = self.collective_evidence_overlay
        collective_baseline = self.collective_baseline
        collective_excluded_senders = self.collective_excluded_senders
        penalty_regime = self._penalty_regime
        collective_context_evidence = self._collective_context_evidence
        collective_chat_knowledge = self._collective_chat_knowledge
        collective_chat_message_ids = self._collective_chat_message_ids
        collective_chat_messages = self._collective_chat_messages
        # C-B5: o cursor do chat sobrevive ao reset — sem ele, todo o
        # histórico era relido e a evidência de transição (sem dedup)
        # dobrava os agregados a cada geração. O conjunto de dedup e o
        # registro de aceites viajam junto, como as demais listas de
        # mensagens já faziam.
        collective_message_cursor = self._collective_message_cursor
        collective_transition_evidence_message_ids = (
            self._collective_transition_evidence_message_ids
        )
        collective_interaction_acceptance = self._collective_interaction_acceptance
        unhandled_collective_messages = self._unhandled_collective_messages
        accepted_collective_semantic_message_ids = self._accepted_collective_semantic_message_ids
        interpreted_collective_message_ids = self._interpreted_collective_message_ids
        pending_collective_map_messages = self._pending_collective_map_messages
        resolved_collective_map_message_ids = self._resolved_collective_map_message_ids
        individual_memory = getattr(self, "individual_memory", None)
        inherited_knowledge = getattr(self, "inherited_knowledge", ())
        spatial_map_id = getattr(self, "spatial_map_id", f"{self.phase.phase_id}:revision:{self.phase.revision}")
        semantic_knowledge_memory = self.semantic_knowledge_memory
        interpreted_collective_knowledge = self._interpreted_collective_knowledge
        individual_map_sensor_enabled = self.individual_map_sensor_enabled
        stagnation_features_enabled = self.stagnation_features_enabled
        contextual_planning_enabled = self.contextual_planning_enabled
        planning_penalty = self.planning_penalty
        spatial_chat_enriched_enabled = self.spatial_chat_enriched_enabled
        individual_map = self._individual_map
        individual_map_seeded = self._individual_map_seeded
        if not self._finished:
            self.recorder.detach()
        fresh = EpisodeRunner(
            self.phase,
            self.config,
            individual_id=self.agent_id,
            experiment_id=self.experiment_id,
            shared_objective_board=self.shared_objective_board,
            observation_mask=self.observation_mask,
        )
        if semantic_memory is not None or learning_memory is not None:
            # Fase C: o sensor de habilidade validada também vive na suite
            # (LearnedSkillSensor); sem a cópia, o reset perderia o canal
            # de aprendizagem junto com os sensores de memória.
            fresh_suite = fresh.agent.get_component(SensorSuite)
            fresh_suite.sensors = self.agent.get_component(SensorSuite).sensors
        fresh.cooperative_input_size = self.cooperative_input_size
        fresh.cooperative_output_size = self.cooperative_output_size
        fresh.spatial_chat_decision_enabled = self.spatial_chat_decision_enabled
        fresh.collective_publish_decision_enabled = self.collective_publish_decision_enabled
        fresh.individual_map_sensor_enabled = individual_map_sensor_enabled
        fresh.stagnation_features_enabled = stagnation_features_enabled
        fresh.contextual_planning_enabled = contextual_planning_enabled
        fresh.planning_penalty = planning_penalty
        fresh.spatial_chat_enriched_enabled = spatial_chat_enriched_enabled
        fresh._individual_map = individual_map
        fresh._individual_map_seeded = individual_map_seeded
        if brain is not None:
            # Reanexo do mesmo cérebro ao episódio novo: a interface é
            # idêntica (flags e sensores copiados). Um cérebro com interface
            # é verificado de novo; um legado sem interface, já aceito antes
            # por este runner, mantém a permissão explícita do attach original.
            fresh.attach_brain(
                brain, brain_id=brain_id, generation=generation,
                allow_legacy_interface=getattr(brain, "interface", None) is None,
            )
        fresh.discovery_classifier = discovery_classifier
        fresh.collective_memory = collective_memory
        fresh.completion_handler = completion_handler
        fresh.episode_memory_repository = episode_memory_repository
        fresh.semantic_memory = semantic_memory
        fresh.learning_memory = learning_memory
        fresh.semantic_memory_base_size = semantic_memory_base_size
        fresh.memory_decision_policy = memory_decision_policy
        fresh.episodic_replay_policy = episodic_replay_policy
        fresh.memory_context_resolver = memory_context_resolver
        fresh.cooperative_codec = cooperative_codec
        fresh.life_policy = life_policy
        fresh.progress_feedback_target = progress_feedback_target
        fresh.shared_episodic_memory = shared_episodic_memory
        fresh.world_knowledge_memory = world_knowledge_memory
        fresh.collective_publish_enabled = collective_publish_enabled
        fresh.collective_publish_decision_enabled = self.collective_publish_decision_enabled
        # C-B6: as pendências são descartadas no reset — mas CONTABILIZADAS
        # por família antes de sumir (antes, sumiam sem nenhum registo).
        # O registo próprio do autor já foi feito no enfileiramento, por
        # isso só a oportunidade de partilha se perde, não a evidência.
        for item in self._pending_collective_publications:
            family = str(item["message_type"])
            reset_discards = collective_publication_discards_by_type["reset"]
            reset_discards[family] = reset_discards.get(family, 0) + 1
        fresh.collective_publication_discards_by_type = collective_publication_discards_by_type
        fresh._pending_collective_publications = []
        fresh.collective_publication_max_age_ticks = collective_publication_max_age_ticks
        fresh.collective_query_interval_ticks = collective_query_interval_ticks
        fresh._neural_decision_for_next_step = False
        fresh.collective_receive_mode = collective_receive_mode
        fresh.collective_evidence_overlay = collective_evidence_overlay
        fresh.collective_baseline = collective_baseline
        fresh.collective_excluded_senders = collective_excluded_senders
        fresh._penalty_regime = penalty_regime
        fresh._collective_context_evidence = collective_context_evidence
        fresh._collective_chat_knowledge = collective_chat_knowledge
        fresh._collective_chat_message_ids = collective_chat_message_ids
        fresh._collective_chat_messages = collective_chat_messages
        fresh._collective_message_cursor = collective_message_cursor
        fresh._collective_transition_evidence_message_ids = (
            collective_transition_evidence_message_ids
        )
        fresh._collective_interaction_acceptance = collective_interaction_acceptance
        fresh._unhandled_collective_messages = unhandled_collective_messages
        fresh._accepted_collective_semantic_message_ids = accepted_collective_semantic_message_ids
        fresh._interpreted_collective_message_ids = interpreted_collective_message_ids
        fresh._pending_collective_map_messages = pending_collective_map_messages
        fresh._resolved_collective_map_message_ids = resolved_collective_map_message_ids
        fresh.individual_memory = individual_memory
        fresh.inherited_knowledge = inherited_knowledge
        fresh.spatial_map_id = spatial_map_id
        fresh.semantic_knowledge_memory = semantic_knowledge_memory
        fresh._interpreted_collective_knowledge = interpreted_collective_knowledge
        self.__dict__.update(fresh.__dict__)

    def result(self) -> EpisodeResult:
        if not self._finished:
            raise RuntimeError("O episódio ainda não foi finalizado.")
        data = self.recorder.to_dict()
        return EpisodeResult(
            phase_id=self.phase.phase_id,
            status=self.status,
            final_tick=self.world.tick,
            reason=self.reason,
            trajectory=tuple(self.trajectory),
            events=tuple(data["events"]),
            record_json=self.recorder.to_json(),
            score=self.score_tracker.score,
            metrics=self.score_tracker.metrics.to_dict(),
            experience=self.experience.to_dict(),
            initial_state=self.initial_state,
            final_state=IndividualSnapshot.capture(
                self.agent,
                brain_id=self.brain_id,
                generation=self.generation,
                score=self.score_tracker.score,
                extra_inputs=self.observation_extra_layout(),
            ).to_dict(),
            network_traces=tuple(data.get("network_traces", ())),
            interface_signature=self.observation_interface_signature(),
        )

    def _finish(self) -> None:
        if self._finished:
            return
        final_state = IndividualSnapshot.capture(
            self.agent,
            brain_id=self.brain_id,
            generation=self.generation,
            score=self.score_tracker.score,
            extra_inputs=self.observation_extra_layout(),
        ).to_dict()
        self.recorder.record_individual_states(final=final_state)
        if self.contextual_planning_enabled:
            self.recorder.set_metadata("contextual_planning", self.planning_summary)
        self.recorder.set_metadata("individual_diagnostics", self.individual_diagnostics())
        self.recorder.set_metadata("sensor_layout", self.sensor_layout())
        # Módulo 28 (G-1): o episódio é carimbado com a interface sob a
        # qual foi vivido — a interface não muda no meio do episódio
        # (sensores + contrato de ação + blocos extras são fixos), então o
        # carimbo do fim vale para o episódio inteiro.
        self.recorder.finish(
            outcome=self.status, final_tick=self.world.tick,
            interface_signature=self.observation_interface_signature(),
        )
        self._finished = True
        if self.completion_handler is not None:
            self.completion_handler()
