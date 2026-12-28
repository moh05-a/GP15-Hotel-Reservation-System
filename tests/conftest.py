from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from src.backend.core import ZONE
from src.backend.main import initialize, make_app


@pytest.fixture
def clock():
    return [int(datetime(2030, 6, 1, 10, tzinfo=ZONE).timestamp())]


@pytest.fixture
def app(tmp_path, clock):
    a = make_app(tmp_path / "hotel.sqlite", lambda: clock[0])
    initialize(a, True)
    yield a
    a.state.engine.dispose()


@pytest.fixture
def browser(app):
    clients = []

    def make(role=None):
        c = TestClient(app, raise_server_exceptions=False)
        clients.append(c)
        ctx = c.get("/api/context").json()
        c.headers.update({"X-CSRF": ctx["csrf"]})
        if role:
            assert (
                c.post(
                    "/api/auth/login",
                    json={"username": role, "password": f"Demo-{role}-15"},
                ).status_code
                == 200
            )
        return c

    yield make
    for c in clients:
        c.close()


@pytest.fixture
def db(app):
    with Session(
        app.state.engine, info={"clock": app.state.clock, "app": app.state}
    ) as session:
        yield session
