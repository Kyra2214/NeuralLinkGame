"""Codificação fixa de mensagens como entradas/saídas neurais cooperativas."""
from dataclasses import dataclass
from math import isfinite

from neural_link_game.cooperation.team import TeamCommunicationBus


@dataclass(frozen=True, slots=True)
class CooperativeDecisionCodec:
    """Converte mailbox em vetor fixo e separa ação de payload transmitido.

    A rede cooperativa usa input_size = local_input_size + max_messages *
    (1 + message_payload_size) e output_size = action_size + message_payload_size.
    O primeiro valor de cada slot identifica o emissor por índice normalizado.
    """

    bus: TeamCommunicationBus
    member_ids: tuple[str, ...]
    member_id: str
    local_input_size: int
    action_size: int
    message_payload_size: int
    max_messages: int = 4
    channel: str = "default"

    def __post_init__(self) -> None:
        if not self.member_ids or len(self.member_ids) != len(set(self.member_ids)):
            raise ValueError("member_ids precisa ser uma lista única e não vazia.")
        if self.member_id not in self.member_ids:
            raise ValueError("member_id não pertence à equipe.")
        for name in ("local_input_size", "action_size", "message_payload_size", "max_messages"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"{name} deve ser inteiro positivo.")
        if not self.channel.strip():
            raise ValueError("channel obrigatório.")

    @property
    def input_size(self) -> int:
        return self.local_input_size + self.max_messages * (1 + self.message_payload_size)

    @property
    def output_size(self) -> int:
        return self.action_size + self.message_payload_size

    def encode_observation(self, local_values: tuple[float, ...], *, tick: int) -> tuple[float, ...]:
        if len(local_values) != self.local_input_size:
            raise ValueError("Dimensão da observação local incompatível.")
        local = tuple(float(value) for value in local_values)
        if any(not isfinite(value) for value in local):
            raise ValueError("Observação local contém valor não finito.")
        roster = {member_id: index for index, member_id in enumerate(self.member_ids)}
        messages = self.bus.read(
            recipient_id=self.member_id, tick=tick, channel=self.channel,
        )[-self.max_messages:]
        slots: list[float] = []
        for message in messages:
            if message.sender_id not in roster:
                continue
            sender_code = (
                roster[message.sender_id] / max(1, len(self.member_ids) - 1)
                if len(self.member_ids) > 1 else 0.0
            )
            payload = list(message.payload[:self.message_payload_size])
            payload.extend([0.0] * (self.message_payload_size - len(payload)))
            slots.extend([sender_code, *payload])
        required = self.max_messages * (1 + self.message_payload_size)
        slots.extend([0.0] * (required - len(slots)))
        return (*local, *slots)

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
        self.bus.publish(
            sender_id=self.member_id, tick=tick, channel=self.channel,
            payload=payload,
        )
        return action
