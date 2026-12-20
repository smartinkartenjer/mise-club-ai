import os

# Point everything at the test database before the app modules are imported.
os.environ["MISE_DATABASE_URL"] = os.environ.get(
    "MISE_TEST_DATABASE_URL", "postgresql+psycopg://mise:mise@localhost:5440/mise_v1_test"
)

import pytest  # noqa: E402

from mise_v1 import seed  # noqa: E402
from mise_v1.db import SessionLocal  # noqa: E402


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
