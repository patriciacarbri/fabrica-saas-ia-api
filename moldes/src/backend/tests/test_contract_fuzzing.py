"""Sends inputs nobody would think of to every operation of the contract."""

from collections.abc import Callable
from typing import Any

import pytest
import schemathesis
from django.db import connection
from hypothesis import HealthCheck, settings
from schemathesis.checks import not_a_server_error
from schemathesis.specs.openapi.checks import response_schema_conformance

from config.api import api
from config.wsgi import application

schema = schemathesis.openapi.from_dict(api.get_openapi_schema())
schema.app = application
# What the API may answer besides the success described in the contract.
REFUSALS = {400, 401, 403, 404, 409, 422, 429}
CSRF_TOKEN = "a" * 32


@pytest.fixture
def cookies(
    db: None, sign_in: Callable[[str], Any], monkeypatch: pytest.MonkeyPatch
) -> dict[str, str]:
    """A signed-in owner. Every example runs in the transaction of the test."""
    # A real request ends by closing the connection, and here the test still needs it.
    monkeypatch.setattr(connection, "close_if_unusable_or_obsolete", lambda: None)
    ana = sign_in("ana@example.com")
    ana.create_organization("Azul")
    found = {name: morsel.value for name, morsel in ana.client.cookies.items()}
    return found | {"csrftoken": CSRF_TOKEN}


@schema.parametrize()
@settings(max_examples=100, deadline=None, suppress_health_check=list(HealthCheck))
def test_no_input_breaks_the_api(case: Any, cookies: dict[str, str]) -> None:
    headers = {"X-CSRFToken": CSRF_TOKEN, "Host": "localhost"}
    response = case.call(cookies=cookies, headers=headers)
    if response.status_code in REFUSALS:
        assert set(response.json()) == {"code", "message", "fields"}
        return
    case.validate_response(response, checks=[not_a_server_error, response_schema_conformance])
