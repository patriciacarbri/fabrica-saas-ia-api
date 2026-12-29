"""Secrets arrive as files, one per secret, and never leave through the logs."""

import logging
import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

FOLDER = Path("/run/secrets")
MINIMUM_LENGTH = 12
HIDDEN = "[oculto]"

_known: set[str] = set()


def read_secret(name: str, *, local: bool, optional: bool = False, folder: Path = FOLDER) -> str:
    """Only the local environment may use a variable, which any process can print or inherit."""
    file = folder / name.lower()
    variable = os.environ.get(name, "")
    if variable and not local:
        raise ImproperlyConfigured(f"Secret {name} must come from {file}, not from a variable")
    if file.is_file():
        value = file.read_text(encoding="utf-8").strip()
        if len(value) < MINIMUM_LENGTH:
            raise ImproperlyConfigured(f"Secret {name} is empty or too short")
        _known.add(value)
        return value
    if not variable and not optional:
        raise ImproperlyConfigured(f"Secret {name} is required in {file}")
    if len(variable) >= MINIMUM_LENGTH:  # Hiding a short word would spoil unrelated text.
        _known.add(variable)
    return variable


class RedactingFormatter(logging.Formatter):
    """Works on the final text, so it also covers tracebacks and arguments."""

    def format(self, record: logging.LogRecord) -> str:
        text = super().format(record)
        for value in sorted(_known, key=len, reverse=True):
            text = text.replace(value, HIDDEN)
        return text
