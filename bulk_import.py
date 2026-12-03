#!/usr/bin/env python3
"""
Bulk Question Importer for TNPSC Group 4 PollQuiz Bot
====================================================
Imports questions from a CSV or JSON file into questions.json,
validates Telegram Poll limits, and deduplicates by question ID.

Usage:
  python3 bulk_import.py my_questions.csv
  python3 bulk_import.py my_questions.json
"""
import csv
import json
import sys
from pathlib import Path

QUESTIONS_FILE = Path(__file__).parent / "questions.json"
LETTER_TO_IDX = {"A": 0, "B": 1, "C": 2, "D": 3, "0": 0, "1": 1, "2": 2, "3": 3}


def normalize_row(row: dict, idx: int) -> dict | None:
    qid = str(row.get("id") or f"custom_{idx}").strip()
    year = str(row.get("year") or "PYQ").strip()
    subject = str(row.get("subject") or "General Studies").strip()
    unit = str(row.get("unit") or subject).strip()
    question = str(row.get("question") or "").strip()

    if "options" in row and isinstance(row["options"], list):
        options = [str(o).strip()[:94] for o in row["options"]]
    else:
        options = [
            str(row.get("option_a") or "").strip()[:94],
            str(row.get("option_b") or "").strip()[:94],
            str(row.get("option_c") or "").strip()[:94],
            str(row.get("option_d") or "").strip()[:94],
        ]

    raw_corr = str(row.get("correct", "")).strip().upper()
    if raw_corr not in LETTER_TO_IDX or len(options) != 4 or not question or any(not o for o in options):
        return None

    correct = LETTER_TO_IDX[raw_corr]
    reason = str(row.get("reason") or f"Correct answer: ({['A','B','C','D'][correct]}) {options[correct]}").strip()

    if len(question) > 265:
        question = question[:262] + "..."

    return {
        "id": qid,
        "year": year,
        "subject": subject,
        "unit": unit,
        "question": question,
        "options": options,
        "correct": correct,
        "reason": reason,
    }


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python3 bulk_import.py <input.csv | input.json>")
        sys.exit(1)

    in_path = Path(sys.argv[1])
    if not in_path.exists():
        print(f"File not found: {in_path}")
        sys.exit(1)

    existing = json.loads(QUESTIONS_FILE.read_text(encoding="utf-8")) if QUESTIONS_FILE.exists() else []
    seen_ids = {q["id"] for q in existing}

    if in_path.suffix.lower() == ".csv":
        with open(in_path, "r", encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
    else:
        rows = json.loads(in_path.read_text(encoding="utf-8"))

    added = 0
    skipped = 0
    for i, row in enumerate(rows, start=1):
        item = normalize_row(row, i)
        if not item or item["id"] in seen_ids:
            skipped += 1
            continue
        existing.append(item)
        seen_ids.add(item["id"])
        added += 1

    QUESTIONS_FILE.write_text(json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Done! Added {added} new questions (skipped {skipped}). Total in questions.json: {len(existing)}")


if __name__ == "__main__":
    main()
