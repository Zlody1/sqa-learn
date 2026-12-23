import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_echo_returns_message() -> None:
    response = client.post("/api/echo", json={"message": "Halò, Alba!"})

    assert response.status_code == 200
    assert response.json() == {"message": "Halò, Alba!"}


@pytest.mark.parametrize(
    "body",
    [{}, {"message": ""}, {"message": 42}, {"message": "x" * 1001}],
    ids=["missing", "empty", "wrong type", "too long"],
)
def test_echo_rejects_invalid_body(body: dict[str, object]) -> None:
    assert client.post("/api/echo", json=body).status_code == 422
