"""Gate: a route is private unless it is written down here."""

import re
from collections.abc import Iterator

import pytest
from django.test import Client
from ninja.operation import Operation

from config.api import api
from config.urls import urlpatterns
from organizations.adapters.authentication import OrganizationSession, UserSession

PUBLIC = {("GET", "/health")}
WITHOUT_ORGANIZATION = {
    ("GET", "/me"),
    ("POST", "/organizations"),
    ("POST", "/organizations/{uuidstr:organization_id}/activate"),
    ("POST", "/invitations/accept"),
}
URL_PREFIXES = {"api/v1/", "_allauth/", "admin/"}


def operations() -> Iterator[tuple[str, str, Operation]]:
    # Bound routers hold the authentication actually in effect, after inheritance.
    for router in api._get_bound_routers():
        prefix = router.prefix
        for path, view in router.path_operations.items():
            for operation in view.operations:
                for method in operation.methods:
                    yield method, f"{prefix}{path}", operation


def test_every_operation_is_private_unless_listed() -> None:
    found: dict[str, set[tuple[str, str]]] = {"public": set(), "user": set(), "organization": set()}
    for method, path, operation in operations():
        callbacks = operation.auth_callbacks
        if not callbacks:
            found["public"].add((method, path))
        elif all(type(c) is OrganizationSession for c in callbacks):
            found["organization"].add((method, path))
        else:
            assert all(type(c) is UserSession for c in callbacks), (method, path)
            found["user"].add((method, path))
    assert found["public"] == PUBLIC
    assert found["user"] == WITHOUT_ORGANIZATION
    assert found["organization"]


@pytest.mark.django_db
def test_private_operations_refuse_anonymous_requests() -> None:
    for method, path, _ in operations():
        if (method, path) in PUBLIC:
            continue
        url = "/api/v1" + re.sub(r"\{[^}]+\}", "00000000-0000-0000-0000-000000000000", path)
        response = Client().generic(method, url, "{}", content_type="application/json")
        assert response.status_code == 401, (method, path)
        assert response.json()["code"] == "not_authenticated"


def test_no_url_exists_outside_the_known_prefixes() -> None:
    assert {str(entry.pattern) for entry in urlpatterns} == URL_PREFIXES


@pytest.mark.django_db
def test_csrf_token_is_required(sign_in) -> None:
    client = Client(enforce_csrf_checks=True)
    client.force_login(sign_in("ana@example.com").user)
    response = client.post(
        "/api/v1/organizations", {"name": "Azul"}, content_type="application/json"
    )
    assert response.status_code == 403
    assert response.json()["code"] == "forbidden"


@pytest.mark.django_db
def test_admin_uses_the_application_login() -> None:
    response = Client().get("/admin/")
    assert response.status_code == 302
    login = Client().get(response["Location"])
    assert login["Location"].startswith("/entrar?next=")


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("method", "path", "body", "status", "code"),
    [
        ("POST", "/organizations", {"name": "a\x00b"}, 422, "invalid_input"),
        ("GET", "/audit-events?offset=9223372036854775808", None, 422, "invalid_input"),
        ("DELETE", "/members/not-an-id", None, 404, "not_found"),
        ("GET", "/unknown", None, 404, "not_found"),
    ],
)
def test_strange_input_is_refused_in_the_error_format(
    sign_in, method: str, path: str, body: dict[str, str] | None, status: int, code: str
) -> None:
    ana = sign_in("ana@example.com")
    ana.create_organization("Azul")
    ana.client.raise_request_exception = False
    response = ana.call(method, path, body)
    assert response.status_code == status
    assert response.json()["code"] == code
