import pytest
from fastapi.testclient import TestClient

from app import sim_main
from app.db import Base, SessionLocal, engine
from app.main import app, seed


@pytest.fixture(autouse=True)
def db_setup():
    """Provide a clean, seeded database and reset simulated SaaS state for every test."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    sim_main.reset()
    db = SessionLocal()
    try:
        seed(db)
        yield db
    finally:
        db.close()
        sim_main.reset()


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def sim_client():
    with TestClient(sim_main.app) as c:
        yield c
