"""Contratos entre os subsistemas do NeuralLinkGame.

Os protocolos evitam que motor, indivíduo, cenário e cérebro
dependam das implementações concretas uns dos outros.
"""

from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from neural_link_game.domain.phase import PhaseDocument

from neural_link_game.core.coordinates import Transform2D, Vector2


EntityId = str
EventPayload = dict[str, Any]


@runtime_checkable
class Component(Protocol):
    """Componente anexável a uma entidade."""

    def on_attach(self, entity_id: EntityId) -> None: ...

    def on_detach(self) -> None: ...


@runtime_checkable
class IndividualPort(Protocol):
    """Interface pública do indivíduo; observação depende do mundo, ação não expõe o corpo."""

    @property
    def entity_id(self) -> EntityId: ...

    def observe(self, world: "WorldPort") -> tuple[float, ...]: ...

    def apply_action(self, action: tuple[float, ...], delta_seconds: float) -> None: ...


@runtime_checkable
class ObservationSource(Protocol):
    """Origem de observações permitidas para um indivíduo."""

    def observe(self, observer_id: EntityId) -> tuple[float, ...]: ...


@runtime_checkable
class ActionReceiver(Protocol):
    """Interface de ações exposta pelo indivíduo ao cérebro."""

    def apply_action(self, action: tuple[float, ...], delta_seconds: float) -> None: ...


@runtime_checkable
class ScenarioBehavior(Protocol):
    """Comportamento de entidade do cenário, separado do cérebro neural."""

    def update(self, world: "WorldPort", entity: Any, delta_seconds: float) -> None: ...


@runtime_checkable
class WorldPort(Protocol):
    """Superfície mínima do mundo oferecida aos subsistemas.

    Os acessores de entidade são FECHADOS por padrão (módulo 20): a
    propriedade ``entities`` e ``get_entity``/``get_transform``/
    ``set_transform``/``remove_entity`` não devolvem a entidade de
    objetivo (B) — nem por iteração, nem por id. Quem precisa dela
    (física, objetivos, cenário, loader — funções do avaliador)
    declara a autorização nas variantes ``*_for`` com ``MISSION_SECRET``
    no conjunto. Sensores leem a visão padrão, que já exclui B.
    """

    @property
    def entities(self) -> tuple[Any, ...]:
        """Entidades do mundo, sem a entidade de objetivo (módulo 20)."""
        ...

    def entities_for(self, allowed_access: Any = None) -> tuple[Any, ...]:
        """Entidades do mundo para um leitor com autorização declarada (módulo 20).

        O tuplo completo (incluindo B) só é devolvido quando
        ``MISSION_SECRET`` está no conjunto declarado; fora disso, vale
        a visão padrão da propriedade ``entities``.
        """
        ...

    @property
    def recent_events(self) -> tuple[Any, ...]: ...

    def recent_events_for(
        self, allowed_access: Any = None, authorization: Any = None
    ) -> tuple[Any, ...]:
        """Eventos recentes para um leitor com autorização declarada (módulo 17).

        ``allowed_access`` é o conjunto de classes autorizado (``None`` =
        só PUBLIC, o mesmo que a propriedade ``recent_events``). Sensores
        e subsistemas que leem eventos declaram aqui a autorização de
        que precisam — nunca recebem o evento inteiro por padrão.
        Módulo 23: o conjunto diz O QUÊ o leitor pede; a capability do
        avaliador (``authorization=``) é o que autoriza conteúdo acima
        de PUBLIC — sem ela, o teto efetivo é PUBLIC.
        """
        ...

    def get_entity(self, entity_id: EntityId) -> Any:
        """Entidade por id, sem a entidade de objetivo (módulo 20)."""
        ...

    def get_entity_for(self, entity_id: EntityId, allowed_access: Any = None) -> Any:
        """Entidade por id para um leitor com autorização declarada (módulo 20)."""
        ...

    def get_transform(self, entity_id: EntityId) -> Transform2D:
        """Transform da entidade, sem o de B (módulo 20)."""
        ...

    def get_transform_for(
        self, entity_id: EntityId, allowed_access: Any = None
    ) -> Transform2D:
        """Transform da entidade para um leitor com autorização declarada (módulo 20)."""
        ...

    def set_transform(self, entity_id: EntityId, transform: Transform2D) -> None:
        """Move a entidade — recusa B sem autorização (módulo 20)."""
        ...

    def set_transform_for(
        self, entity_id: EntityId, transform: Transform2D, allowed_access: Any = None
    ) -> None:
        """Move a entidade para um leitor com autorização declarada (módulo 20)."""
        ...

    def remove_entity(self, entity_id: EntityId) -> Any:
        """Remove a entidade — recusa B sem autorização (módulo 20)."""
        ...

    def remove_entity_for(self, entity_id: EntityId, allowed_access: Any = None) -> Any:
        """Remove a entidade para um leitor com autorização declarada (módulo 20)."""
        ...

    def emit_event(self, event_name: str, payload: EventPayload) -> None: ...


@runtime_checkable
class BrainPort(Protocol):
    """Contrato cérebro-indivíduo: observações entram, ações saem."""

    @property
    def input_size(self) -> int: ...

    @property
    def output_size(self) -> int: ...

    def decide(self, observation: tuple[float, ...]) -> tuple[float, ...]: ...


@runtime_checkable
class BrainRepository(Protocol):
    """Persistência de redes neurais autorais."""

    def load(self, brain_id: str) -> Any: ...

    def save(self, brain_id: str, brain: BrainPort) -> Path: ...


@runtime_checkable
class PhaseRepository(Protocol):
    """Persistência de documentos de fase versionados."""

    def load(self, phase_id: str) -> "PhaseDocument": ...

    def save(self, phase: "PhaseDocument") -> Path: ...
