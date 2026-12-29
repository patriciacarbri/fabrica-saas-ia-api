import logging
import runpy
import sys
from pathlib import Path

import pytest
from django.core.exceptions import ImproperlyConfigured

from config import settings
from shared.secret_files import RedactingFormatter, read_secret

VALUE = "valor-de-teste-com-tamanho"


def test_file_wins_over_the_variable(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SOME_TOKEN", "outro")
    (tmp_path / "some_token").write_text(f"{VALUE}\n")
    assert read_secret("SOME_TOKEN", local=False, folder=tmp_path) == VALUE


def test_variable_is_refused_outside_the_local_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SOME_TOKEN", VALUE)
    assert read_secret("SOME_TOKEN", local=True, folder=tmp_path) == VALUE
    for optional in (True, False):
        with pytest.raises(ImproperlyConfigured) as error:
            read_secret("SOME_TOKEN", local=False, optional=optional, folder=tmp_path)
        assert VALUE not in str(error.value)


def test_missing_and_short_secrets_are_refused(tmp_path: Path) -> None:
    with pytest.raises(ImproperlyConfigured):
        read_secret("SOME_TOKEN", local=True, folder=tmp_path)
    assert read_secret("SOME_TOKEN", local=False, optional=True, folder=tmp_path) == ""
    (tmp_path / "some_token").write_text("curto\n")
    with pytest.raises(ImproperlyConfigured) as error:
        read_secret("SOME_TOKEN", local=True, folder=tmp_path)
    assert "curto" not in str(error.value)


def test_logs_hide_secrets_even_in_tracebacks(tmp_path: Path) -> None:
    (tmp_path / "some_token").write_text(VALUE)
    read_secret("SOME_TOKEN", local=False, folder=tmp_path)
    try:
        raise ValueError(f"recusado: {VALUE}")
    except ValueError:
        information = sys.exc_info()
    record = logging.LogRecord("x", logging.ERROR, "x", 1, "falhou %s", (VALUE,), information)
    text = RedactingFormatter().format(record)
    assert VALUE not in text
    assert text.count("[oculto]") == 2


def test_production_does_not_start_with_secrets_in_variables(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DEBUG", "false")
    with pytest.raises(ImproperlyConfigured, match="SECRET_KEY must come from /run/secrets"):
        runpy.run_path(str(settings.__file__))
