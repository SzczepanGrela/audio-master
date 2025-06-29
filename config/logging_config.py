
import logging
import sys
from logging import LogRecord
from typing import Dict

__all__ = ["MaxLevelFilter", "LevelColorFormatter", "setup_logging"]

# ANSI escape codes for coloring log output
CYAN: str = "\x1b[36m"
GREEN: str = "\x1b[32m"
YELLOW: str = "\x1b[33m"
RED: str = "\x1b[31m"
MAGENTA: str = "\x1b[35m"
RESET: str = "\x1b[0m"


class MaxLevelFilter(logging.Filter):

    max_level: int

    def __init__(self, max_level: int) -> None:

        super().__init__()
        self.max_level = max_level

    def filter(self, record: LogRecord) -> bool:

        return record.levelno <= self.max_level


class LevelColorFormatter(logging.Formatter):


    LEVEL_COLORS: Dict[int, str] = {
        logging.DEBUG: CYAN,
        logging.INFO: GREEN,
        logging.WARNING: YELLOW,
        logging.ERROR: RED,
        logging.CRITICAL: MAGENTA,
    }

    def format(self, record: LogRecord) -> str:

        color = self.LEVEL_COLORS.get(record.levelno, RESET)
        formatted = super().format(record)
        return f"{color}{formatted}{RESET}"


def setup_logging(level: int = logging.DEBUG) -> None:

    root = logging.getLogger()

    # Remove any existing handlers
    for handler in list(root.handlers):
        root.removeHandler(handler)

    root.setLevel(level)

    message_format: str = "%(asctime)s - %(levelname)-5s - %(message)s"
    date_format: str = "%Y-%m-%d %H:%M:%S"

    # Handler for DEBUG & INFO → stdout
    stdout_handler = logging.StreamHandler(sys.stdout)
    stdout_handler.setLevel(logging.DEBUG)
    stdout_handler.addFilter(MaxLevelFilter(logging.INFO))
    stdout_handler.setFormatter(
        LevelColorFormatter(message_format, datefmt=date_format)
    )

    # Handler for WARNING+ → stderr
    stderr_handler = logging.StreamHandler(sys.stderr)
    stderr_handler.setLevel(logging.WARNING)
    stderr_handler.setFormatter(
        LevelColorFormatter(message_format, datefmt=date_format)
    )

    root.addHandler(stdout_handler)
    root.addHandler(stderr_handler)
