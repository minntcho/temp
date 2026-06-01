from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from .hash_utils import sha256_file


@dataclass(frozen=True)
class JsonlWriteStats:
    row_count: int
    sha256: str


def dumps_jsonl_row(row: dict[str, Any]) -> str:
    return json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def write_jsonl(path: Path | str, rows: Iterable[dict[str, Any]]) -> JsonlWriteStats:
    resolved_path = Path(path)
    resolved_path.parent.mkdir(parents=True, exist_ok=True)
    row_count = 0

    with resolved_path.open("w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(dumps_jsonl_row(row))
            f.write("\n")
            row_count += 1

    return JsonlWriteStats(row_count=row_count, sha256=sha256_file(resolved_path))


def read_jsonl(path: Path | str) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    resolved_path = Path(path)

    with resolved_path.open(encoding="utf-8") as f:
        for line_number, line in enumerate(f, start=1):
            if not line.strip():
                raise ValueError(f"{resolved_path}: blank line at {line_number}")
            record = json.loads(line)
            if not isinstance(record, dict):
                raise ValueError(f"{resolved_path}: line {line_number} is not a JSON object")
            records.append(record)

    return records


def count_jsonl_rows(path: Path | str) -> int:
    return len(read_jsonl(path))
