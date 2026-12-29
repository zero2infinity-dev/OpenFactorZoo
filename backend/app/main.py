import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .db import connect, init_db
from .routes_compare import router as compare_router
from .routes_factors import router as factors_router


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="OpenFactorZoo", lifespan=lifespan)
app.include_router(factors_router)
app.include_router(compare_router)


@app.get("/api/health")
def health() -> dict:
    with connect() as conn:
        conn.execute("SELECT 1")
    return {"status": "ok"}


# Production: the built frontend is served by the same process (see Dockerfile).
_static = os.environ.get("STATIC_DIR", "static")
if os.path.isdir(_static):
    app.mount("/assets", StaticFiles(directory=f"{_static}/assets"), name="assets")

    @app.get("/{path:path}")
    def spa(path: str) -> FileResponse:
        if path.split("/")[0] == "api":
            raise HTTPException(404)
        return FileResponse(f"{_static}/index.html")
