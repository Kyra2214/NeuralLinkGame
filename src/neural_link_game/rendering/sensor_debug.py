"""Visualização dos sensores em modo de depuração.

A construção do quadro (``build_sensor_debug_frame``) é pura e não depende de Tkinter:
ela chama os mesmos sensores da ``SensorSuite`` e converte o resultado em geometria
de mundo. O desenho (``SensorDebugPainter``) apenas projeta essa geometria em um
Canvas, de modo que raios, alvos e alcances nunca divergem do que foi entregue ao
cérebro. Esta camada é somente leitura: não altera mundo, sensores nem observações.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from neural_link_game.contracts import EntityId, WorldPort
from neural_link_game.core.coordinates import Vector2
from neural_link_game.domain.sensors import (
    ContactSensor,
    GoalVectorSensor,
    ProximitySensor,
    RaySensor,
    SensorSuite,
)

# Categorias de _entity_category_code: 0 = nada, 1 = sólido, 2 = inimigo,
# 3 = chegada, 4 = chave, 5 = perigo, 6 = outro.
CATEGORY_COLORS: dict[int, str] = {
    0: "#5C6B7C",
    1: "#C58A43",
    2: "#A94343",
    3: "#48A878",
    4: "#E4C84A",
    5: "#E8743B",
    6: "#4389C5",
}
CATEGORY_NAMES: dict[int, str] = {
    0: "nada",
    1: "sólido",
    2: "inimigo",
    3: "chegada",
    4: "chave",
    5: "perigo",
    6: "outro",
}


@dataclass(frozen=True, slots=True)
class SensorDebugRay:
    index: int
    start: Vector2
    end: Vector2
    distance: float
    max_distance: float
    category: int
    hit: bool


@dataclass(frozen=True, slots=True)
class SensorDebugLink:
    """Linha do observador até o alvo escolhido por um sensor de vetor/proximidade."""

    sensor: str
    start: Vector2
    end: Vector2
    distance: float
    max_distance: float
    delivered: bool
    target_type: str


@dataclass(frozen=True, slots=True)
class SensorDebugRange:
    """Círculo de alcance de um sensor, centrado no observador."""

    sensor: str
    center: Vector2
    radius: float


@dataclass(frozen=True, slots=True)
class SensorDebugReading:
    """Valores entregues por um sensor, com a posição no vetor de observação."""

    sensor: str
    offset: int
    values: tuple[float, ...]


@dataclass(frozen=True, slots=True)
class SensorDebugFrame:
    observer_id: EntityId
    origin: Vector2
    rays: tuple[SensorDebugRay, ...]
    links: tuple[SensorDebugLink, ...]
    ranges: tuple[SensorDebugRange, ...]
    readings: tuple[SensorDebugReading, ...]
    contact: bool

    @property
    def observation(self) -> tuple[float, ...]:
        values: list[float] = []
        for reading in self.readings:
            values.extend(reading.values)
        return tuple(values)


def build_sensor_debug_frame(
    world: WorldPort,
    observer_id: EntityId,
    suite: SensorSuite,
) -> SensorDebugFrame:
    """Reexecuta os sensores da suite e descreve sua geometria no mundo."""
    observer = world.get_entity(observer_id)
    origin = observer.transform.position
    rays: list[SensorDebugRay] = []
    links: list[SensorDebugLink] = []
    ranges: list[SensorDebugRange] = []
    readings: list[SensorDebugReading] = []
    contact = False
    offset = 0
    for sensor in suite.sensors:
        values = tuple(float(value) for value in sensor.read(world, observer_id))
        if len(values) != sensor.descriptor.output_size:
            raise ValueError(
                f"Sensor {sensor.descriptor.name} retornou dimensão inesperada."
            )
        readings.append(SensorDebugReading(sensor.descriptor.name, offset, values))
        offset += len(values)
        if isinstance(sensor, RaySensor):
            for hit in sensor.trace(world, observer_id):
                rays.append(SensorDebugRay(
                    hit.index, hit.origin, hit.end, hit.distance,
                    hit.max_distance, hit.category, hit.hit,
                ))
        elif isinstance(sensor, GoalVectorSensor):
            ranges.append(SensorDebugRange(sensor.descriptor.name, origin, sensor.max_distance))
            link = _link_to(world, observer_id, sensor.descriptor.name, sensor.max_distance,
                            sensor.nearest_target(world, observer_id), origin)
            if link is not None:
                links.append(link)
        elif isinstance(sensor, ProximitySensor):
            ranges.append(SensorDebugRange(sensor.descriptor.name, origin, sensor.max_distance))
            link = _link_to(world, observer_id, sensor.descriptor.name, sensor.max_distance,
                            sensor.nearest_target(world, observer_id), origin)
            if link is not None:
                links.append(link)
        elif isinstance(sensor, ContactSensor):
            contact = bool(values and values[0] > 0.5)
    return SensorDebugFrame(
        observer_id=observer_id,
        origin=origin,
        rays=tuple(rays),
        links=tuple(links),
        ranges=tuple(ranges),
        readings=tuple(readings),
        contact=contact,
    )


def _link_to(
    world: WorldPort,
    observer_id: EntityId,
    sensor_name: str,
    max_distance: float,
    target: Any,
    origin: Vector2,
) -> SensorDebugLink | None:
    if target is None:
        return None
    end = target.transform.position
    delta = end - origin
    distance = (delta.x * delta.x + delta.y * delta.y) ** 0.5
    return SensorDebugLink(
        sensor=sensor_name,
        start=origin,
        end=end,
        distance=distance,
        max_distance=max_distance,
        delivered=distance <= max_distance,
        target_type=target.entity_type,
    )


def format_readout(frame: SensorDebugFrame, *, precision: int = 2) -> tuple[str, ...]:
    """Linhas de texto com o que cada sensor entregou, na ordem do vetor."""
    if precision < 0:
        raise ValueError("precision não pode ser negativo.")
    lines = [f"Sensores de {frame.observer_id} ({len(frame.observation)} valores)"]
    for reading in frame.readings:
        end = reading.offset + len(reading.values) - 1
        span = f"[{reading.offset}]" if not reading.values or end == reading.offset else f"[{reading.offset}:{end}]"
        shown = ", ".join(f"{value:.{precision}f}" for value in reading.values[:8])
        if len(reading.values) > 8:
            shown += ", …"
        lines.append(f"{reading.sensor} {span}: {shown}")
    return tuple(lines)


class SensorDebugPainter:
    """Projeta um ``SensorDebugFrame`` em um Canvas Tkinter (ou objeto compatível)."""

    def __init__(
        self,
        *,
        show_ranges: bool = True,
        show_links: bool = True,
        show_readout: bool = False,
    ) -> None:
        self.show_ranges = show_ranges
        self.show_links = show_links
        self.show_readout = show_readout

    def paint(self, canvas: Any, camera: Any, frame: SensorDebugFrame) -> None:
        origin = camera.world_to_screen(frame.origin)
        if self.show_ranges:
            for sensor_range in frame.ranges:
                radius = sensor_range.radius * camera.zoom
                canvas.create_oval(
                    origin.x - radius, origin.y - radius,
                    origin.x + radius, origin.y + radius,
                    outline="#394553", dash=(2, 6), fill="",
                )
        for ray in frame.rays:
            start = camera.world_to_screen(ray.start)
            end = camera.world_to_screen(ray.end)
            color = CATEGORY_COLORS.get(ray.category, CATEGORY_COLORS[6])
            canvas.create_line(
                start.x, start.y, end.x, end.y,
                fill=color, width=2 if ray.hit else 1,
                dash=() if ray.hit else (4, 4),
            )
            if ray.hit:
                canvas.create_oval(
                    end.x - 3, end.y - 3, end.x + 3, end.y + 3,
                    fill=color, outline="",
                )
        if self.show_links:
            for link in frame.links:
                start = camera.world_to_screen(link.start)
                end = camera.world_to_screen(link.end)
                canvas.create_line(
                    start.x, start.y, end.x, end.y,
                    fill="#48A878" if link.delivered else "#5C6B7C",
                    dash=() if link.delivered else (2, 4),
                    arrow="last",
                )
        if frame.contact:
            canvas.create_oval(
                origin.x - 14, origin.y - 14, origin.x + 14, origin.y + 14,
                outline="#A94343", width=2, fill="",
            )
        if self.show_readout:
            canvas.create_text(
                12, 130, anchor="nw",
                text="\n".join(format_readout(frame)),
                fill="#AAB6C4",
                font=("TkFixedFont", 9),
            )


def sensor_debug_frames_for_world(world: WorldPort) -> tuple[SensorDebugFrame, ...]:
    """Um quadro por entidade que possui ``SensorSuite``."""
    frames: list[SensorDebugFrame] = []
    for entity in world.entities:
        if not entity.enabled:
            continue
        suite = entity.components.try_get(SensorSuite)
        if suite is None:
            continue
        frames.append(build_sensor_debug_frame(world, entity.entity_id, suite))
    return tuple(frames)
