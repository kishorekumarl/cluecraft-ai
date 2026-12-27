"""FastAPI application entry point for ClueCraft AI."""

from __future__ import annotations

import os

from dotenv import load_dotenv

load_dotenv()

from fastapi import Depends, FastAPI, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.routes.admin_questions import router as admin_questions_router
from app.api.routes.auth import router as auth_router
from app.api.routes.insights import router as insights_router
from app.api.routes.mock_exam import router as mock_exam_router
from app.api.routes.tests import router as tests_router
from app.api.routes.tutor import router as tutor_router
from app.core.rate_limit import limiter
from app.db.session import get_db

app = FastAPI(
    title="ClueCraft AI API",
    version="0.1.0",
    description="Adaptive middle school AMC Math & ELA assessment and AI tutoring portal.",
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

_raw_cors_origins = os.getenv(
    "CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
)
_cors_origins = [o.strip() for o in _raw_cors_origins.split(",") if o.strip()]
_cors_origin_regex = os.getenv("CORS_ORIGIN_REGEX", r"https://.*\.vercel\.app")

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_origin_regex=_cors_origin_regex or None,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(admin_questions_router)
app.include_router(auth_router)
app.include_router(insights_router)
app.include_router(mock_exam_router)
app.include_router(tests_router)
app.include_router(tutor_router)


@app.get("/health", tags=["health"])
@app.get("/api/health", tags=["health"])
async def health_check(db: AsyncSession = Depends(get_db)) -> JSONResponse:
    """Verify API liveness and PostgreSQL connectivity."""
    try:
        await db.execute(text("SELECT 1"))
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content={"status": "ok", "database": "connected"},
        )
    except Exception:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "error", "database": "disconnected"},
        )
