"""The suite runs as the application role. The owner role only creates the database."""

import json
import os
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Any
from uuid import UUID

import pytest
from allauth.account.models import EmailAddress
from django.core.cache import cache
from django.db import connection
from django.test import Client
from django.test.utils import setup_databases, teardown_databases
from hypothesis import settings

from accounts.models import User

# The same code always gets the same verdict, and nothing is written next to it.
settings.register_profile("service", derandomize=True, database=None)
settings.load_profile("service")

API = "/api/v1"


def connect_as(user: str, password: str) -> None:
    connection.close()
    connection.settings_dict.update(USER=user, PASSWORD=password)


def connect_as_owner() -> None:
    connect_as(os.environ["DB_OWNER_USER"], os.environ["DB_OWNER_PASSWORD"])


def connect_as_application() -> None:
    connect_as(os.environ["DB_USER"], os.environ["DB_PASSWORD"])


@pytest.fixture(scope="session")
def django_db_setup(django_test_environment: None, django_db_blocker: Any) -> Iterator[None]:
    with django_db_blocker.unblock():
        connect_as_owner()
        config = setup_databases(verbosity=0, interactive=False)
        connect_as_application()
    yield
    with django_db_blocker.unblock():
        connect_as_owner()
        teardown_databases(config, verbosity=0)


@pytest.fixture
def owner_role(django_db_setup: None, request: pytest.FixtureRequest) -> Iterator[None]:
    """Row security does not apply to the owner, so only the application layer is tested."""
    connect_as_owner()
    request.getfixturevalue("db")
    yield
    # "db" is finalized before this point, because it was requested by this fixture.
    connect_as_application()


@pytest.fixture(autouse=True)
def isolated_cache(settings: Any) -> None:
    settings.CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
    cache.clear()  # Rate limits must not leak between tests.


@dataclass
class Person:
    """A signed-in browser."""

    user: User
    client: Client

    def call(self, method: str, path: str, data: Any = None) -> Any:
        return self.client.generic(
            method,
            f"{API}{path}",
            data="" if data is None else json.dumps(data),
            content_type="application/json",
        )

    def create_organization(self, name: str) -> UUID:
        response = self.call("POST", "/organizations", {"name": name})
        assert response.status_code == 201, response.content
        return UUID(response.json()["id"])

    def members(self) -> dict[str, dict[str, str]]:
        return {m["email"]: m for m in self.call("GET", "/members").json()}


@pytest.fixture
def sign_in() -> Callable[[str], Person]:
    def _sign_in(email: str) -> Person:
        user = User.objects.create_user(email, "a-long-test-password")
        EmailAddress.objects.create(user=user, email=email, verified=True, primary=True)
        client = Client()
        client.force_login(user)
        return Person(user, client)

    return _sign_in


@pytest.fixture
def join(
    django_capture_on_commit_callbacks: Any, mailoutbox: list[Any]
) -> Callable[[Person, Person, str], None]:
    """Bring a person into the inviter's active organization through the real flow."""

    def _join(inviter: Person, guest: Person, role: str) -> None:
        with django_capture_on_commit_callbacks(execute=True):
            response = inviter.call(
                "POST", "/invitations", {"email": guest.user.email, "role": role}
            )
        assert response.status_code == 201, response.content
        response = guest.call("POST", "/invitations/accept", {"token": last_token(mailoutbox)})
        assert response.status_code == 204, response.content

    return _join


def last_token(mailoutbox: list[Any]) -> str:
    return mailoutbox[-1].body.split("/convite#")[1].split()[0]
