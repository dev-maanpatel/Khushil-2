"""ResolveIQ API. Start with: uvicorn app.main:app --port 8000"""

import logging
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.ai import classifier, vector_store
from app.config import get_settings
from app.database import SessionLocal
from app.routers import admin, analytics, auth, knowledge, tickets
from app.security import DbSession
from app.services.sla import start_monitor

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
log = logging.getLogger("resolveiq")


def warm_up() -> None:
    """Load the AI models in the background so the first request is fast."""
    try:
        classifier.get_metrics()
        with SessionLocal() as db:
            vector_store.sync(db)
        log.info("AI models are ready")
    except Exception:
        log.exception("AI warm-up failed; models will load on first use")


@asynccontextmanager
async def lifespan(_: FastAPI):
    threading.Thread(target=warm_up, daemon=True).start()
    stop = start_monitor()
    yield
    stop.set()


app = FastAPI(title="ResolveIQ API", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in get_settings().cors_origins.split(",")],
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.exception_handler(OperationalError)
def database_error(_: Request, error: OperationalError):
    log.error("Database error: %s", error.orig)  # details go to the log, not to the user
    return JSONResponse({"detail": "The database is not available. Check that MySQL is running."}, status_code=503)


for module in (auth, tickets, knowledge, analytics, admin):
    app.include_router(module.router)


@app.get("/api/health", tags=["Health"])
def health(db: DbSession):
    return {"status": "ok", "mysql": db.scalar(text("SELECT VERSION()"))}
