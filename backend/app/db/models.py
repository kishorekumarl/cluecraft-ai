"""Async SQLAlchemy 2.0 ORM models for ClueCraft AI."""

from __future__ import annotations

import enum
import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum as SAEnum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.ext.asyncio import AsyncAttrs
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(AsyncAttrs, DeclarativeBase):
    """Declarative base with async attribute loading support."""


class Subject(str, enum.Enum):
    """Supported assessment and tutoring subjects."""

    AMC_MATH = "AMC_MATH"
    ELA = "ELA"
    SCIENCE = "SCIENCE"
    SOCIAL_STUDIES = "SOCIAL_STUDIES"


class QuestionType(str, enum.Enum):
    """Supported question interaction formats."""

    MULTIPLE_CHOICE = "MULTIPLE_CHOICE"
    NUMERIC_INPUT = "NUMERIC_INPUT"


class SessionMode(str, enum.Enum):
    """Test session modes controlling AI tutor hint availability."""

    PRACTICE = "PRACTICE"
    ASSESSMENT = "ASSESSMENT"
    AMC8_MOCK = "AMC8_MOCK"
    MISSED_REVIEW = "MISSED_REVIEW"


class SessionStatus(str, enum.Enum):
    """Lifecycle states of a test session."""

    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"


class TutorRole(str, enum.Enum):
    """Message author roles in AI tutor conversation history."""

    USER = "USER"
    ASSISTANT = "ASSISTANT"


def _enum_values(enum_cls: type[enum.Enum]) -> list[str]:
    return [member.value for member in enum_cls]


class User(Base):
    """Middle school student profile (Grades 6-8)."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("grade_level IN (6, 7, 8)", name="ck_users_grade_level"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    email: Mapped[str] = mapped_column(
        String(255), unique=True, nullable=False, index=True
    )
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    grade_level: Mapped[int] = mapped_column(Integer, nullable=False)
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    avatar_icon: Mapped[str] = mapped_column(
        String(64), nullable=False, default="compass", server_default="compass"
    )
    xp_points: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    current_streak: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    longest_streak: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    last_active_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    test_sessions: Mapped[list["TestSession"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    badges: Mapped[list["UserBadge"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class UserBadge(Base):
    """Unlockable achievement badge earned by a student."""

    __tablename__ = "user_badges"
    __table_args__ = (
        Index("ix_user_badges_user_badge_unique", "user_id", "badge_code", unique=True),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    badge_code: Mapped[str] = mapped_column(String(64), nullable=False)
    earned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    user: Mapped["User"] = relationship(back_populates="badges")


class Passage(Base):
    """Reading passage grouping multiple ELA questions."""

    __tablename__ = "passages"
    __table_args__ = (
        CheckConstraint("grade_level IN (6, 7, 8)", name="ck_passages_grade_level"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    title: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    grade_level: Mapped[int] = mapped_column(Integer, nullable=False)
    lexile_band: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    questions: Mapped[list["Question"]] = relationship(
        back_populates="passage", cascade="all, delete-orphan"
    )


class Question(Base):
    """Adaptive question bank item for AMC Math or ELA."""

    __tablename__ = "questions"
    __table_args__ = (
        CheckConstraint("grade_level IN (6, 7, 8)", name="ck_questions_grade_level"),
        CheckConstraint(
            "difficulty >= 1 AND difficulty <= 5", name="ck_questions_difficulty"
        ),
        Index(
            "ix_questions_subject_grade_difficulty",
            "subject",
            "grade_level",
            "difficulty",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    subject: Mapped[Subject] = mapped_column(
        SAEnum(Subject, name="subject_enum", values_callable=_enum_values),
        nullable=False,
    )
    grade_level: Mapped[int] = mapped_column(Integer, nullable=False)
    topic: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    difficulty: Mapped[int] = mapped_column(Integer, nullable=False)
    question_type: Mapped[QuestionType] = mapped_column(
        SAEnum(QuestionType, name="question_type_enum", values_callable=_enum_values),
        nullable=False,
    )
    passage_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("passages.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    prompt_latex: Mapped[str] = mapped_column(Text, nullable=False)
    choices: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB, nullable=True)
    correct_answer: Mapped[str] = mapped_column(String(255), nullable=False)
    solution_steps: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    passage: Mapped["Passage | None"] = relationship(back_populates="questions")
    attempts: Mapped[list["QuestionAttempt"]] = relationship(
        back_populates="question", cascade="all, delete-orphan"
    )
    tutor_messages: Mapped[list["TutorMessage"]] = relationship(
        back_populates="question", cascade="all, delete-orphan"
    )


class TestSession(Base):
    """Adaptive practice or assessment session for a student."""

    __test__ = False
    __tablename__ = "test_sessions"
    __table_args__ = (
        CheckConstraint(
            "current_difficulty >= 1 AND current_difficulty <= 5",
            name="ck_test_sessions_current_difficulty",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    subject: Mapped[Subject] = mapped_column(
        SAEnum(Subject, name="subject_enum", values_callable=_enum_values),
        nullable=False,
    )
    mode: Mapped[SessionMode] = mapped_column(
        SAEnum(SessionMode, name="session_mode_enum", values_callable=_enum_values),
        nullable=False,
    )
    current_difficulty: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[SessionStatus] = mapped_column(
        SAEnum(SessionStatus, name="session_status_enum", values_callable=_enum_values),
        nullable=False,
        default=SessionStatus.IN_PROGRESS,
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    time_limit_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    question_order: Mapped[list[str] | None] = mapped_column(JSONB, nullable=True)
    topic_filter: Mapped[str | None] = mapped_column(String(120), nullable=True)

    user: Mapped["User"] = relationship(back_populates="test_sessions")
    attempts: Mapped[list["QuestionAttempt"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )
    tutor_messages: Mapped[list["TutorMessage"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )


class QuestionAttempt(Base):
    """Student response record for a question within a test session."""

    __tablename__ = "question_attempts"
    __table_args__ = (
        CheckConstraint("hints_used >= 0", name="ck_question_attempts_hints_used"),
        CheckConstraint(
            "time_spent_seconds >= 0", name="ck_question_attempts_time_spent"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("test_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    question_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("questions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_answer: Mapped[str] = mapped_column(String(255), nullable=False)
    is_correct: Mapped[bool] = mapped_column(Boolean, nullable=False)
    is_flagged: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    hints_used: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    time_spent_seconds: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    session: Mapped["TestSession"] = relationship(back_populates="attempts")
    question: Mapped["Question"] = relationship(back_populates="attempts")


class TutorMessage(Base):
    """Conversational AI tutor message tied to a session and question."""

    __tablename__ = "tutor_messages"
    __table_args__ = (
        CheckConstraint(
            "hint_level >= 0 AND hint_level <= 3",
            name="ck_tutor_messages_hint_level",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("test_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    question_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("questions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role: Mapped[TutorRole] = mapped_column(
        SAEnum(TutorRole, name="tutor_role_enum", values_callable=_enum_values),
        nullable=False,
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    hint_level: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    session: Mapped["TestSession"] = relationship(back_populates="tutor_messages")
    question: Mapped["Question"] = relationship(back_populates="tutor_messages")
