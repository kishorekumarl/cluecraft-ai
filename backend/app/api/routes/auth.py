"""Authentication, demo user, and student dashboard routes."""

from __future__ import annotations

import os
import uuid
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.rate_limit import limiter
from app.db.models import SessionStatus, Subject, TestSession, User
from app.db.session import get_db
from app.schemas.auth_schemas import (
    AuthResponse,
    LoginRequest,
    RecentSessionItem,
    RegisterRequest,
    UserDashboardResponse,
    UserProfile,
)

router = APIRouter(tags=["auth"])

JWT_SECRET = os.getenv("JWT_SECRET_KEY", "cluecraft-dev-secret-change-in-prod")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "1440"))


def _hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def _verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))


def _create_access_token(user_id: uuid.UUID) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(minutes=JWT_EXPIRE_MINUTES),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


@router.post(
    "/api/auth/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("5/minute")
async def register_student(
    request: Request,
    payload: RegisterRequest,
    db: AsyncSession = Depends(get_db),
) -> AuthResponse:
    """Register a new student account and return a bearer JWT."""
    normalized_email = payload.email.strip().lower()
    existing = await db.scalar(select(User).where(User.email == normalized_email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        email=normalized_email,
        full_name=payload.full_name.strip(),
        grade_level=payload.grade_level,
        password_hash=_hash_password(payload.password),
        avatar_icon=payload.avatar_icon,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    return AuthResponse(
        access_token=_create_access_token(user.id),
        user=UserProfile.model_validate(user),
    )


@router.post("/api/auth/login", response_model=AuthResponse)
async def login_student(
    payload: LoginRequest,
    db: AsyncSession = Depends(get_db),
) -> AuthResponse:
    """Authenticate a student by email and password."""
    normalized_email = payload.email.strip().lower()
    user = await db.scalar(select(User).where(User.email == normalized_email))
    if (
        user is None
        or not user.password_hash
        or not _verify_password(payload.password, user.password_hash)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    return AuthResponse(
        access_token=_create_access_token(user.id),
        user=UserProfile.model_validate(user),
    )


@router.get("/api/auth/demo-users", response_model=list[UserProfile])
async def list_demo_users(
    db: AsyncSession = Depends(get_db),
) -> list[UserProfile]:
    """Return seeded demo users (accounts without password_hash) ordered by grade."""
    users = (
        await db.scalars(
            select(User)
            .where(User.password_hash.is_(None))
            .order_by(User.grade_level.asc(), User.full_name.asc())
        )
    ).all()
    return [UserProfile.model_validate(u) for u in users]


@router.get("/api/users/{user_id}/dashboard", response_model=UserDashboardResponse)
async def get_user_dashboard(
    user_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> UserDashboardResponse:
    """Return student profile and aggregated multi-subject session history."""
    user = await db.scalar(select(User).where(User.id == user_id))
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User {user_id} not found.",
        )

    sessions = (
        await db.scalars(
            select(TestSession)
            .options(selectinload(TestSession.attempts))
            .where(TestSession.user_id == user.id)
            .order_by(TestSession.started_at.desc())
        )
    ).all()

    total_sessions_completed = sum(
        1 for s in sessions if s.status == SessionStatus.COMPLETED
    )

    total_answered = 0
    total_correct = 0
    highest_difficulty_by_subject: dict[Subject, int] = {
        subj: 0 for subj in Subject
    }

    for s in sessions:
        if s.current_difficulty > highest_difficulty_by_subject[s.subject]:
            highest_difficulty_by_subject[s.subject] = s.current_difficulty
        total_answered += len(s.attempts)
        total_correct += sum(1 for a in s.attempts if a.is_correct)

    overall_accuracy = (
        round(total_correct / total_answered, 4) if total_answered > 0 else 0.0
    )

    recent_sessions = [
        RecentSessionItem(
            session_id=s.id,
            subject=s.subject,
            mode=s.mode,
            status=s.status,
            current_difficulty=s.current_difficulty,
            answered_count=len(s.attempts),
            correct_count=sum(1 for a in s.attempts if a.is_correct),
            started_at=s.started_at,
            completed_at=s.completed_at,
        )
        for s in sessions[:5]
    ]

    return UserDashboardResponse(
        user=UserProfile.model_validate(user),
        total_sessions_completed=total_sessions_completed,
        overall_accuracy=overall_accuracy,
        highest_difficulty_by_subject=highest_difficulty_by_subject,
        recent_sessions=recent_sessions,
    )
