"""Configurações explícitas para simulações reproduzíveis."""

from dataclasses import dataclass
from math import isfinite

from neural_link_game.core.errors import ConfigurationError


@dataclass(frozen=True, slots=True)
class SimulationConfig:
    """Parâmetros temporais e de aleatoriedade do motor.

    O tempo é medido em segundos de simulação. Coordenadas usam unidades
    abstratas do mundo e não pixels de tela.
    """

    seed: int = 0
    fixed_delta_seconds: float = 1.0 / 60.0
    max_steps_per_episode: int = 10_000
    max_duration_seconds: float | None = None

    def __post_init__(self) -> None:
        if isinstance(self.seed, bool) or not isinstance(self.seed, int):
            raise ConfigurationError("seed deve ser um número inteiro.")
        if not isfinite(self.fixed_delta_seconds) or self.fixed_delta_seconds <= 0:
            raise ConfigurationError("fixed_delta_seconds deve ser maior que zero.")
        if isinstance(self.max_steps_per_episode, bool) or not isinstance(self.max_steps_per_episode, int) or self.max_steps_per_episode <= 0:
            raise ConfigurationError("max_steps_per_episode deve ser inteiro positivo.")
        if self.max_duration_seconds is not None:
            if (
                isinstance(self.max_duration_seconds, bool)
                or not isinstance(self.max_duration_seconds, (int, float))
                or not isfinite(self.max_duration_seconds)
                or self.max_duration_seconds <= 0
            ):
                raise ConfigurationError("max_duration_seconds deve ser positivo e finito.")


@dataclass(frozen=True, slots=True)
class ProjectConfig:
    """Configuração central da aplicação, composta por configurações de domínio."""

    schema_version: int = 1
    simulation: SimulationConfig = SimulationConfig()
    log_level: str = "INFO"

    def __post_init__(self) -> None:
        if self.schema_version != 1:
            raise ConfigurationError("Versão de configuração não suportada.")
        if self.log_level not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ConfigurationError("log_level inválido.")
