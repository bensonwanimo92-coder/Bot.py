import os
import sys
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["WANIMO_API_KEY"] = "test-secret"

import app as gateway  # noqa: E402

client = TestClient(gateway.app)


def test_health_is_public():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_chat_requires_authentication():
    response = client.post(
        "/v1/chat/completions",
        json={"messages": [{"role": "user", "content": "Explain recursion"}]},
    )
    assert response.status_code == 401


def test_chat_rejects_empty_messages():
    response = client.post(
        "/v1/chat/completions",
        headers={"Authorization": "Bearer test-secret"},
        json={"messages": []},
    )
    assert response.status_code == 422


def test_chat_rejects_invalid_temperature():
    response = client.post(
        "/v1/chat/completions",
        headers={"Authorization": "Bearer test-secret"},
        json={
            "messages": [{"role": "user", "content": "Hello"}],
            "temperature": 5,
        },
    )
    assert response.status_code == 422


def test_system_prompt_is_injected_without_client_system_role(monkeypatch):
    captured = {}

    class FakeResponse:
        status_code = 200
        headers = {"content-type": "application/json"}

        async def aread(self):
            return b'{"choices": [{"message": {"content": "ok"}}]}'

        async def aclose(self):
            return None

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def build_request(self, *args, **kwargs):
            captured.update(kwargs["json"])
            return object()

        async def send(self, *args, **kwargs):
            return FakeResponse()

        async def aclose(self):
            return None

    monkeypatch.setattr(gateway.httpx, "AsyncClient", FakeClient)
    response = client.post(
        "/v1/chat/completions",
        headers={"Authorization": "Bearer test-secret"},
        json={"messages": [{"role": "user", "content": "Explain recursion"}]},
    )
    assert response.status_code == 200
    assert captured["messages"][0]["role"] == "system"
    assert captured["messages"][1]["role"] == "user"
