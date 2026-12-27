"""Shared fixtures for the integration tests: each test runs in a transaction that is rolled back."""

import os
from collections.abc import Iterator

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.rows import dict_row

from app.database import get_connection
from app.main import app


@pytest.fixture
def database() -> Iterator[psycopg.Connection]:
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL no está definida")
    connection = psycopg.connect(url, row_factory=dict_row)
    app.dependency_overrides[get_connection] = lambda: connection
    try:
        yield connection
    finally:
        app.dependency_overrides.clear()
        connection.rollback()
        connection.close()


@pytest.fixture
def client(database: psycopg.Connection) -> TestClient:
    return TestClient(app)
