"""Infraestrutura determinística de mensagens e objetivos compartilhados."""

from dataclasses import dataclass, field
from math import ceil, floor, isfinite
from threading import RLock
from typing import Any


# Módulo 12 — gargalo de informação do canal cooperativo. A resolução da
# grade de quantização do payload transmitido. 0.05 é o padrão seguro e o
# piso do sistema: todo valor legítimo usado pela suíte (0.1, 0.25, 0.3,
# 0.5, 0.7, ...) é múltiplo de 0.05, ou seja, a comunicação legítima
# sobrevive intacta; já a precisão de float32 (~7 dígitos decimais)
# colapsa para 41 níveis por dimensão em [-1, 1] (~5,4 bits), o que torna
# inviável codificar com precisão a posição de B (que exigiria ~20 bits
# para a célula exata no mapa 400x400). Grades mais finas que o piso são
# recusadas: o gargalo é invariante de segurança, não preferência.
# Grades mais grossas (0.1, 0.25, ...) são permitidas e declaradas no
# contrato — emissor e receptor ficam vinculados à mesma resolução.
#
# Módulo 22 (A3b): a faixa [-1, 1] passa a ser INVARIANTE DO CANAL, não
# default do cérebro. O cérebro padrão usa tanh, mas a ativação é
# configurável (linear/relu) e o bus aceita publicação direta — antes
# deste módulo, (6.85, 10.55) atravessava intacto (201 níveis por float
# em [0, 10], 7,65 bits). Todo payload que entra no canal é clipado para
# [-1, 1] ANTES da quantização (em TeamMessage.__post_init__, ponto único
# de transmissão — bus.publish, snapshot e construção direta passam por
# ele — e em CooperativeDecisionCodec.publish_outputs, na fronteira do
# cérebro). A comunicação legítima (tanh, em (-1, 1)) não muda.
DEFAULT_COOPERATIVE_GRID_STEP = 0.05
COOPERATIVE_PAYLOAD_MIN = -1.0
COOPERATIVE_PAYLOAD_MAX = 1.0


def clip_cooperative_payload(
    payload: tuple[float, ...] | list[float],
) -> tuple[float, ...]:
    """Clipa cada dimensão do payload para a faixa do canal [-1, 1] (módulo 22)."""
    return tuple(
        min(COOPERATIVE_PAYLOAD_MAX, max(COOPERATIVE_PAYLOAD_MIN, float(value)))
        for value in payload
    )


def quantize_cooperative_value(value: float, step: float) -> float:
    """Arredonda um float para a grade discreta de passo ``step``.

    Arredondamento half-away-from-zero (simétrico: -0.125 -> -0.15 com
    passo 0.05), com limpeza de artefato binário (``round(..., 10)``)
    para que valores da grade sejam exatamente os decimais esperados
    (0.7, não 0.7000000000000001).
    """
    if not isfinite(value) or not isfinite(step) or step <= 0:
        raise ValueError("Valor e passo da quantização precisam ser finitos e o passo positivo.")
    scaled = value / step
    nearest = floor(scaled + 0.5) if scaled >= 0 else ceil(scaled - 0.5)
    return round(nearest * step, 10)


def quantize_cooperative_payload(
    payload: tuple[float, ...] | list[float], step: float
) -> tuple[float, ...]:
    """Quantiza cada dimensão do payload cooperativo para a grade discreta."""
    return tuple(quantize_cooperative_value(float(value), step) for value in payload)


def with_default_grid_step(contract: dict[str, Any] | None) -> dict[str, Any] | None:
    """Contrato com ``grid_step`` preenchido pelo padrão seguro quando ausente.

    Contratos construídos antes do módulo 12 não declaram resolução; a
    ausência significa o padrão (0.05), não um canal sem gargalo. Usado
    na comparação de contratos do codec, para que a igualdade continue
    semântica e não rejeite mensagens simuladas/antigas só por não
    declararem a grade.
    """
    if not isinstance(contract, dict) or "grid_step" in contract:
        return contract
    return {**contract, "grid_step": DEFAULT_COOPERATIVE_GRID_STEP}


