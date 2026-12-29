"""Executes reserved scenarios from the outside, as a browser would, only over HTTP."""

import json
import re
import secrets
import time
import urllib.error
import urllib.request
from http.cookiejar import CookieJar
from typing import Any
from uuid import uuid4

AUTH = "/_allauth/browser/v1/auth"
CODE = re.compile(r"^\s*([A-Z0-9]{3,4}-?[A-Z0-9]{3,4})\s*$", re.MULTILINE)
RATE_LIMIT_SECONDS = 75


class ScenarioFailed(Exception):
    pass


class Browser:
    def __init__(self, base: str) -> None:
        self._base = base
        self._cookies = CookieJar()
        self._opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self._cookies)
        )

    def call(self, method: str, path: str, body: Any = None) -> tuple[int, Any]:
        if not path.startswith("/"):
            raise ScenarioFailed(f"caminho inválido: {path}")
        headers = {"Content-Type": "application/json"}
        if method != "GET":
            headers["X-CSRFToken"] = self._csrf_token()
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(self._base + path, data, headers, method=method)  # noqa: S310 - http only
        try:
            with self._opener.open(request, timeout=20) as response:
                return response.status, _decode(response.read())
        except urllib.error.HTTPError as error:
            return error.code, _decode(error.read())
        except OSError as error:
            raise ScenarioFailed(f"sem resposta em {path}: {error}") from error

    def call_patiently(self, method: str, path: str, body: Any = None) -> tuple[int, Any]:
        """Preparation creates many accounts from one address and may hit the rate limit."""
        deadline = time.monotonic() + RATE_LIMIT_SECONDS
        while True:
            status, content = self.call(method, path, body)
            if status != 429 or time.monotonic() > deadline:
                return status, content
            time.sleep(3)

    def _csrf_token(self) -> str:
        for _ in range(2):
            for cookie in self._cookies:
                if cookie.name == "csrftoken":
                    return cookie.value or ""
            self.call("GET", f"{AUTH}/session")
        return ""


def _decode(content: bytes) -> Any:
    try:
        return json.loads(content)
    except ValueError:
        return content.decode(errors="replace")


class ScenarioRunner:
    def __init__(self, web: str, mail: str) -> None:
        self._web = web
        self._password = secrets.token_urlsafe(24)
        self._mail = Browser(mail)

    def run(self, scenario: dict[str, Any]) -> str | None:
        """Return why it failed, or None."""
        try:
            people = self._prepare(scenario["pessoas"])
            saved: dict[str, Any] = {}
            for number, step in enumerate(scenario["passos"], start=1):
                self._step(number, step, people, saved)
        except ScenarioFailed as failure:
            return str(failure)
        return None

    def _prepare(self, people: list[dict[str, str]]) -> dict[str, Browser]:
        browsers = {"anonimo": Browser(self._web)}
        emails: dict[str, str] = {}
        owners: dict[str, Browser] = {}
        for person in people:
            name, organization = person["nome"], person["organizacao"]
            emails[name] = f"{name}-{uuid4().hex[:10]}@cenarios.example"
            browsers[name] = self._sign_up(emails[name])
            if organization not in owners:
                owners[organization] = browsers[name]
                body = {"name": organization}
                self._expect(201, browsers[name].call("POST", "/api/v1/organizations", body))
            else:
                invitation = {"email": emails[name], "role": person["papel"]}
                self._expect(
                    201, owners[organization].call("POST", "/api/v1/invitations", invitation)
                )
                text = self._read_mail(emails[name], containing="/convite#")
                token = text.split("/convite#")[1].split()[0]
                accepted = browsers[name].call(
                    "POST", "/api/v1/invitations/accept", {"token": token}
                )
                self._expect(204, accepted)
        return browsers

    def _sign_up(self, email: str) -> Browser:
        browser = Browser(self._web)
        credentials = {"email": email, "password": self._password}
        self._expect(401, browser.call_patiently("POST", f"{AUTH}/signup", credentials))
        match = CODE.search(self._read_mail(email, containing=""))
        if not match:
            raise ScenarioFailed("o e-mail de confirmação não trouxe o código")
        confirmed = browser.call("POST", f"{AUTH}/email/verify", {"key": match.group(1)})
        self._expect(200, confirmed)
        return browser

    def _read_mail(self, email: str, containing: str) -> str:
        for _ in range(60):
            _, found = self._mail.call("GET", f"/api/v1/search?query=to:{email}")
            for message in found["messages"]:
                text = self._mail.call("GET", f"/api/v1/message/{message['ID']}")[1]["Text"]
                if containing in text:
                    return str(text)
            time.sleep(0.25)
        raise ScenarioFailed("um e-mail esperado não chegou")

    @staticmethod
    def _expect(status: int, answer: tuple[int, Any]) -> None:
        if answer[0] != status:
            raise ScenarioFailed(f"preparação: esperava {status}, veio {answer[0]}: {answer[1]}")

    @staticmethod
    def _step(
        number: int, step: dict[str, Any], people: dict[str, Browser], saved: dict[str, Any]
    ) -> None:
        if step["pessoa"] not in people:
            raise ScenarioFailed(f"passo {number}: pessoa desconhecida: {step['pessoa']}")
        path = _fill(step["caminho"], saved)
        body = json.loads(step["corpo"]) if step.get("corpo") else None
        status, content = people[step["pessoa"]].call(step["metodo"], path, _fill(body, saved))
        where = f"passo {number} ({step['metodo']} {path})"
        if status != step["status"]:
            raise ScenarioFailed(f"{where}: esperava {step['status']}, veio {status}: {content}")
        if step.get("contem"):
            expected = _fill(json.loads(step["contem"]), saved)
            if not contains(content, expected):
                raise ScenarioFailed(f"{where}: esperava conter {expected}, veio {content}")
        forbidden = step.get("nao_contem")
        if forbidden and _fill(forbidden, saved) in json.dumps(content, ensure_ascii=False):
            raise ScenarioFailed(f"{where}: não podia conter {forbidden}")
        for item in step.get("guarda") or []:
            try:
                value = content
                for part in item["campo"].split("."):
                    value = value[int(part)] if isinstance(value, list) else value[part]
            except (KeyError, IndexError, TypeError, ValueError) as error:
                raise ScenarioFailed(f"{where}: resposta sem o campo {item['campo']}") from error
            saved[item["nome"]] = value


def _fill(value: Any, saved: dict[str, Any]) -> Any:
    if isinstance(value, str):
        for name, replacement in saved.items():
            value = value.replace(f"{{{name}}}", str(replacement))
        return value
    if isinstance(value, dict):
        return {key: _fill(child, saved) for key, child in value.items()}
    if isinstance(value, list):
        return [_fill(child, saved) for child in value]
    return value


def contains(actual: Any, expected: Any) -> bool:
    """Objects may have extra fields, and lists may have extra items in any order."""
    if isinstance(expected, dict):
        return isinstance(actual, dict) and all(
            key in actual and contains(actual[key], value) for key, value in expected.items()
        )
    if isinstance(expected, list):
        return isinstance(actual, list) and all(
            any(contains(item, wanted) for item in actual) for wanted in expected
        )
    return type(actual) is type(expected) and actual == expected
