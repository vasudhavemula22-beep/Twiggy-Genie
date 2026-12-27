"""Shared session-scoped FastAPI TestClient fixture (FastMCP session_manager runs once per process)."""

from pathlib import Path
import sys

from fastapi.testclient import TestClient
import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.database import SessionLocal, init_db
from app.main import app
from app.services.importer import import_dataset


@pytest.fixture(scope="session", autouse=True)
def seeded_db():
    init_db()
    with SessionLocal() as db:
        import_dataset(db)


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c
