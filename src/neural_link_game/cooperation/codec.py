"""Codificação fixa de mensagens como entradas/saídas neurais cooperativas."""
from dataclasses import dataclass
from math import isfinite

from neural_link_game.cooperation.team import (
    DEFAULT_COOPERATIVE_GRID_STEP,
    TeamCommunicationBus,
    clip_cooperative_payload,
    with_default_grid_step,
)


@dataclass(frozen=True, slots=True)
class CooperativeDecisionCodec:
    """Converte mailbox em vetor fixo e separa ação de payload transmitido.

    A rede cooperativa usa input_size = local_input_size + max_messages *
    (1 + message_payload_size) e output_size = action_size + message_payload_size.
    O primeiro valor de cada slot identifica o emissor por índice normalizado.
    """

    bus: TeamCommunicationBus | None
    member_ids: tuple[str, ...]
    member_id: str
    local_input_size: int
    action_size: int
    message_payload_size: int
    max_messages: int = 4
    channel: str = "default"
    role_id: str | None = None
    role_vocabulary: tuple[str, ...] = ()
    # Rótulos declarados por dimensão do payload. Módulo 08: o protocolo
    # cooperativo é aprendido — o cérebro decide o que emitir — por isso o
    # padrão honesto é "sinal cooperativo aprendido, dimensão i", e não um
    # significado inventado. Quem declara outro significado passa pela
    # validação do módulo 08 (comprimento, rótulos não vazios, sem segredo).
    payload_dimensions: tuple[str, ...] | None = None
    # Módulo 12: resolução da grade de quantização aplicada na transmissão
    # (ver team.DEFAULT_COOPERATIVE_GRID_STEP). O padrão é o piso seguro;
    # valores mais grossos são permitidos e entram no contrato, vinculando
    # emissor e receptor à mesma resolução. Abaixo do piso é recusado.
    payload_grid_step: float = DEFAULT_COOPERATIVE_GRID_STEP

    def __post_init__(self) -> None:
        if not self.member_ids or len(self.member_ids) != len(set(self.member_ids)):
            raise ValueError("member_ids precisa ser uma lista única e não vazia.")
        if self.member_id not in self.member_ids:
            raise ValueError("member_id não pertence à equipe.")
        for name in ("local_input_size", "action_size"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"{name} deve ser inteiro positivo.")
        if (
            isinstance(self.message_payload_size, bool)
            or not isinstance(self.message_payload_size, int)
            or self.message_payload_size < 0
        ):
            raise ValueError("message_payload_size deve ser não negativo.")
        if (
            isinstance(self.max_messages, bool)
            or not isinstance(self.max_messages, int)
            or self.max_messages < 0
        ):
            raise ValueError("max_messages deve ser não negativo.")
        if self.message_payload_size and (self.bus is None or self.max_messages < 1):
            raise ValueError("Payload de comunicação exige bus e slots.")
        if not self.message_payload_size and self.max_messages:
            raise ValueError("max_messages deve ser zero sem payload de comunicação.")
        if len(self.role_vocabulary) != len(set(self.role_vocabulary)):
            raise ValueError("role_vocabulary contém papéis duplicados.")
        if self.role_id is None and self.role_vocabulary:
            raise ValueError("role_id é obrigatório quando há vocabulário de papéis.")
        if self.role_id is not None and self.role_id not in self.role_vocabulary:
            raise ValueError("role_id não pertence ao vocabulário.")
        if any(not item.strip() for item in self.role_vocabulary):
            raise ValueError("role_vocabulary contém papel vazio.")
        if not self.channel.strip():
            raise ValueError("channel obrigatório.")
        # Módulo 08: dimensões declaradas do payload. O padrão é o rótulo
        # honesto de protocolo aprendido; dimensões declaradas passam pela
        # mesma validação do contrato (ver team._validate_payload_contract).
        if self.payload_dimensions is None:
            object.__setattr__(
                self, "payload_dimensions",
                tuple(f"cooperative_signal_{index}" for index in range(self.message_payload_size)),
            )
        elif len(self.payload_dimensions) != self.message_payload_size:
            raise ValueError("payload_dimensions precisa ter uma dimensão por float do payload.")
        elif any(not isinstance(item, str) or not item.strip() for item in self.payload_dimensions):
            raise ValueError("payload_dimensions precisa de um rótulo não vazio por dimensão.")
        else:
            from neural_link_game.memory.access_policy import label_denotes_secret
            if any(label_denotes_secret(item) for item in self.payload_dimensions):
                raise ValueError("payload_dimensions declara dimensão que denota segredo da missão.")
        # Módulo 12: a resolução é parâmetro do contrato, com piso seguro.
        if (
            isinstance(self.payload_grid_step, bool)
            or not isinstance(self.payload_grid_step, (int, float))
            or not isfinite(self.payload_grid_step)
        ):
            raise ValueError("payload_grid_step deve ser um número finito.")
        if self.payload_grid_step < DEFAULT_COOPERATIVE_GRID_STEP:
            raise ValueError(
                "payload_grid_step abaixo do mínimo do canal cooperativo "
                f"({DEFAULT_COOPERATIVE_GRID_STEP})."
            )

    @property
    def input_size(self) -> int:
        return (
            self.local_input_size
            + len(self.role_vocabulary)
            + self.max_messages * (1 + self.message_payload_size)
        )

    @property
    def output_size(self) -> int:
        return self.action_size + self.message_payload_size

    @property
    def payload_contract(self) -> dict[str, object]:
        """Contrato semântico do vetor transmitido pela saída cooperativa.

        Módulo 08: além de versão/largura/texto livre, o contrato declara
        uma dimensão por float. A igualdade exata no ``encode_observation``
        vincula emissor e receptor ao mesmo contrato declarado.
        Módulo 12: o contrato também declara ``grid_step``, a resolução da
        quantização na transmissão — emissor e receptor ficam vinculados à
        mesma grade.
        """
        return {
            "id": f"{self.channel}.cooperative_payload",
            "version": 1,
            "width": self.message_payload_size,
            "semantics": "saída cooperativa numérica ordenada por dimensão",
            "dimensions": list(self.payload_dimensions or ()),
            "grid_step": float(self.payload_grid_step),
        }

    def encode_observation(self, local_values: tuple[float, ...], *, tick: int) -> tuple[float, ...]:
        if len(local_values) != self.local_input_size:
            raise ValueError("Dimensão da observação local incompatível.")
        local = tuple(float(value) for value in local_values)
        if any(not isfinite(value) for value in local):
            raise ValueError("Observação local contém valor não finito.")
        roster = {member_id: index for index, member_id in enumerate(self.member_ids)}
        role_values = tuple(
            1.0 if role == self.role_id else 0.0
            for role in self.role_vocabulary
        )
        messages = (
            self.bus.read(
                recipient_id=self.member_id, tick=tick, channel=self.channel,
            )[-self.max_messages:]
            if self.bus is not None and self.message_payload_size else ()
        )
        slots: list[float] = []
        for message in messages:
            if message.sender_id not in roster:
                continue
            message_contract = getattr(message, "payload_contract", None)
            # Módulo 08: o contrato é obrigatório (TeamMessage o impõe) e a
            # igualdade é exata — inclui as dimensões declaradas. Mensagem
            # sem contrato ou com contrato diferente é recusada, não decodificada.
            # Módulo 12: a comparação preenche o grid_step ausente com o
            # padrão seguro (ver team.with_default_grid_step), para que
            # contratos construídos antes do módulo 12 — que não declaram
            # resolução — continuem comparáveis semanticamente.
            if with_default_grid_step(message_contract) != with_default_grid_step(self.payload_contract):
                raise ValueError("Contrato semântico do payload cooperativo incompatível.")
            sender_code = (
                roster[message.sender_id] / max(1, len(self.member_ids) - 1)
                if len(self.member_ids) > 1 else 0.0
            )
            payload = list(message.payload[:self.message_payload_size])
            payload.extend([0.0] * (self.message_payload_size - len(payload)))
            slots.extend([sender_code, *payload])
        required = self.max_messages * (1 + self.message_payload_size)
        slots.extend([0.0] * (required - len(slots)))
        return (*local, *role_values, *slots)

    def publish_outputs(self, outputs: tuple[float, ...], *, tick: int) -> tuple[float, ...]:
        if len(outputs) != self.output_size:
            raise ValueError(
                f"Rede cooperativa deve emitir {self.output_size} valores; recebeu {len(outputs)}."
            )
        values = tuple(float(value) for value in outputs)
        if any(not isfinite(value) for value in values):
            raise ValueError("Saída cooperativa contém valor não finito.")
        action = values[:self.action_size]
        payload = values[self.action_size:]
        if self.message_payload_size:
            if self.bus is None:
                raise RuntimeError("Bus ausente para saída de comunicação.")
            # Módulo 22 (A3b): a faixa [-1, 1] é invariante do canal —
            # o payload é clipado aqui, na fronteira do cérebro, antes de
            # chegar ao bus (que clipa de novo em TeamMessage). A ação
            # NÃO é clipada: ela é controle local, não transmissão.
            payload = clip_cooperative_payload(payload)
            self.bus.publish(
                sender_id=self.member_id, tick=tick, channel=self.channel,
                payload=payload, payload_contract=self.payload_contract,
            )
        return action