def _validate_payload_contract(contract: dict[str, Any] | None, width: int) -> dict[str, Any]:
    """Valida e normaliza o contrato semântico de um payload cooperativo.

    Módulo 08: o contrato é obrigatório e declara, por dimensão, o que cada
    float significa. Recusa: contrato ausente, versão diferente de 1, largura
    divergente, semântica vazia, dimensões ausentes/divergentes/vazias, e
    qualquer rótulo (dimensão ou semântica) que denote segredo da missão (B).
    Módulo 12: o contrato também declara ``grid_step`` — a resolução da
    quantização aplicada na transmissão. Ausente, vale o padrão seguro
    (0.05); abaixo do piso, é recusado: sem gargalo mínimo não há canal.
    """
    if contract is None:
        raise ValueError("payload_contract é obrigatório: mensagem cooperativa sem semântica declarada é recusada.")
    if not isinstance(contract, dict):
        raise ValueError("payload_contract deve ser um objeto.")
    if contract.get("version") != 1:
        raise ValueError("Versão do payload_contract incompatível.")
    if contract.get("width") != width:
        raise ValueError("Largura do payload diverge do payload_contract.")
    semantics = contract.get("semantics")
    if not isinstance(semantics, str) or not semantics.strip():
        raise ValueError("payload_contract precisa declarar semântica.")
    dimensions = contract.get("dimensions")
    if not isinstance(dimensions, (list, tuple)) or len(dimensions) != width:
        raise ValueError("payload_contract precisa declarar uma dimensão por float do payload.")
    dimensions = [str(dimension) for dimension in dimensions]
    if any(not dimension.strip() for dimension in dimensions):
        raise ValueError("payload_contract precisa declarar um rótulo não vazio por dimensão.")
    # Rótulos que denotam segredo da missão são recusados — a declaração é o
    # ponto de controle: um canal não pode declarar que carrega B.
    from neural_link_game.memory.access_policy import label_denotes_secret
    if label_denotes_secret(semantics) or any(label_denotes_secret(dimension) for dimension in dimensions):
        raise ValueError("payload_contract declara dimensão ou semântica que denota segredo da missão.")
    # Módulo 12: resolução da quantização. O piso é o invariante do gargalo.
    grid_step = contract.get("grid_step", DEFAULT_COOPERATIVE_GRID_STEP)
    if (
        isinstance(grid_step, bool)
        or not isinstance(grid_step, (int, float))
        or not isfinite(grid_step)
    ):
        raise ValueError("payload_contract precisa declarar grid_step finito.")
    if grid_step < DEFAULT_COOPERATIVE_GRID_STEP:
        raise ValueError(
            "grid_step abaixo do mínimo do canal cooperativo "
            f"({DEFAULT_COOPERATIVE_GRID_STEP}): sem gargalo mínimo não há canal."
        )
    return {**contract, "dimensions": list(dimensions), "grid_step": float(grid_step)}


@dataclass(frozen=True, slots=True)
class TeamMessage:
    sequence: int
    sender_id: str
    recipient_id: str | None
    channel: str
    payload: tuple[float, ...]
    created_tick: int
    expires_tick: int
    payload_contract: dict[str, Any] | None = None

    def __post_init__(self) -> None:
        if self.sequence < 1 or not self.sender_id.strip() or not self.channel.strip():
            raise ValueError("Identidade/sequence/canal da mensagem inválidos.")
        if self.created_tick < 0 or self.expires_tick < self.created_tick:
            raise ValueError("Janela temporal da mensagem inválida.")
        if any(not isfinite(value) for value in self.payload):
            raise ValueError("Payload contém valor não finito.")
        # Módulo 08: o contrato é obrigatório — não existe mensagem cooperativa
        # sem semântica declarada. Um canal sem contrato é um canal opaco, e
        # um payload opaco pode codificar B sem que ninguém o declare.
        # Módulo 12: a mensagem é o ponto único de transmissão — todo payload
        # que entra no canal (via bus.publish, via snapshot ou por construção
        # direta) é quantizado aqui, na grade declarada no contrato. A
        # quantização é idempotente: um payload já na grade não muda, por
        # isso snapshots com payload quantizado carregam intactos.
        # Módulo 22 (A3b): o payload é clipado para [-1, 1] ANTES da
        # quantização — a faixa é invariante do canal, não default do
        # cérebro. Valores fora da faixa (6.85, 10.55) viram (1.0, 1.0);
        # valores legítimos (tanh) não mudam.
        validated_contract = _validate_payload_contract(self.payload_contract, len(self.payload))
        object.__setattr__(
            self, "payload",
            quantize_cooperative_payload(
                clip_cooperative_payload(self.payload),
                validated_contract["grid_step"],
            ),
        )
        object.__setattr__(self, "payload_contract", validated_contract)

    def to_dict(self) -> dict[str, Any]:
        return {
            "sequence": self.sequence, "sender_id": self.sender_id,
            "recipient_id": self.recipient_id, "channel": self.channel,
            "payload": list(self.payload), "created_tick": self.created_tick,
            "expires_tick": self.expires_tick,
            "payload_contract": dict(self.payload_contract) if self.payload_contract is not None else None,
        }


