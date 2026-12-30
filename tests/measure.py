"""Repeatable, isolated API benchmarks. Run python -m tests.measure from the repository root."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from src.backend.auth import hasher
from src.backend.core import ZONE
from src.backend.features import modules
from src.backend.inventory import Guest, Reservation, Room
from src.backend.main import initialize, make_app
from src.backend.rooms import history


def measure():
    start = date(2030, 1, 1)
    epoch = int(datetime(2030, 1, 1, 8, tzinfo=ZONE).timestamp())
    with TemporaryDirectory() as folder:
        app = make_app(Path(folder) / "perf.sqlite", lambda: epoch)
        initialize(app, True)
        with Session(app.state.engine, info={"clock": app.state.clock}) as db:
            for i in range(94):
                r = Room(type_id=1, number="T" + str(i))
                db.add(r)
                db.flush()
                history(db, r, None)
            g = Guest(
                name="Perf Fixture", phone="0000000000", email="fixture@example.org"
            )
            db.add(g)
            db.flush()
            encoded = hasher.hash("benchmark-only")
            for i in range(1000):
                d = start + timedelta(days=i // 50)
                db.add(
                    Reservation(
                        guest_id=g.id,
                        type_id=1,
                        arrival=d,
                        departure=d + timedelta(days=1),
                        party=1,
                        status="Confirmed",
                        owner="fixture",
                        request_id=str(i),
                        fingerprint=str(i),
                        created_at=epoch - 1000,
                        expires_at=epoch - 700,
                        contact=g.email,
                        reference="BENCH" + str(i),
                        code_hash=encoded,
                        quote=40000,
                        rate=40000,
                        total=40000,
                    )
                )
            db.commit()

        def batch(lookup, count):
            with TestClient(app) as client:
                client.headers.update(
                    {"X-CSRF": client.get("/api/context").json()["csrf"]}
                )
                samples = []
                for i in range(count):
                    before = perf_counter()
                    if lookup:
                        result = client.post(
                            "/api/bookings/view",
                            json=dict(reference="BENCH1", code="benchmark-only"),
                        )
                    else:
                        result = client.get(
                            "/api/availability?arrival=2030-01-02&departure=2030-01-05&party=2"
                        )
                    samples.append((perf_counter() - before) * 1000)
                    assert result.is_success and (
                        result.json()["status"] == "Confirmed"
                        if lookup
                        else result.json()[0]["remaining"] == 47
                    )
                return samples

        for lookup in (
            [False, True]
            if any(m.__name__.endswith(".booking_changes") for m in modules)
            else [False]
        ):
            batch(lookup, 10)
            with ThreadPoolExecutor(5) as pool:
                values = sorted(
                    sum(pool.map(lambda _: batch(lookup, 20), range(5)), [])
                )
            print(
                "lookup" if lookup else "search",
                "n=100 median %.2f ms p95 %.2f ms max %.2f ms"
                % (values[49], values[94], values[-1]),
            )
            assert values[-1] < 2000
        app.state.engine.dispose()


if __name__ == "__main__":
    measure()
