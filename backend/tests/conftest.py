"""Tests use a separate MySQL database, resolveiq_test. Demo data is never touched."""

import os
import tempfile

import pytest
from dotenv import dotenv_values
from sqlalchemy import create_engine, make_url, text

from app.config import BACKEND_DIR

TEST_DB = "resolveiq_test"
base = make_url(os.getenv("DATABASE_URL") or dotenv_values(BACKEND_DIR / ".env")["DATABASE_URL"])
# These must be set before app.database is imported.
os.environ["DATABASE_URL"] = base.set(database=TEST_DB).render_as_string(hide_password=False)
os.environ["JWT_SECRET"] = "test-secret-that-is-at-least-32-bytes-long"
os.environ["STORAGE_DIR"] = tempfile.mkdtemp(prefix="resolveiq-test-")
os.environ["OPENAI_API_KEY"] = ""
os.environ["EMBEDDING_MODEL"] = "keyword-hashing"  # fast and offline


@pytest.fixture(scope="session", autouse=True)
def database():
    server = create_engine(base.set(database=None), isolation_level="AUTOCOMMIT")
    with server.connect() as conn:
        conn.execute(text(f"DROP DATABASE IF EXISTS {TEST_DB}"))
        conn.execute(text(f"CREATE DATABASE {TEST_DB} CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci"))
    from alembic import command
    from alembic.config import Config

    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")  # also tests the migrations
    from app.seed import seed

    seed()
    yield
    from app.database import engine

    engine.dispose()
    with server.connect() as conn:
        conn.execute(text(f"DROP DATABASE IF EXISTS {TEST_DB}"))
    server.dispose()


@pytest.fixture(scope="session")
def client(database):
    from fastapi.testclient import TestClient

    from app.main import app

    return TestClient(app)  # without "with", so background threads do not start


@pytest.fixture(scope="session")
def login(client):
    cache = {}

    def headers(name: str) -> dict:
        if name not in cache:
            data = {"email": f"{name}@resolveiq.example.com", "password": "Demo@12345"}
            response = client.post("/api/auth/login", json=data)
            assert response.status_code == 200, response.text
            cache[name] = {"Authorization": f"Bearer {response.json()['access_token']}"}
        return cache[name]

    return headers
