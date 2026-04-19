from __future__ import annotations

import logging
import sys
from pathlib import Path


def build_logger(log_path: Path | None = None, verbose: bool = False) -> logging.Logger:
    logger = logging.getLogger("yoink")
    logger.setLevel(logging.DEBUG if verbose else logging.INFO)
    logger.handlers.clear()

    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S")
    sh = logging.StreamHandler(sys.stderr)
    sh.setFormatter(fmt)
    logger.addHandler(sh)

    if log_path:
        fh = logging.FileHandler(log_path, encoding="utf-8")
        fh.setFormatter(fmt)
        logger.addHandler(fh)

    return logger


class YtdlpLoggerAdapter:
    """Adapter satisfying yt-dlp's logger protocol (debug/warning/error methods)."""

    def __init__(self, logger: logging.Logger) -> None:
        self._log = logger

    def debug(self, msg: str) -> None:
        if msg.startswith("[debug]"):
            self._log.debug(msg)
        else:
            self._log.info(msg)

    def warning(self, msg: str) -> None:
        self._log.warning(msg)

    def error(self, msg: str) -> None:
        self._log.error(msg)
