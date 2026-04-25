"""
app/logger.py — Sistema de logs profissional com arquivo rotativo
J.A.R.V.I.S. v5.0
"""

import logging
import logging.handlers
from pathlib import Path
from datetime import datetime
from app.config_loader import get

_logger = None

def _setup() -> logging.Logger:
    global _logger
    if _logger:
        return _logger

    level_str = get("logging", "level", "INFO")
    level = getattr(logging, level_str.upper(), logging.INFO)

    logger = logging.getLogger("jarvis")
    logger.setLevel(level)
    logger.handlers.clear()

    # Console handler
    ch = logging.StreamHandler()
    ch.setLevel(level)
    fmt = logging.Formatter("[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s", "%H:%M:%S")
    ch.setFormatter(fmt)
    logger.addHandler(ch)

    # File handler (rotativo)
    if get("logging", "file_enabled", True):
        log_path = Path(get("logging", "file_path", "logs/jarvis.log"))
        log_path.parent.mkdir(parents=True, exist_ok=True)
        max_mb = get("logging", "max_file_mb", 10)
        backups = get("logging", "backup_count", 3)
        fh = logging.handlers.RotatingFileHandler(
            str(log_path),
            maxBytes=max_mb * 1024 * 1024,
            backupCount=backups,
            encoding="utf-8",
        )
        fh.setLevel(level)
        fh.setFormatter(fmt)
        logger.addHandler(fh)

    _logger = logger
    return _logger


def get_logger(name: str = "jarvis") -> logging.Logger:
    base = _setup()
    if name == "jarvis":
        return base
    return base.getChild(name)


# Atalhos globais
def info(msg: str, *a):  get_logger().info(msg, *a)
def debug(msg: str, *a): get_logger().debug(msg, *a)
def warn(msg: str, *a):  get_logger().warning(msg, *a)
def error(msg: str, *a): get_logger().error(msg, *a)
