"""HTTP boundary: validate, authorize, call a service, return safe status."""
import logging
from typing import Annotated
from pathlib import Path
import psycopg
from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.staticfiles import StaticFiles
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from app.auth import authenticate, authorize
from app.config import Settings
from app.database import connect
from app.events import Conflict, ingest
from app.answers import answer, SUPPORTED_QUESTION
from app.schemas import Event, Question

logger = logging.getLogger("pilot")
bearer_scheme = HTTPBearer(auto_error=False)
WEB_DIR = Path(__file__).resolve().parent / "web"


def bearer_header(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)]
) -> str | None:
    if credentials is None:
        return None
    return f"{credentials.scheme} {credentials.credentials}"


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    app = FastAPI(title="Procurement Evidence Pilot", version="1.0.0")

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, exc: RequestValidationError):
        # Default FastAPI validation errors can echo sensitive body excerpts.
        return JSONResponse(status_code=422, content={"detail": "invalid_request"})

    @app.exception_handler(psycopg.Error)
    async def database_error(request: Request, exc: psycopg.Error):
        # Do not include exception text, query parameters, bodies or tokens.
        logger.error("database_error sqlstate=%s", exc.sqlstate or "unknown")
        return JSONResponse(status_code=503, content={"detail": "database_unavailable"})

    app.mount("/pilot-assets", StaticFiles(directory=WEB_DIR), name="pilot-assets")

    @app.get("/", include_in_schema=False)
    def homepage():
        return FileResponse(
            WEB_DIR / "index.html",
            media_type="text/html",
            headers={
                "Cache-Control": "no-store",
                "Content-Security-Policy": (
                    "default-src 'self'; script-src 'self'; style-src 'self'; "
                    "connect-src 'self'; object-src 'none'; base-uri 'none'; "
                    "frame-ancestors 'none'; form-action 'self'"
                ),
                "Referrer-Policy": "no-referrer",
                "X-Content-Type-Options": "nosniff",
            },
        )

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/ready")
    def readiness():
        with connect(settings.database_url) as conn:
            versions = conn.execute("SELECT version FROM schema_migrations ORDER BY version").fetchall()
            conn.execute("SELECT 1 FROM current_documents LIMIT 1")
            conn.execute("SELECT 1 FROM feed_events LIMIT 1")
            conn.execute("SELECT 1 FROM document_revisions LIMIT 1")
            conn.execute("SELECT 1 FROM companies LIMIT 1")
        if not {"001_initial_schema.sql", "002_supplier_index.sql"}.issubset({r["version"] for r in versions}):
            raise HTTPException(503, detail="schema_not_ready")
        return {"status": "ready", "database": "postgresql"}

    @app.post("/events")
    def events(event: Event, authorization: Annotated[str | None, Depends(bearer_header)]):
        identity = authorize(authenticate(authorization, settings), "feed")
        try:
            status = ingest(settings.database_url, identity.company, event)
        except Conflict as exc:
            raise HTTPException(409, detail=exc.code) from None
        return {"status": status}

    @app.post("/answers")
    def answers(question: Question, authorization: Annotated[str | None, Depends(bearer_header)]):
        identity = authorize(authenticate(authorization, settings), "operations", "finance")
        if question.question.strip().casefold() != SUPPORTED_QUESTION:
            raise HTTPException(422, detail="unsupported_question")
        return answer(settings.database_url, identity.company, identity.role, question.supplier)

    return app
