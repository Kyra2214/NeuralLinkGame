"""Mundo 2D mínimo e ciclo de vida de entidades."""

from copy import deepcopy
from dataclasses import dataclass
from typing import Any, Mapping

from neural_link_game.core.coordinates import Transform2D
from neural_link_game.engine.entity import WorldEntity
from neural_link_game.engine.events import (
    AccessClass,
    EventBus,
    WorldEvent,
    authorized_event_view,
    normalize_allowed_access,
)


@dataclass(frozen=True, slots=True)
class EntitySnapshot:
    entity: WorldEntity


@dataclass(frozen=True, slots=True)
class WorldSnapshot:
    tick: int
    entities: tuple[EntitySnapshot, ...]
    event_sequence: int


class World:
    """Registro ordenado de entidades e estado lógico do mundo."""

    def __init__(self, event_bus: EventBus | None = None) -> None:
        self._entities: dict[str, WorldEntity] = {}
        self._tick = 0
        self._recent_events: tuple[WorldEvent, ...] = ()
        self.events = event_bus or EventBus()
        self._experiment_id: str | None = None
        self._episode_id: str | None = None

    def configure_event_context(
        self, *, experiment_id: str | None = None, episode_id: str | None = None
    ) -> None:
        """Define o contexto dos próximos eventos sem reescrever o histórico."""
        for name, value in (("experiment_id", experiment_id), ("episode_id", episode_id)):
            if value is not None and (not isinstance(value, str) or not value.strip()):
                raise ValueError(f"{name} deve ser texto não vazio ou None.")
        self._experiment_id = experiment_id
        self._episode_id = episode_id

    @property
    def tick(self) -> int:
        return self._tick

    @property
    def recent_events(self) -> tuple[WorldEvent, ...]:
        """Eventos do tick atual — visão PÚBLICA por padrão (módulo 17).

        Antes deste módulo a propriedade devolvia os ``WorldEvent``
        inteiros a qualquer leitor direto: um evento declarado PUBLIC
        com ``goal_distance`` ou a célula de B no payload chegava em
        claro a sensores, objetivos, cenário, runner — e a qualquer
        leitor futuro — sem nenhuma declaração de autorização. Agora
        a propriedade é a visão fechada: sem declaração explícita, só
        conteúdo PUBLIC passa; cada metade não-PUBLIC vira o marcador
        ``{"redacted": True}`` (a mesma redação por metade dos módulos
        13/15/16). Nome, sequência, tick, ids e classe declarada
        continuam visíveis — o evento não some, só o conteúdo secreto.
        Quem precisa do evento inteiro declara a autorização em
        :meth:`recent_events_for`.
        """
        return tuple(authorized_event_view(event) for event in self._recent_events)

    def recent_events_for(
        self,
        allowed_access: frozenset[AccessClass] | set[AccessClass] | None = None,
    ) -> tuple[WorldEvent, ...]:
        """Eventos do tick atual para um leitor com autorização declarada.

        ``allowed_access`` é o conjunto de classes que o chamador está
        autorizado a receber (``None`` = só PUBLIC, o mesmo que a
        propriedade). A regra é a de entrega do ``EventBus`` (módulos
        06/10): o evento vem inteiro quando a classe declarada está no
        conjunto e a classe do CONTEÚDO não excede o teto do conjunto;
        fora disso, vem a visão redigida por metade. A autorização é
        declarada no ponto de chamada — ver os leitores legítimos
        (``EpisodeRunner``, ``ObjectiveSystem``, ``ScenarioSystem``,
        ``ContactSensor``) — nunca implícita.
        """
        allowed = normalize_allowed_access(allowed_access)
        return tuple(
            authorized_event_view(event, allowed) for event in self._recent_events
        )

    @property
    def entities(self) -> tuple[WorldEntity, ...]:
        return tuple(self._entities.values())

    def add_entity(self, entity: WorldEntity) -> None:
        if entity.entity_id in self._entities:
            raise ValueError(f"ID de entidade duplicado: {entity.entity_id}")
        self._entities[entity.entity_id] = entity
        self.emit_event(
            "entity.created",
            {"entity_id": entity.entity_id, "entity_type": entity.entity_type},
            access_class=AccessClass.RESTRICTED,
        )

    def remove_entity(self, entity_id: str) -> WorldEntity:
        try:
            entity = self._entities.pop(entity_id)
        except KeyError as exc:
            raise KeyError(f"Entidade inexistente: {entity_id}") from exc
        self.emit_event(
            "entity.removed",
            {"entity_id": entity_id, "entity_type": entity.entity_type},
            access_class=AccessClass.RESTRICTED,
        )
        return entity

    def get_entity(self, entity_id: str) -> WorldEntity:
        try:
            return self._entities[entity_id]
        except KeyError as exc:
            raise KeyError(f"Entidade inexistente: {entity_id}") from exc

    def get_transform(self, entity_id: str) -> Transform2D:
        return self.get_entity(entity_id).transform

    def set_transform(self, entity_id: str, transform: Transform2D) -> None:
        self.get_entity(entity_id).transform = transform
        self.emit_event(
            "entity.transformed", {"entity_id": entity_id},
            access_class=AccessClass.RESTRICTED,
        )

    def emit_event(
        self,
        event_name: str,
        payload: Mapping[str, Any],
        *,
        actor_id: str | None = None,
        target_id: str | None = None,
        decision_id: str | None = None,
        action_id: str | None = None,
        consequence: Mapping[str, Any] | None = None,
        access_class: AccessClass | None = None,
        schema_version: int = 1,
        provenance: tuple[str, ...] = (),
    ) -> WorldEvent:
        if access_class is None:
            if self.events.require_context:
                raise ValueError(
                    "Publicação normativa por World exige access_class explícita."
                )
            # Compatibilidade explicitamente limitada a mundos standalone/legados.
            access_class = AccessClass.PUBLIC
        return self.events.publish(
            self._tick, event_name, payload,
            experiment_id=self._experiment_id,
            episode_id=self._episode_id,
            actor_id=actor_id,
            target_id=target_id,
            decision_id=decision_id,
            action_id=action_id,
            consequence=consequence,
            access_class=access_class,
            schema_version=schema_version,
            provenance=provenance,
        )

    def begin_step(self) -> None:
        self._tick += 1

    def finish_step(
        self,
        *,
        allowed_access: frozenset[AccessClass] | set[AccessClass] | None = None,
    ) -> tuple[WorldEvent, ...]:
        self.emit_event("world.step", {"tick": self._tick}, access_class=AccessClass.DEBUG)
        # Despacho interno completo (módulo 18): o tuplo interno
        # ``_recent_events`` continua guardando os eventos inteiros —
        # fronteira do processo (módulos 13–15/17). O que sai pelo ponto
        # de acesso público é a visão autorizada (``recent_events_for``,
        # abaixo); o retorno de ``dispatch_pending()`` sem autorização
        # seria a visão redigida e quebraria os leitores avaliadores.
        self._recent_events = self.events.dispatch_pending_for(frozenset(AccessClass))
        return self.recent_events_for(allowed_access)

    def dispatch_reported_events(
        self,
        *,
        allowed_access: frozenset[AccessClass] | set[AccessClass] | None = None,
    ) -> tuple[WorldEvent, ...]:
        """Inclui eventos reportados após finish_step no conjunto recente do tick atual.

        O retorno é a visão autorizada dos eventos recém-despachados
        (módulo 17): sem declaração explícita, só conteúdo PUBLIC — o
        mesmo padrão fechado da propriedade ``recent_events``. O
        conjunto interno continua guardando os eventos inteiros (o
        barramento vivo é fronteira do processo, módulos 13–15); o que
        sai por aqui é a visão do chamador.
        """
        allowed = normalize_allowed_access(allowed_access)
        # Despacho interno completo (módulo 18): ver ``finish_step`` —
        # os eventos inteiros vão para o tuplo interno; o retorno é a
        # visão autorizada do chamador.
        events = self.events.dispatch_pending_for(frozenset(AccessClass))
        if events:
            self._recent_events += events
        return tuple(authorized_event_view(event, allowed) for event in events)

    def step(
        self,
        *,
        allowed_access: frozenset[AccessClass] | set[AccessClass] | None = None,
    ) -> tuple[WorldEvent, ...]:
        self.begin_step()
        return self.finish_step(allowed_access=allowed_access)

    def snapshot(self) -> WorldSnapshot:
        return WorldSnapshot(
            tick=self._tick,
            entities=tuple(
                EntitySnapshot(entity=deepcopy(entity))
                for entity in self._entities.values()
            ),
            event_sequence=self.events.sequence,
        )

    def restore(self, snapshot: WorldSnapshot) -> None:
        restored: dict[str, WorldEntity] = {}
        for item in snapshot.entities:
            entity = deepcopy(item.entity)
            if entity.entity_id in restored:
                raise ValueError(f"ID duplicado no snapshot: {entity.entity_id}")
            restored[entity.entity_id] = entity
        self._entities = restored
        self._tick = snapshot.tick
        self.events.clear_pending()
        self.events.restore_sequence(snapshot.event_sequence)
        self._recent_events = ()
