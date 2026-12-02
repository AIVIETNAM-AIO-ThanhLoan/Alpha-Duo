"""TestClient that signs in like the app: it gets a session token for the user a request
names (path /users/<id>/..., or userId in the body) and sends it as a Bearer header.

Business tests keep testing business rules; tests/adapters/api/test_session.py tests the
session rules themselves with a plain TestClient.
"""

import re
from typing import Any
from urllib.parse import urlparse

from fastapi.testclient import TestClient

_USER_IN_PATH = re.compile(r"^/users/([^/]+)")


class SessionClient(TestClient):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._tokens: dict[str, str] = {}

    def _token(self, user_id: str) -> str | None:
        if user_id not in self._tokens:
            response = super().request("POST", "/session", json={"userId": user_id})
            if response.status_code != 201:
                return None  # e.g. an unknown user: the request goes out unsigned
            self._tokens[user_id] = response.json()["token"]
        return self._tokens[user_id]

    def request(self, method: str, url: Any, *args: Any, **kwargs: Any) -> Any:  # type: ignore[override]
        path = urlparse(str(url)).path
        body = kwargs.get("json")
        match = _USER_IN_PATH.match(path)
        user = match.group(1) if match else body.get("userId") if isinstance(body, dict) else None
        if not user or path == "/session":
            return super().request(method, url, *args, **kwargs)
        response = self._signed(user, method, url, *args, **kwargs)
        if response.status_code == 401 and user in self._tokens:
            # Like the app: an expired token (e.g. a test moved to another day) is renewed once.
            del self._tokens[user]
            response = self._signed(user, method, url, *args, **kwargs)
        return response

    def _signed(self, user: str, method: str, url: Any, *args: Any, **kwargs: Any) -> Any:
        token = self._token(user)
        if token:
            headers = kwargs.get("headers") or {}
            kwargs = {**kwargs, "headers": {"Authorization": f"Bearer {token}", **headers}}
        return super().request(method, url, *args, **kwargs)
