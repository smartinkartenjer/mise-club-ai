import os
import sys
from pathlib import Path

# Point everything at the test database before the app modules are imported.
os.environ["MISE_DATABASE_URL"] = os.environ.get(
    "MISE_TEST_DATABASE_URL", "postgresql+psycopg://mise:mise@localhost:5441/mise_v2_test"
)

os.environ["MISE_NO_AI"] = "1"  # tests use a scripted stand-in for Claude, never the real API

sys.path.insert(0, str(Path(__file__).parent))  # so tests can import fakes.py

import pytest  # noqa: E402

from mise_v2 import seed  # noqa: E402
from mise_v2.db import SessionLocal  # noqa: E402


@pytest.fixture(scope="session")
def seeded():
    with SessionLocal() as db:
        return seed.run(db)


@pytest.fixture
def db(seeded):
    """A session whose changes are thrown away after each test."""
    with SessionLocal() as session:
        yield session
        session.rollback()


@pytest.fixture
def client(seeded):
    """An API test client whose every change is rolled back afterwards, so tests don't need a
    fresh seed. The app's commits become savepoints inside one outer transaction."""
    from fastapi.testclient import TestClient
    from sqlalchemy.orm import Session

    from mise_v2.api import app
    from mise_v2.db import engine, get_db

    conn = engine.connect()
    outer = conn.begin()
    session = Session(bind=conn, join_transaction_mode="create_savepoint", expire_on_commit=False)

    def override():
        yield session

    app.dependency_overrides[get_db] = override
    try:
        with TestClient(app) as c:
            yield c
    finally:
        app.dependency_overrides.clear()
        session.close()
        outer.rollback()
        conn.close()
