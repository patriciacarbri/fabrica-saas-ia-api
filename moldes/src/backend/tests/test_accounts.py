"""The sign-up and login flow is allauth's. These tests pin how it was configured."""

import re

import pytest
from django.db import IntegrityError, transaction
from django.test import Client

from accounts.models import User

pytestmark = pytest.mark.django_db

AUTH = "/_allauth/browser/v1/auth"
CREDENTIALS = {"email": "ana@example.com", "password": "a-long-test-password"}


def post(client: Client, path: str, data: dict[str, str]):
    return client.post(f"{AUTH}/{path}", data, content_type="application/json")


def code_from(mail) -> str:
    return re.search(r"^\s*([A-Z0-9]{3,4}-?[A-Z0-9]{3,4})\s*$", mail.body, re.MULTILINE).group(1)


def test_sign_up_requires_the_emailed_code(client, mailoutbox):
    response = post(client, "signup", CREDENTIALS)
    assert response.status_code == 401
    assert client.get("/api/v1/me").status_code == 401
    code = code_from(mailoutbox[-1])
    assert (
        client.post(
            f"{AUTH}/email/verify", {"key": code}, content_type="application/json"
        ).status_code
        == 200
    )
    assert client.get("/api/v1/me").json()["email"] == "ana@example.com"


def test_existing_account_is_not_revealed(client, mailoutbox, sign_in):
    sign_in("ana@example.com")
    known = post(client, "signup", CREDENTIALS)
    unknown = post(Client(), "signup", CREDENTIALS | {"email": "new@example.com"})
    assert known.status_code == unknown.status_code == 401


def test_password_reset_by_code(client, mailoutbox, sign_in):
    sign_in("ana@example.com")
    assert post(client, "password/request", {"email": "ana@example.com"}).status_code == 401
    payload = {"key": code_from(mailoutbox[-1]), "password": "another-long-password"}
    post(client, "password/reset", payload)
    login = CREDENTIALS | {"password": "another-long-password"}
    assert post(Client(), "login", login).status_code == 200


@pytest.mark.parametrize("password", ["short-1", "password123456", "938475610293"])
def test_weak_passwords_are_refused(client, password):
    assert post(client, "signup", CREDENTIALS | {"password": password}).status_code == 400


def test_repeated_login_failures_are_blocked(client, sign_in):
    sign_in("ana@example.com")
    wrong = CREDENTIALS | {"password": "wrong-password"}
    codes = {
        error["code"]
        for _ in range(12)
        for error in post(client, "login", wrong).json().get("errors", [])
    }
    assert "too_many_login_attempts" in codes


def test_email_is_unique_regardless_of_case():
    User.objects.create_user("ana@example.com")
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.bulk_create([User(email="ANA@example.com")])
