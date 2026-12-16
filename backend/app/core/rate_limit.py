"""Per-IP API rate limiting configuration using slowapi."""

from __future__ import annotations

import os

from slowapi import Limiter
from slowapi.util import get_remote_address


def _is_testing() -> bool:
    return os.getenv("TESTING", "").strip().lower() in {"1", "true", "yes"}


limiter = Limiter(
    key_func=get_remote_address,
    enabled=not _is_testing(),
)
