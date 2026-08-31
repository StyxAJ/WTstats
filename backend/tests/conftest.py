"""Test fixtures.

Every test runs against a fresh in-memory SQLite database. The real
wtstats.db is never opened, so tests cannot corrupt the seeded dataset.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.database import Base, get_db
from backend.app.main import app
from backend.app.models import Plane


@pytest.fixture
def db_session():
    # StaticPool keeps every connection pointed at the *same* in-memory
    # database. Without it each connection gets its own blank database and
    # the request handler cannot see rows the test just inserted.
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture
def client(db_session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def plane_payload(**overrides):
    """A valid POST /planes/ body. Override any field per test."""
    payload = {
        "name": "P-51D-5",
        "nation": "USA",
        "battle_rating": 4.7,
        "rank": 4,
        "plane_type": "fighter",
        "top_speed_kph": 703,
        "climb_rate_ms": 13.6,
        "turn_time_s": 21.2,
        "armament": ["6x 12.7mm M2 Browning"],
    }
    payload.update(overrides)
    return payload


@pytest.fixture
def make_plane(db_session):
    """Insert a plane directly, bypassing the API. Returns the model."""

    def _make(**overrides):
        plane = Plane(**plane_payload(**overrides))
        db_session.add(plane)
        db_session.commit()
        db_session.refresh(plane)
        return plane

    return _make
