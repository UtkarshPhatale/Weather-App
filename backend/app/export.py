"""Serialize stored records to JSON, CSV or Markdown."""
from __future__ import annotations

import csv
import io
import json

FIELDS = [
    "id", "location", "latitude", "longitude", "start_date", "end_date",
    "avg_temp_c", "min_temp_c", "max_temp_c", "note", "created_at", "updated_at",
]

FORMATS = {
    "json": "application/json",
    "csv": "text/csv",
    "markdown": "text/markdown",
}


def to_json(rows: list[dict]) -> str:
    return json.dumps(rows, indent=2)


def to_csv(rows: list[dict]) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=FIELDS, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()


def to_markdown(rows: list[dict]) -> str:
    head = "| " + " | ".join(FIELDS) + " |"
    sep = "|" + "|".join("---" for _ in FIELDS) + "|"

    def cell(v):
        return str(v if v is not None else "").replace("|", "\\|").replace("\n", " ")

    lines = [head, sep]
    for r in rows:
        lines.append("| " + " | ".join(cell(r.get(f)) for f in FIELDS) + " |")
    return "\n".join(lines) + "\n"


def render(rows: list[dict], fmt: str) -> tuple[str, str]:
    if fmt == "json":
        return to_json(rows), FORMATS[fmt]
    if fmt == "csv":
        return to_csv(rows), FORMATS[fmt]
    if fmt == "markdown":
        return to_markdown(rows), FORMATS[fmt]
    raise ValueError(f"Unsupported format '{fmt}'. Use json, csv or markdown.")