class TeamCommunicationBus:
    """Mailbox bounded, thread-safe e ordenada por sequência de publicação."""

    def __init__(self, *, capacity: int = 4096, default_ttl_ticks: int = 1) -> None:
        if isinstance(capacity, bool) or not isinstance(capacity, int) or capacity < 1:
            raise ValueError("capacity deve ser inteiro positivo.")
        if isinstance(default_ttl_ticks, bool) or not isinstance(default_ttl_ticks, int) or default_ttl_ticks < 0:
            raise ValueError("default_ttl_ticks deve ser inteiro não negativo.")
        self.capacity = capacity
        self.default_ttl_ticks = default_ttl_ticks
        self._messages: list[TeamMessage] = []
        self._sequence = 0
        self._dropped_capacity = 0
        self._lock = RLock()

    def publish(
        self, *, sender_id: str, tick: int, payload: tuple[float, ...] | list[float],
        payload_contract: dict[str, Any] | None = None,
        recipient_id: str | None = None, channel: str = "default",
        ttl_ticks: int | None = None,
    ) -> TeamMessage:
        # Módulo 08: payload_contract é obrigatório — None é recusado na
        # construção da TeamMessage (não existe mensagem sem contrato).
        if not isinstance(sender_id, str) or not sender_id.strip():
            raise ValueError("sender_id obrigatório.")
        if recipient_id is not None and (not isinstance(recipient_id, str) or not recipient_id.strip()):
            raise ValueError("recipient_id deve ser nulo ou texto não vazio.")
        if not isinstance(channel, str) or not channel.strip():
            raise ValueError("channel obrigatório.")
        if isinstance(tick, bool) or not isinstance(tick, int) or tick < 0:
            raise ValueError("tick deve ser inteiro não negativo.")
        ttl = self.default_ttl_ticks if ttl_ticks is None else ttl_ticks
        if isinstance(ttl, bool) or not isinstance(ttl, int) or ttl < 0:
            raise ValueError("ttl_ticks deve ser inteiro não negativo.")
        values = tuple(float(value) for value in payload)
        if any(not isfinite(value) for value in values):
            raise ValueError("Payload contém valor não finito.")
        with self._lock:
            self._sequence += 1
            message = TeamMessage(
                self._sequence, sender_id, recipient_id, channel, values,
                tick, tick + ttl, payload_contract,
            )
            self._messages.append(message)
            if len(self._messages) > self.capacity:
                overflow = len(self._messages) - self.capacity
                del self._messages[:overflow]
                self._dropped_capacity += overflow
            return message

    def read(
        self, *, recipient_id: str, tick: int, channel: str | None = None,
        latest_only: bool = False,
    ) -> tuple[TeamMessage, ...]:
        if not recipient_id.strip() or tick < 0:
            raise ValueError("recipient_id/tick inválidos.")
        with self._lock:
            self._messages = [item for item in self._messages if item.expires_tick >= tick]
            visible = [
                item for item in self._messages
                if item.sender_id != recipient_id
                and item.recipient_id in (None, recipient_id)
                and (channel is None or item.channel == channel)
                and item.created_tick <= tick <= item.expires_tick
            ]
            if latest_only and visible:
                return (visible[-1],)
            return tuple(visible)

    def clear(self) -> int:
        """Descarta mensagens efêmeras ao iniciar uma nova geração."""
        with self._lock:
            removed = len(self._messages)
            self._messages.clear()
            self._sequence = 0
            self._dropped_capacity = 0
            return removed

    def prune(self, tick: int) -> int:
        if isinstance(tick, bool) or not isinstance(tick, int) or tick < 0:
            raise ValueError("tick deve ser inteiro não negativo.")
        with self._lock:
            before = len(self._messages)
            self._messages = [item for item in self._messages if item.expires_tick >= tick]
            return before - len(self._messages)

    def snapshot(self, *, recipient_id: str | None = None) -> dict[str, Any]:
        """Snapshot do bus com visibilidade por destinatário (módulo 24).

        Sem ``recipient_id`` (vista do operador/auditoria), devolve só
        metadados — contagens e sequência, sem nenhuma mensagem: qualquer
        detentor do bus ver todas as mensagens de todos os pares era o
        vazamento C5. Com ``recipient_id``, devolve só as mensagens visíveis
        a ele — a mesma regra de endereçamento de :meth:`read`
        (``recipient_id`` nulo ou igual ao leitor, e nunca as próprias) —
        sem o filtro de tick/canal, que é preocupação da leitura, não do
        estado. A persistência integral usa :meth:`_snapshot_unfiltered`.
        """
        with self._lock:
            base = {
                "schema_version": 1, "capacity": self.capacity,
                "default_ttl_ticks": self.default_ttl_ticks,
                "sequence": self._sequence,
                "dropped_capacity": self._dropped_capacity,
                "queued_messages": len(self._messages),
            }
            if recipient_id is None:
                return {**base, "messages": []}
            if not isinstance(recipient_id, str) or not recipient_id.strip():
                raise ValueError("recipient_id deve ser texto não vazio.")
            return {
                **base,
                "messages": [
                    item.to_dict() for item in self._messages
                    if item.recipient_id in (None, recipient_id)
                    and item.sender_id != recipient_id
                ],
            }

    def _snapshot_unfiltered(self) -> dict[str, Any]:
        """Snapshot integral do bus (módulo 24) — USO INTERNO.

        Devolve TODAS as mensagens, sem filtro por destinatário. Os únicos
        usos legítimos são a persistência/round-trip (``from_snapshot``) e
        os seus testes. Nunca é a superfície de leitura de um membro: quem
        precisa de ler o bus usa :meth:`snapshot` com ``recipient_id`` ou
        :meth:`read`.
        """
        with self._lock:
            return {
                "schema_version": 1, "capacity": self.capacity,
                "default_ttl_ticks": self.default_ttl_ticks,
                "sequence": self._sequence,
                "dropped_capacity": self._dropped_capacity,
                "queued_messages": len(self._messages),
                "messages": [item.to_dict() for item in self._messages],
            }

    @classmethod
    def from_snapshot(cls, data: dict[str, Any]) -> "TeamCommunicationBus":
        if data.get("schema_version") != 1:
            raise ValueError("Snapshot do bus de comunicação incompatível.")
        bus = cls(
            capacity=int(data["capacity"]),
            default_ttl_ticks=int(data["default_ttl_ticks"]),
        )
        messages = []
        for item in data.get("messages", []):
            messages.append(TeamMessage(
                int(item["sequence"]), str(item["sender_id"]), item.get("recipient_id"),
                str(item["channel"]), tuple(float(value) for value in item["payload"]),
                int(item["created_tick"]), int(item["expires_tick"]),
                (dict(item["payload_contract"]) if item.get("payload_contract") is not None else None),
            ))
        if len(messages) > bus.capacity:
            raise ValueError("Snapshot excede capacidade do bus.")
        sequences = [item.sequence for item in messages]
        if sequences != sorted(set(sequences)):
            raise ValueError("Sequências de mensagem duplicadas ou fora de ordem.")
        bus._messages = messages
        bus._sequence = max(int(data["sequence"]), max(sequences, default=0))
        bus._dropped_capacity = int(data.get("dropped_capacity", 0))
        if bus._sequence < 0 or bus._dropped_capacity < 0:
            raise ValueError("Contadores do bus inválidos.")
        return bus

    @property
    def metrics(self) -> dict[str, int]:
        with self._lock:
            return {
                "queued_messages": len(self._messages),
                "dropped_capacity": self._dropped_capacity,
                "last_sequence": self._sequence,
            }


