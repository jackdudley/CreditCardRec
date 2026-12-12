import os
import pytest
from fastapi.testclient import TestClient
from src.main import app

@pytest.fixture
def client(monkeypatch):
    # repositories read DATABASE_URL when constructed, and controllers build them per request
    monkeypatch.setenv("DATABASE_URL", os.environ["TEST_DB_URL"])
    return TestClient(app)
