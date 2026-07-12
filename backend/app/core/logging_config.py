"""Logging configuration helpers.

Most setup is done via `core.config.configure_logging()`. This module
exists so other code can simply do `from app.core.logging_config import
get_logger` and get a properly-named logger.
"""
from __future__ import annotations

import logging

from .config import configure_logging

# Idempotent: only configure once.
if not logging.getLogger().handlers:
    configure_logging()


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
