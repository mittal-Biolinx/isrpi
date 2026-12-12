"""FastAPI application entry point."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .db import SessionLocal, init_db
from .routers import accounts, commercial, directory, ops


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    from .seed.loader import ensure_admin
    with SessionLocal() as db:
        ensure_admin(db)
        db.commit()
    yield


app = FastAPI(title="ISRIP API", version="0.1.0", lifespan=lifespan,
              description="India Scientific Research Intelligence Platform. National directory API; "
                          "the /api/commercial routes are the separate Biolinx layer.")
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"],
                   expose_headers=["Content-Disposition", "X-Total-Matches", "X-Rows-Exported"])
for r in (accounts.router, directory.router, ops.router, commercial.router):
    app.include_router(r)


@app.get("/api/health")
def health():
    return {"ok": True}
