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
