"""
Read and write JSON Lines (JSONL) files with UTF-8 encoding.

JSONL = one JSON object per line. Easy to append and stream later.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable


def save_jsonl(records: Iterable[dict[str, Any]], output_path: str | Path) -> int:
    """
    Write records to a UTF-8 JSONL file (overwrites if the file exists).

    Returns the number of records written.
    """
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    count = 0
    with path.open("w", encoding="utf-8") as handle:
        for record in records:
            line = json.dumps(record, ensure_ascii=False)
            handle.write(line + "\n")
            count += 1
    return count


def load_jsonl(input_path: str | Path) -> list[dict[str, Any]]:
    """Load all records from a UTF-8 JSONL file."""
    path = Path(input_path)
    if not path.exists():
        raise FileNotFoundError(f"JSONL file not found: {path}")

    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                records.append(json.loads(stripped))
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"Invalid JSON on line {line_number} of {path}: {exc}"
                ) from exc
    return records
