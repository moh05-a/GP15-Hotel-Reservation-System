"""Manual sweep. Request-time checks remain authoritative even without a scheduler."""

from sqlalchemy.orm import Session

from .main import app
from .payments import settle


def sweep(state):
    with Session(state.engine, info={"clock": state.clock}) as db:
        db.connection().exec_driver_sql("BEGIN IMMEDIATE")
        for hook in state.before_write:
            hook(db)
        db.commit()
    settle(state)


if __name__ == "__main__":
    sweep(app.state)
    print(
        "Deadline sweep and pending refunds complete. Uncertain debits still require manual review."
    )
