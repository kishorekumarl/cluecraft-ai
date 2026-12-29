"""Pydantic v2 schemas for Student Study Streaks, XP & Achievement Badges."""

from __future__ import annotations

import uuid
from datetime import date, datetime

from pydantic import BaseModel


class BadgeInfo(BaseModel):
    """Metadata and unlock status for an achievement badge."""

    badge_code: str
    title: str
    description: str
    earned: bool
    earned_at: datetime | None = None


class GamificationUpdate(BaseModel):
    """Incremental XP, streak, and newly unlocked badges returned on submit."""

    xp_earned: int
    total_xp: int
    current_streak: int
    newly_unlocked_badges: list[BadgeInfo] = []


class UserGamificationResponse(BaseModel):
    """Full gamification profile for a student."""

    user_id: uuid.UUID
    total_xp: int
    level: int
    xp_into_level: int
    xp_for_next_level: int
    current_streak: int
    longest_streak: int
    last_active_date: date | None
    badges: list[BadgeInfo]
