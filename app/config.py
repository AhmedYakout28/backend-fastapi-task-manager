"""Application configuration helpers."""

import logging
import os
import sys

DEFAULT_DATABASE_PATH = "factory-stress-lab.db"
DEFAULT_LOG_LEVEL = "INFO"


def get_database_path() -> str:
    """Return the SQLite database path from the environment."""
    return os.getenv("DATABASE_PATH", DEFAULT_DATABASE_PATH)


def get_log_level() -> str:
    """Return the configured logging level."""
    return os.getenv("LOG_LEVEL", DEFAULT_LOG_LEVEL)


def configure_logging() -> None:
    """Configure root logging: stdout sink plus optional file sink.

    Set LOG_FILE to also write logs to that file.
    """
    level = get_log_level()
    root = logging.getLogger()
    root.setLevel(level)
    for handler in list(root.handlers):
        root.removeHandler(handler)
        handler.close()
    formatter = logging.Formatter(
        "%(asctime)s %(levelname)s %(name)s %(message)s"
    )
    stdout_handler = logging.StreamHandler(sys.stdout)
    stdout_handler.setFormatter(formatter)
    root.addHandler(stdout_handler)
    log_file = os.getenv("LOG_FILE")
    if log_file:
        file_handler = logging.FileHandler(log_file)
        file_handler.setFormatter(formatter)
        root.addHandler(file_handler)
