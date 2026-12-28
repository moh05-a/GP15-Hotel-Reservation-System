"""Run from the repository root. Use the seed command explicitly for demo accounts."""

import argparse
import os

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import auth
from .core import ROOT, Base, WriteQueue, connect, unix
from .features import modules


def make_app(path=None, clock=unix):
    api = FastAPI(title="Dara | GP15", docs_url=None, redoc_url=None, openapi_url=None)
    api.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
    )
    state = api.state
    state.engine = connect(path or os.getenv("HOTEL_DB", ROOT / "data/dara.sqlite3"))
    state.clock = clock
    state.writes = WriteQueue()
    state.before_commit = None
    state.before_write = []
    for module in [auth, *modules]:
        api.include_router(module.router)
        if hasattr(module, "deadlines"):
            state.before_write.append(module.deadlines)

    @api.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        issue = exc.errors()[0]
        field = str(issue["loc"][-1]).replace("_", " ")
        return JSONResponse(
            {"detail": f"Invalid {field}. Check the value and try again."}, 422
        )

    @api.exception_handler(Exception)
    async def unavailable(request, exc):
        return JSONResponse(
            {
                "detail": "Operation interrupted. Check the current status before retrying."
            },
            503,
        )

    @api.middleware("http")
    async def headers(request: Request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'"
        )
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    dist = ROOT / "src/frontend/dist"
    if dist.is_dir():
        api.mount("/", StaticFiles(directory=dist, html=True))
    return api


def initialize(api, demo=False):
    Base.metadata.create_all(api.state.engine)
    if demo:
        with Session(api.state.engine, info={"clock": api.state.clock}) as db:
            for module in [auth, *modules]:
                if hasattr(module, "seed"):
                    module.seed(db)
                    db.flush()
            db.commit()


app = make_app()
if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", action="store_true")
    args = parser.parse_args()
    initialize(app, args.demo)
    print("Database initialized.", "Synthetic demo enabled." if args.demo else "")
