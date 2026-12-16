"""CLI script to generate a SymPy-verified JSON question pack via LLM."""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

load_dotenv()

from app.db.models import Subject
from app.services.question_generator import generate_question_pack


async def _run(
    *,
    subject: Subject,
    grade: int,
    topic: str,
    count: int,
    include_passage: bool,
    out_path: Path,
) -> None:
    pack = await generate_question_pack(
        subject=subject,
        grade_level=grade,  # type: ignore[arg-type]
        topic=topic,
        count=count,
        include_passage=include_passage,
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(pack.model_dump_json(indent=2), encoding="utf-8")
    print(
        f"Generated '{pack.pack_name}' with {len(pack.passages)} passages and "
        f"{len(pack.questions)} verified questions -> {out_path}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate a SymPy-verified question pack JSON file."
    )
    parser.add_argument(
        "--subject",
        required=True,
        choices=[s.value for s in Subject],
        help="Target subject.",
    )
    parser.add_argument(
        "--grade",
        required=True,
        type=int,
        choices=[6, 7, 8],
        help="Target grade level (6, 7, or 8).",
    )
    parser.add_argument("--topic", required=True, help="Topic name.")
    parser.add_argument("--count", type=int, default=5, help="Number of questions.")
    parser.add_argument(
        "--include-passage",
        action="store_true",
        help="Include a reading/scenario passage.",
    )
    parser.add_argument(
        "--out",
        required=True,
        type=Path,
        help="Output JSON file path.",
    )
    args = parser.parse_args()
    asyncio.run(
        _run(
            subject=Subject(args.subject),
            grade=args.grade,
            topic=args.topic,
            count=args.count,
            include_passage=args.include_passage,
            out_path=args.out,
        )
    )


if __name__ == "__main__":
    main()
