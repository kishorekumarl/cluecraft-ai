"""CLI script to validate and import a JSON question pack into PostgreSQL."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db.session import AsyncSessionLocal, engine
from app.schemas.import_schemas import QuestionPackPayload
from app.services.question_importer import import_question_pack


async def _run(file_path: Path, dry_run: bool) -> None:
    raw = json.loads(file_path.read_text(encoding="utf-8"))
    payload = QuestionPackPayload.model_validate(raw)

    try:
        async with AsyncSessionLocal() as session:
            report = await import_question_pack(session, payload, dry_run=dry_run)
    finally:
        await engine.dispose()

    mode_label = "DRY-RUN" if dry_run else "COMMIT"
    print(f"=== Question Pack Import ({mode_label}): {report.pack_name} ===")
    print(f"  Passages inserted : {report.passages_inserted}")
    print(f"  Passages skipped  : {report.passages_skipped}")
    print(f"  Questions inserted: {report.questions_inserted}")
    print(f"  Questions skipped : {report.questions_skipped}")
    print(f"  Errors            : {len(report.errors)}")
    for err in report.errors:
        print(f"    - {err}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Import a JSON question pack.")
    parser.add_argument(
        "--file", required=True, type=Path, help="Path to question pack JSON file."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate without committing to PostgreSQL.",
    )
    args = parser.parse_args()
    asyncio.run(_run(args.file, args.dry_run))


if __name__ == "__main__":
    main()
