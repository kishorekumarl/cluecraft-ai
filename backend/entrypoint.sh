#!/usr/bin/env sh
set -eu

echo "Waiting for PostgreSQL..."
python3 - <<'EOF'
import asyncio
import os
import sys
import asyncpg

async def wait_for_db():
    raw_url = os.getenv("DATABASE_URL", "")
    pg_url = raw_url.replace("postgresql+asyncpg://", "postgresql://")
    for attempt in range(1, 31):
        try:
            conn = await asyncpg.connect(pg_url)
            await conn.close()
            print("PostgreSQL is ready.")
            return
        except Exception as exc:
            print(f"DB not ready (attempt {attempt}/30): {exc}")
            await asyncio.sleep(2)
    sys.exit("Timed out waiting for PostgreSQL.")

asyncio.run(wait_for_db())
EOF

echo "Running Alembic migrations..."
alembic upgrade head

if [ "${AUTO_SEED:-true}" = "true" ]; then
  echo "Seeding initial question bank (AUTO_SEED=true)..."
  python3 scripts/seed_questions.py
else
  echo "Skipping initial seed (AUTO_SEED=${AUTO_SEED})."
fi

echo "Starting application on port ${PORT:-8000}..."
exec "$@"
