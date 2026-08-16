"""
FastAPI application entry point.

Start with: uvicorn genar.api.main:app --reload
"""

from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
load_dotenv()


import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from genar.api.routes.reports import router as reports_router

# ---------------------------------------------------------------------------
# Structured logging setup
# ---------------------------------------------------------------------------

structlog.configure(
    processors=[
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.dev.ConsoleRenderer(),
    ],
    wrapper_class=structlog.stdlib.BoundLogger,
    logger_factory=structlog.stdlib.LoggerFactory(),
)

logging.basicConfig(
    level=getattr(logging, os.environ.get("LOG_LEVEL", "INFO")),
    format="%(message)s",
)


# ---------------------------------------------------------------------------
# App lifespan
# ---------------------------------------------------------------------------


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events."""
    import genar.models.db as db_models
    from sqlmodel import SQLModel, create_engine

    db_url = os.environ.get("DATABASE_URL", "sqlite:///./genar.db")
    engine = create_engine(db_url, echo=False)
    SQLModel.metadata.create_all(engine)

    logging.getLogger("genar").info("GenAR started — DB: %s", db_url)
    yield
    logging.getLogger("genar").info("GenAR shutdown")


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------


app = FastAPI(
    title="GenAR — AI Safety Report Generator",
    description=(
        "Turns raw adverse event data into structured, evidence-backed "
        "regulatory safety reports (PADER and future types). "
        "Every number is traceable to Python-computed analysis."
    ),
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Tighten in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routes
app.include_router(reports_router)


from fastapi.responses import HTMLResponse
from pathlib import Path

TEMPLATES_DIR = Path(__file__).parent / "templates"


@app.get("/", response_class=HTMLResponse, tags=["ui"])
@app.get("/ui", response_class=HTMLResponse, tags=["ui"])
async def ui():
    """Human review interface dashboard."""
    html_file = TEMPLATES_DIR / "index.html"
    if html_file.exists():
        return html_file.read_text(encoding="utf-8")
    return "<h1>GenAR Reviewer UI</h1>"


@app.get("/health", tags=["meta"])
async def health():
    """Health check — returns 200 if the app is running."""
    return {"status": "ok", "service": "genar", "version": "0.1.0"}

