"""Small helpers for writing lead output to CSV."""

from __future__ import annotations

import csv
import os


def write_csv(rows: list[dict], path: str, columns: list[str] | None = None) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    if not rows:
        # Still write an empty file with headers if we know them.
        columns = columns or []
        with open(path, "w", newline="", encoding="utf-8-sig") as fh:
            csv.writer(fh).writerow(columns)
        return
    columns = columns or list(rows[0].keys())
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(fh, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