@dataclass(frozen=True, slots=True)
class ObjectiveClaim:
    objective_id: str
    owner_id: str
    expires_tick: int


class SharedObjectiveBoard:
    """Quadro de tarefas com claims temporários e conclusão compartilhada."""

    def __init__(self, objective_ids: tuple[str, ...] | list[str]) -> None:
        identifiers = tuple(objective_ids)
        if not identifiers or any(not item.strip() for item in identifiers):
            raise ValueError("O quadro exige IDs de objetivos não vazios.")
        if len(identifiers) != len(set(identifiers)):
            raise ValueError("IDs de objetivo duplicados.")
        self.objectives = identifiers
        self._claims: dict[str, ObjectiveClaim] = {}
        self._completed: set[str] = set()
        self._pending_completed: set[str] = set()
        self._active_tick: int | None = None
        self._lock = RLock()

    def claim(self, objective_id: str, owner_id: str, *, tick: int, lease_ticks: int = 1) -> bool:
        self._validate(objective_id, owner_id, tick)
        if isinstance(lease_ticks, bool) or not isinstance(lease_ticks, int) or lease_ticks < 1:
            raise ValueError("lease_ticks deve ser inteiro positivo.")
        with self._lock:
            if self._active_tick is not None and self._active_tick != tick:
                raise RuntimeError("Claim pertence a um tick diferente da transação ativa.")
            if objective_id in self._completed:
                return False
            current = self._claims.get(objective_id)
            if current is not None and current.expires_tick >= tick and current.owner_id != owner_id:
                return False
            self._claims[objective_id] = ObjectiveClaim(objective_id, owner_id, tick + lease_ticks)
            return True

    def begin_tick(self, tick: int) -> None:
        if isinstance(tick, bool) or not isinstance(tick, int) or tick < 0:
            raise ValueError("tick deve ser inteiro não negativo.")
        with self._lock:
            if self._active_tick is not None:
                raise RuntimeError("Já existe uma transação de tick ativa.")
            self._active_tick = tick
            self._pending_completed.clear()

    def end_tick(self, tick: int) -> tuple[str, ...]:
        with self._lock:
            if self._active_tick != tick:
                raise RuntimeError("Tick finalizado difere da transação ativa.")
            completed = tuple(sorted(self._pending_completed))
            self._completed.update(self._pending_completed)
            for objective_id in self._pending_completed:
                self._claims.pop(objective_id, None)
            self._pending_completed.clear()
            self._active_tick = None
            return completed

    def abort_tick(self, tick: int) -> None:
        with self._lock:
            if self._active_tick != tick:
                raise RuntimeError("Tick abortado difere da transação ativa.")
            self._pending_completed.clear()
            self._active_tick = None

    def complete(self, objective_id: str, owner_id: str, *, tick: int) -> bool:
        self._validate(objective_id, owner_id, tick)
        with self._lock:
            if self._active_tick is not None and self._active_tick != tick:
                raise RuntimeError("Conclusão pertence a um tick diferente da transação ativa.")
            if objective_id in self._completed or objective_id in self._pending_completed:
                return False
            current = self._claims.get(objective_id)
            if current is not None and current.expires_tick >= tick and current.owner_id != owner_id:
                return False
            if self._active_tick == tick:
                self._pending_completed.add(objective_id)
            else:
                self._completed.add(objective_id)
                self._claims.pop(objective_id, None)
            return True

    def release_owner(self, owner_id: str) -> int:
        with self._lock:
            owned = [key for key, claim in self._claims.items() if claim.owner_id == owner_id]
            for key in owned:
                del self._claims[key]
            return len(owned)

    def reset(self) -> None:
        """Reinicia o quadro na fronteira de uma nova geração."""
        with self._lock:
            self._claims.clear()
            self._completed.clear()
            self._pending_completed.clear()
            self._active_tick = None

    def is_completed(self, objective_id: str) -> bool:
        with self._lock:
            return objective_id in self._completed

    def release(self, objective_id: str, owner_id: str) -> bool:
        with self._lock:
            current = self._claims.get(objective_id)
            if current is None or current.owner_id != owner_id:
                return False
            del self._claims[objective_id]
            return True

    def expire(self, tick: int) -> int:
        with self._lock:
            expired = [
                key for key, claim in self._claims.items()
                if claim.expires_tick < tick
            ]
            for key in expired:
                del self._claims[key]
            return len(expired)

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "schema_version": 1, "objectives": list(self.objectives),
                "claims": [
                    {"objective_id": item.objective_id, "owner_id": item.owner_id,
                     "expires_tick": item.expires_tick}
                    for item in sorted(self._claims.values(), key=lambda value: value.objective_id)
                ],
                "completed": sorted(self._completed),
                "pending_completed": sorted(self._pending_completed),
                "active_tick": self._active_tick,
            }

    @classmethod
    def from_snapshot(cls, data: dict[str, Any]) -> "SharedObjectiveBoard":
        if data.get("schema_version") != 1:
            raise ValueError("Snapshot do quadro de objetivos incompatível.")
        board = cls(tuple(data["objectives"]))
        completed = set(data.get("completed", []))
        if not completed.issubset(board.objectives):
            raise ValueError("Snapshot contém objetivos concluídos desconhecidos.")
        claims = {}
        for item in data.get("claims", []):
            claim = ObjectiveClaim(
                str(item["objective_id"]), str(item["owner_id"]), int(item["expires_tick"])
            )
            if claim.objective_id not in board.objectives or claim.objective_id in completed:
                raise ValueError("Claim aponta para objetivo inválido ou concluído.")
            if claim.objective_id in claims or not claim.owner_id.strip() or claim.expires_tick < 0:
                raise ValueError("Claim inválido ou duplicado.")
            claims[claim.objective_id] = claim
        board._claims = claims
        board._completed = completed
        pending = set(data.get("pending_completed", []))
        if not pending.issubset(board.objectives) or pending.intersection(completed):
            raise ValueError("Snapshot contém conclusões pendentes inválidas.")
        board._pending_completed = pending
        active_tick = data.get("active_tick")
        if active_tick is not None and (
            isinstance(active_tick, bool) or not isinstance(active_tick, int) or active_tick < 0
        ):
            raise ValueError("active_tick inválido no snapshot.")
        if pending and active_tick is None:
            raise ValueError("Snapshot possui conclusões pendentes sem tick ativo.")
        board._active_tick = active_tick
        return board

    def _validate(self, objective_id: str, owner_id: str, tick: int) -> None:
        if objective_id not in self.objectives or not owner_id.strip():
            raise ValueError("Objetivo ou proprietário desconhecido.")
        if isinstance(tick, bool) or not isinstance(tick, int) or tick < 0:
            raise ValueError("tick deve ser inteiro não negativo.")

    @property
    def completed(self) -> frozenset[str]:
        with self._lock:
            return frozenset(self._completed)

    @property
    def pending(self) -> tuple[str, ...]:
        with self._lock:
            return tuple(item for item in self.objectives if item not in self._completed)


