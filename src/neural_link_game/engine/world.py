"""Mundo 2D mínimo e ciclo de vida de entidades."""

import hashlib
import json
import uuid
from copy import deepcopy
from dataclasses import dataclass
from typing import Any, Mapping

from neural_link_game.core.coordinates import Transform2D
from neural_link_game.engine.entity import WorldEntity, is_goal_entity
from neural_link_game.engine.events import (
    AccessClass,
    EvaluatorAuthorization,
    EventBus,
    WorldEvent,
    authorized_event_view,
    issue_evaluator_authorization,
    normalize_allowed_access,
)


@dataclass(frozen=True, slots=True)
class EntitySnapshot:
    entity: WorldEntity


def _entities_digest(entities: Any) -> str:
    """Digest de integridade das entidades do snapshot (módulo 27, F3).

    Cobre identidade, tipo, transform e enabled — a parte do estado que
    decide onde B está. Componentes não entram (não têm serialização
    canónica): o digest detecta adulteração do snapshot ao nível das
    entidades, não uma auditoria completa do estado.
    """
    summary = sorted(
        (
            entity.entity_id,
            entity.entity_type,
            round(entity.transform.position.x, 9),
            round(entity.transform.position.y, 9),
            round(entity.transform.rotation_radians, 9),
            round(entity.transform.scale.x, 9),
            round(entity.transform.scale.y, 9),
            bool(entity.enabled),
        )
        for entity in entities
    )
    canonical = json.dumps(summary, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class WorldSnapshot:
    tick: int
    entities: tuple[EntitySnapshot, ...]
    event_sequence: int
    # Módulo 27 (F3): carimbo de vínculo — de que mundo/experimento este
    # snapshot veio. Um snapshot sem carimbo (legado, construído à mão) é
    # tratado como sem escopo (ver :meth:`World.restore`).
    world_id: str = ""
    experiment_id: str | None = None
    episode_id: str | None = None
    phase_id: str | None = None
    phase_revision: str | None = None
    entities_digest: str = ""
    # Módulo 29 (C4): True quando o snapshot é a VISÃO REDIGIDA
    # (``snapshot()`` padrão, sem as entidades de objetivo) — um snapshot
    # redigido NÃO é restaurável (não é o mundo inteiro). False é o
    # snapshot integral do avaliador (``snapshot_for`` com capability).
    redacted: bool = False


class World:
    """Registro ordenado de entidades e estado lógico do mundo."""

    def __init__(self, event_bus: EventBus | None = None) -> None:
        self._entities: dict[str, WorldEntity] = {}
        self._tick = 0
        self._recent_events: tuple[WorldEvent, ...] = ()
        self.events = event_bus or EventBus()
        self._experiment_id: str | None = None
        self._episode_id: str | None = None
        self._phase_id: str | None = None
        self._phase_revision: str | None = None
        # Identidade do objeto-mundo (módulo 27, F3): o snapshot carimba de
        # que mundo veio; o restore só repõe o MESMO mundo (restart) ou um
        # mundo do mesmo escopo / um mundo vazio (recuperação). O id
        # sobrevive a pickle/deepcopy (atributo comum); um mundo novo tem
        # sempre um id novo.
        self._world_id: str = uuid.uuid4().hex
        # Journal de restores (módulo 27, F3): cada restore aceite fica
        # registado — de onde veio, quando, com que digest.
        self._restore_log: tuple[dict[str, Any], ...] = ()
        # Capability do avaliador para uso INTERNO do mundo (módulo 23):
        # ``finish_step``/``dispatch_reported_events`` esvaziam a fila
        # integral para o tuplo interno ``_recent_events`` e o ``step``
        # publica o evento DEBUG — operações do avaliador. A capability
        # é privada e nunca exposta: quem segura o mundo não a obtém pela
        # API pública; sistemas do avaliador recebem a sua própria do
        # ``EpisodeRunner`` na construção.
        self._evaluator_authorization = issue_evaluator_authorization()

    def configure_event_context(
        self, *, experiment_id: str | None = None, episode_id: str | None = None,
        phase_id: str | None = None, phase_revision: str | int | None = None,
    ) -> None:
        """Define o contexto dos próximos eventos sem reescrever o histórico.

        O contexto é também o escopo do snapshot (módulo 27, F3): o
        ``restore`` só aceita snapshots do mesmo escopo.
        """
        for name, value in (("experiment_id", experiment_id), ("episode_id", episode_id),
                            ("phase_id", phase_id)):
            if value is not None and (not isinstance(value, str) or not value.strip()):
                raise ValueError(f"{name} deve ser texto não vazio ou None.")
        if phase_revision is not None and (
            isinstance(phase_revision, bool)
            or not isinstance(phase_revision, (str, int))
            or not str(phase_revision).strip()
        ):
            raise ValueError("phase_revision deve ser texto/inteiro não vazio ou None.")
        self._experiment_id = experiment_id
        self._episode_id = episode_id
        self._phase_id = phase_id
        self._phase_revision = (
            None if phase_revision is None else str(phase_revision)
        )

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
        authorization: EvaluatorAuthorization | None = None,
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

        Módulo 23: o conjunto declarado diz O QUÊ o leitor pede; a
        capability do avaliador (``authorization=``) é o que autoriza
        conteúdo acima de PUBLIC. Sem ela, o teto efetivo é PUBLIC —
        um detentor comum que declare FULL recebe visões redigidas.
        """
        allowed = normalize_allowed_access(allowed_access)
        return tuple(
            authorized_event_view(event, allowed, authorization=authorization)
            for event in self._recent_events
        )

    @property
    def entities(self) -> tuple[WorldEntity, ...]:
        """Entidades do mundo — visão PÚBLICA por padrão (módulo 20).

        Antes deste módulo a propriedade devolvia TODAS as entidades,
        inclusive a de objetivo (B): quem segurasse o ``World`` resolvia
        a posição de B com ``get_entity("goal").transform`` — a exclusão
        existia só nos sensores (``ProximitySensor``/``RaySensor`` filtram
        B), não no ponto de acesso. Agora a visão padrão exclui as
        entidades de objetivo (:func:`engine.entity.is_goal_entity` —
        tipo ``"goal"`` ou zona circular ``GOAL``): sensores, física de
        consulta e qualquer leitor futuro sem autorização declarada não
        veem B — nem por iteração, nem por id. Quem precisa da entidade
        de objetivo (física, objetivos, cenário, loader) declara a
        autorização em :meth:`entities_for`/:meth:`get_entity_for`, com
        ``MISSION_SECRET`` no conjunto. A existência de B continua
        visível pelo fluxo de eventos (o nome ``goal.reached`` é PUBLIC
        por desenho, módulos 17/19); o que some aqui é a posição.
        """
        return tuple(
            entity for entity in self._entities.values()
            if not is_goal_entity(entity)
        )

    def entities_for(
        self,
        allowed_access: frozenset[AccessClass] | set[AccessClass] | None = None,
    ) -> tuple[WorldEntity, ...]:
        """Entidades do mundo para um leitor com autorização declarada.

        A regra é a de entrega do ``EventBus`` (módulos 06/10/17): a
        entidade de objetivo tem classe de conteúdo ``MISSION_SECRET``
        — a mais restritiva da ordem — então o tuplo completo só é
        devolvido quando ``MISSION_SECRET`` está no conjunto declarado
        (``None`` = só PUBLIC, o mesmo que a propriedade). Fora disso,
        vale a visão padrão (sem B). A autorização é declarada no ponto
        de chamada — ver os leitores legítimos (``PhysicsSystem``,
        ``ObjectiveSystem``, ``ScenarioSystem``, ``PhaseLoader``) — nunca
        implícita. Sensores NÃO usam este método: são lado do indivíduo
        e leem a visão padrão, que já exclui B.
        """
        allowed = normalize_allowed_access(allowed_access)
        if AccessClass.MISSION_SECRET in allowed:
            return tuple(self._entities.values())
        return self.entities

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
        """Remove a entidade e a devolve (superfície de mutação do avaliador).

        A remoção de uma entidade de objetivo exige autorização declarada
        (:meth:`remove_entity_for`): remover B devolve a entidade inteira,
        com a posição — é uma leitura pelo caminho da mutação. Sem ela,
        a recusa é observável (``ValueError``), como em
        :meth:`get_entity`.
        """
        return self.remove_entity_for(entity_id)

    def remove_entity_for(
        self,
        entity_id: str,
        allowed_access: frozenset[AccessClass] | set[AccessClass] | None = None,
    ) -> WorldEntity:
        allowed = normalize_allowed_access(allowed_access)
        entity = self._entities.get(entity_id)
        if entity is None:
            raise KeyError(f"Entidade inexistente: {entity_id}")
        if is_goal_entity(entity) and AccessClass.MISSION_SECRET not in allowed:
            raise ValueError(
                "Entidade de objetivo exige autorização declarada "
                "(remove_entity_for com MISSION_SECRET no conjunto)."
            )
        entity = self._entities.pop(entity_id)
        self.emit_event(
            "entity.removed",
            {"entity_id": entity_id, "entity_type": entity.entity_type},
            access_class=AccessClass.RESTRICTED,
        )
        return entity

    def get_entity(self, entity_id: str) -> WorldEntity:
        """Entidade por id — visão PÚBLICA por padrão (módulo 20).

        A entidade de objetivo (B) não é devolvida sem autorização
        declarada: a recusa é observável (``ValueError`` com o motivo,
        sem a posição), nunca um retorno silenciosamente vazio nem a
        entidade com o transform zerado. Quem precisa dela declara a
        autorização em :meth:`get_entity_for`. Entidade inexistente
        continua sendo ``KeyError``, como antes.
        """
        return self.get_entity_for(entity_id)

    def get_entity_for(
        self,
        entity_id: str,
        allowed_access: frozenset[AccessClass] | set[AccessClass] | None = None,
    ) -> WorldEntity:
        """Entidade por id para um leitor com autorização declarada.

        ``allowed_access`` é o conjunto de classes que o chamador está
        autorizado a receber (``None`` = só PUBLIC, o mesmo que
        :meth:`get_entity`). A entidade de objetivo só é devolvida
        quando ``MISSION_SECRET`` está no conjunto — a mesma regra de
        :meth:`entities_for`, e a mesma validação ansiosa de
        :func:`normalize_allowed_access` (conjunto vazio, string solta
        ou membro que não é ``AccessClass`` levanta ``ValueError``
        antes de qualquer leitura).
        """
        allowed = normalize_allowed_access(allowed_access)
        try:
            entity = self._entities[entity_id]
        except KeyError as exc:
            raise KeyError(f"Entidade inexistente: {entity_id}") from exc
        if is_goal_entity(entity) and AccessClass.MISSION_SECRET not in allowed:
            raise ValueError(
                "Entidade de objetivo exige autorização declarada "
                "(get_entity_for com MISSION_SECRET no conjunto)."
            )
        return entity

    def get_transform(self, entity_id: str) -> Transform2D:
        """Transform da entidade — visão PÚBLICA por padrão (módulo 20).

        Mesma regra de :meth:`get_entity`: o transform de B (a posição)
        não é devolvido sem autorização declarada
        (:meth:`get_transform_for`).
        """
        return self.get_transform_for(entity_id)

    def get_transform_for(
        self,
        entity_id: str,
        allowed_access: frozenset[AccessClass] | set[AccessClass] | None = None,
    ) -> Transform2D:
        """Transform da entidade para um leitor com autorização declarada."""
        return self.get_entity_for(entity_id, allowed_access).transform

    def set_transform(self, entity_id: str, transform: Transform2D) -> None:
        """Move a entidade — visão PÚBLICA por padrão (módulo 20).

        Mover a entidade de objetivo exige autorização declarada
        (:meth:`set_transform_for`): o ``get`` interno recusaria B, e
        mover sem ler seria o mesmo acesso por outro nome.
        """
        self.set_transform_for(entity_id, transform)

    def set_transform_for(
        self,
        entity_id: str,
        transform: Transform2D,
        allowed_access: frozenset[AccessClass] | set[AccessClass] | None = None,
    ) -> None:
        self.get_entity_for(entity_id, allowed_access).transform = transform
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
        authorization: EvaluatorAuthorization | None = None,
        # Módulo 27 (C-1): destinatário do conteúdo INDIVIDUAL.
        recipient_id: str | None = None,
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
            authorization=authorization,
            recipient_id=recipient_id,
        )

    def begin_step(self) -> None:
        self._tick += 1

    def finish_step(
        self,
        *,
        allowed_access: frozenset[AccessClass] | set[AccessClass] | None = None,
        authorization: EvaluatorAuthorization | None = None,
    ) -> tuple[WorldEvent, ...]:
        self.emit_event(
            "world.step", {"tick": self._tick},
            access_class=AccessClass.DEBUG,
            authorization=self._evaluator_authorization,
        )
        # Despacho interno completo (módulo 18): o tuplo interno
        # ``_recent_events`` continua guardando os eventos inteiros —
        # fronteira do processo (módulos 13–15/17). O que sai pelo ponto
        # de acesso público é a visão autorizada (``recent_events_for``,
        # abaixo); o retorno de ``dispatch_pending()`` sem autorização
        # seria a visão redigida e quebraria os leitores avaliadores.
        # Módulo 23: o esvaziamento integral apresenta a capability
        # interna do mundo; o retorno usa a capability do chamador.
        self._recent_events = self.events.dispatch_pending_for(
            frozenset(AccessClass), authorization=self._evaluator_authorization
        )
        return self.recent_events_for(allowed_access, authorization=authorization)

    def dispatch_reported_events(
        self,
        *,
        allowed_access: frozenset[AccessClass] | set[AccessClass] | None = None,
        authorization: EvaluatorAuthorization | None = None,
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
        events = self.events.dispatch_pending_for(
            frozenset(AccessClass), authorization=self._evaluator_authorization
        )
        if events:
            self._recent_events += events
        return tuple(
            authorized_event_view(event, allowed, authorization=authorization)
            for event in events
        )

    def step(
        self,
        *,
        allowed_access: frozenset[AccessClass] | set[AccessClass] | None = None,
        authorization: EvaluatorAuthorization | None = None,
    ) -> tuple[WorldEvent, ...]:
        self.begin_step()
        return self.finish_step(allowed_access=allowed_access, authorization=authorization)

    @property
    def restore_log(self) -> tuple[dict[str, Any], ...]:
        """Restores aceites neste mundo (módulo 27, F3) — journal em memória."""
        return self._restore_log

    def snapshot(self) -> WorldSnapshot:
        """Cópia profunda do estado do mundo — VISÃO REDIGIDA (módulo 29, C4).

        Antes deste módulo o snapshot era INTEGRAL por desenho (a
        segunda porta do módulo 20: incluía a entidade de objetivo com
        a posição, e era restaurável por qualquer detentor do mundo).
        Agora o padrão é a visão redigida — a mesma regra da
        propriedade :attr:`entities` (módulo 20): as entidades de
        objetivo (:func:`engine.entity.is_goal_entity`) NÃO viajam no
        snapshot. O ``repr`` do dataclass não imprime B, e o snapshot
        devolvido NÃO é restaurável (:meth:`restore` recusa snapshots
        redigidos — não são o mundo inteiro). Quem precisa do snapshot
        integral e restaurável (restart de fase) é o avaliador, em
        :meth:`snapshot_for`, com a capability do avaliador.
        """
        return self._build_snapshot(redacted=True)

    def snapshot_for(
        self, authorization: EvaluatorAuthorization | None = None,
    ) -> WorldSnapshot:
        """Snapshot INTEGRAL do mundo — só para o avaliador (módulo 29, C4).

        Sem a capability do avaliador a recusa é observável
        (``ValueError``): o snapshot integral inclui a entidade de
        objetivo com a posição, e sem ele o ``restore`` não
        reconstruiria a missão. Os chamadores legítimos são os
        sistemas do avaliador que guardam o snapshot inicial para
        reiniciar a fase (``SimulationRunner``,
        ``ManualPhaseSession``) — cada um apresenta a sua própria
        capability; a capability interna do mundo NUNCA é usada aqui
        (ela serviria o chamador, não o mundo). O snapshot integral
        continua carimbado (módulo 27, F3): o ``restore`` recusa
        snapshots de outro escopo ou adulterados.
        """
        from neural_link_game.engine.events import is_evaluator_authorization

        if not is_evaluator_authorization(authorization):
            raise ValueError(
                "O snapshot integral do mundo exige a capability do "
                "avaliador (snapshot_for com authorization=<redacted>"
                "o snapshot padrão, redigido."
            )
        return self._build_snapshot(redacted=False)

    def _build_snapshot(self, *, redacted: bool) -> WorldSnapshot:
        """Constrói o snapshot (integral ou redigido) com o carimbo F3."""
        if redacted:
            visible = tuple(
                entity for entity in self._entities.values()
                if not is_goal_entity(entity)
            )
        else:
            visible = tuple(self._entities.values())
        entities = tuple(
            EntitySnapshot(entity=deepcopy(entity)) for entity in visible
        )
        return WorldSnapshot(
            tick=self._tick,
            entities=entities,
            event_sequence=self.events.sequence,
            world_id=self._world_id,
            experiment_id=self._experiment_id,
            episode_id=self._episode_id,
            phase_id=self._phase_id,
            phase_revision=self._phase_revision,
            entities_digest=_entities_digest(
                item.entity for item in entities
            ),
            redacted=redacted,
        )

    def restore(self, snapshot: WorldSnapshot) -> None:
        """Repõe o mundo a partir de um snapshot do MESMO escopo (módulo 27, F3).

        A regra, por ordem:

        1. o MESMO mundo (``world_id`` igual) — restart de fase — sempre
           aceite, mesmo que o contexto tenha sido reconfigurado depois
           do snapshot (o restart é do próprio mundo);
        2. divergência de escopo — o snapshot carimba experimento,
           episódio, fase ou revisão e o mundo-alvo conhece outro valor
           nessa dimensão — recusada (``ValueError``);
        3. snapshot com escopo e mundo-alvo sem escopo — recusada, SALVO
           se o alvo for um mundo vazio (sem entidades e tick 0): a
           recuperação adota o escopo do snapshot (o mundo vazio passa
           a ser o mundo do snapshot);
        4. ambos sem escopo e alvo não-vazio, de outro mundo — recusada
           (é o caso da sonda F3: dois mundos sem contexto, um com o
           objetivo noutro lugar; sem escopo, nada prova que o snapshot
           é deste mundo);
        5. digest — um snapshot carimbado cujas entidades não casam com
           o digest foi adulterado — recusado.

        Um snapshot SEM carimbo (legado, construído à mão: ``world_id``
        vazio e sem digest) é tratado como sem escopo e cai nas regras 3
        e 4 — não há como verificar a origem, então só um mundo vazio o
        aceita. O restore aceite fica no :attr:`restore_log` e, quando o
        alvo era vazio, o mundo adota o escopo do snapshot.
        """
        if not isinstance(snapshot, WorldSnapshot):
            raise TypeError("restore exige um WorldSnapshot.")
        # Módulo 29 (C4): um snapshot redigido não é o mundo inteiro —
        # não é restaurável. A recusa vem antes do digest (que é
        # auto-consistente na visão redigida) para que o motivo seja
        # observável.
        if snapshot.redacted:
            raise ValueError(
                "Snapshot redigido não pode ser restaurado: use o "
                "snapshot integral do avaliador (snapshot_for)."
            )
        if snapshot.entities_digest:
            actual = _entities_digest(item.entity for item in snapshot.entities)
            if actual != snapshot.entities_digest:
                raise ValueError(
                    "Snapshot adulterado: o digest das entidades não confere."
                )
        if snapshot.world_id and snapshot.world_id == self._world_id:
            # Regra 1: o mesmo mundo — restart.
            self._apply_restore(snapshot)
            return
        scope = (
            ("experiment_id", snapshot.experiment_id, self._experiment_id),
            ("episode_id", snapshot.episode_id, self._episode_id),
            ("phase_id", snapshot.phase_id, self._phase_id),
            ("phase_revision", snapshot.phase_revision, self._phase_revision),
        )
        for name, stamped, target in scope:
            if stamped is not None and target is not None and stamped != target:
                raise ValueError(
                    f"Snapshot pertence a outro {name}: {stamped!r} != {target!r}."
                )
        snapshot_scoped = any(stamped is not None for _, stamped, _ in scope)
        target_scoped = any(target is not None for _, _, target in scope)
        target_fresh = not self._entities and self._tick == 0
        if snapshot_scoped and not target_scoped and not target_fresh:
            raise ValueError(
                "Snapshot com escopo não pode ser restaurado num mundo sem "
                "escopo que já tem estado — só o mesmo mundo, um mundo do "
                "mesmo escopo ou um mundo vazio (recuperação)."
            )
        if not snapshot_scoped and not target_scoped:
            if not target_fresh:
                raise ValueError(
                    "Snapshot sem escopo não pode ser restaurado num mundo "
                    "com estado que não é o mundo de origem — só o mesmo "
                    "mundo (restart) ou um mundo vazio (recuperação)."
                )
        self._apply_restore(snapshot)
        if not target_scoped and snapshot_scoped:
            # Recuperação num mundo vazio: o mundo adota o escopo do snapshot.
            self._experiment_id = snapshot.experiment_id
            self._episode_id = snapshot.episode_id
            self._phase_id = snapshot.phase_id
            self._phase_revision = snapshot.phase_revision

    def _apply_restore(self, snapshot: WorldSnapshot) -> None:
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
        # Módulo 21 (B5): o restore rebobina o tempo — a linha de base do
        # tick monótono do barramento volta ao tick do snapshot, senão a
        # primeira publicação após o restart seria recusada.
        self.events._reset_tick_baseline(snapshot.tick)
        self._recent_events = ()
        self._restore_log = self._restore_log + ({
            "tick": snapshot.tick,
            "world_id": snapshot.world_id,
            "experiment_id": snapshot.experiment_id,
            "episode_id": snapshot.episode_id,
            "phase_id": snapshot.phase_id,
            "phase_revision": snapshot.phase_revision,
            "entities_digest": snapshot.entities_digest,
        },)
