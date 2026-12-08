"""Infraestrutura determinística de mensagens e objetivos compartilhados."""

from dataclasses import dataclass, field
from math import isfinite
from threading import RLock
from typing import Any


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
        if self.payload_contract is not None:
            if not isinstance(self.payload_contract, dict):
                raise ValueError("payload_contract deve ser um objeto.")
            if self.payload_contract.get("version") != 1:
                raise ValueError("Versão do payload_contract incompatível.")
            if self.payload_contract.get("width") != len(self.payload):
                raise ValueError("Largura do payload diverge do payload_contract.")
            if not isinstance(self.payload_contract.get("semantics"), str) or not self.payload_contract["semantics"].strip():
                raise ValueError("payload_contract precisa declarar semântica.")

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
        recipient_id: str | None = None, channel: str = "default",
        ttl_ticks: int | None = None, payload_contract: dict[str, Any] | None = None,
    ) -> TeamMessage:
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

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "schema_version": 1, "capacity": self.capacity,
                "default_ttl_ticks": self.default_ttl_ticks,
                "sequence": self._sequence,
                "dropped_capacity": self._dropped_capacity,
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