@dataclass(frozen=True, slots=True)
class TeamRole:
    role_id: str
    capabilities: tuple[str, ...]

    def __post_init__(self) -> None:
        if not self.role_id.strip() or not self.capabilities:
            raise ValueError("Papel exige ID e capacidades.")
        if any(not item.strip() for item in self.capabilities):
            raise ValueError("Capacidades não podem ser vazias.")


@dataclass(frozen=True, slots=True)
class CooperativeTeam:
    team_id: str
    member_ids: tuple[str, ...]
    roles: dict[str, TeamRole]
    board: SharedObjectiveBoard = field(compare=False)
    communication: TeamCommunicationBus = field(compare=False)

    def __post_init__(self) -> None:
        if not self.team_id.strip() or not self.member_ids:
            raise ValueError("Equipe exige ID e membros.")
        if len(self.member_ids) != len(set(self.member_ids)):
            raise ValueError("Equipe contém membros duplicados.")
        if any(not item.strip() for item in self.member_ids):
            raise ValueError("ID de membro vazio.")
        if set(self.roles) != set(self.member_ids):
            raise ValueError("Cada membro deve ter exatamente um papel.")
        if any(not isinstance(role, TeamRole) for role in self.roles.values()):
            raise TypeError("Papel de equipe inválido.")

    @property
    def role_vocabulary(self) -> tuple[str, ...]:
        return tuple(sorted({role.role_id for role in self.roles.values()}))

    def role_ids_for(self, member_ids: tuple[str, ...]) -> tuple[str, ...]:
        return tuple(self.role_for(member_id).role_id for member_id in member_ids)

    def role_for(self, member_id: str) -> TeamRole:
        try:
            return self.roles[member_id]
        except KeyError as exc:
            raise KeyError(f"Membro não pertence à equipe: {member_id}") from exc
