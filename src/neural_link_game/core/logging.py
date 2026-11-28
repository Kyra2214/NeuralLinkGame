"""Configuração de logging sem impor handlers à aplicação hospedeira."""

import logging


def configure_logging(
    level: int = logging.INFO,
    *,
    logger_name: str = "neural_link_game",
) -> logging.Logger:
    """Configura um logger nomeado sem duplicar handlers."""
    logger = logging.getLogger(logger_name)
    logger.setLevel(level)
    logger.propagate = False

    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter(
                "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
            )
        )
        logger.addHandler(handler)

    return logger
