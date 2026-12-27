import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.database import get_connection
from app.main import allowed_origins, app


class FakeConnection:
    def __init__(self) -> None:
        self.executed: list[str] = []

    def execute(self, query: str) -> None:
        self.executed.append(query)


def test_health_queries_the_database_and_returns_ok() -> None:
    connection = FakeConnection()
    app.dependency_overrides[get_connection] = lambda: connection
    try:
        response = TestClient(app).get("/health")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert connection.executed == ["SELECT 1"]


def test_unreachable_database_returns_503(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://nobody@127.0.0.1:1/missing")

    with pytest.raises(HTTPException) as raised:
        next(get_connection())

    assert raised.value.status_code == 503


def test_missing_database_url_fails_explicitly(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)

    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        next(get_connection())


def test_allowed_origins_parses_comma_separated_list(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("CORS_ORIGINS", " http://localhost:5173 , ,https://example.org")

    assert allowed_origins() == ["http://localhost:5173", "https://example.org"]


def test_a_failed_commit_is_an_error_not_a_200() -> None:
    """The commit runs after the endpoint: if it fails, the client must not see a success."""

    def connection_whose_commit_fails():
        yield FakeConnection()
        raise RuntimeError("commit failed")

    app.dependency_overrides[get_connection] = connection_whose_commit_fails
    try:
        response = TestClient(app, raise_server_exceptions=False).get("/health")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 500
