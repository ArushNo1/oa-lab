"""Shared paths and problem loading for the OA lab CLI."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROBLEMS = ROOT / "problems"
TEMPLATES = ROOT / "templates"


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug or "problem"


def problem_dir(name: str) -> Path:
    path = Path(name)
    if path.is_dir():
        return path.resolve()
    candidate = PROBLEMS / name
    if candidate.is_dir():
        return candidate
    cwd = Path.cwd()
    if (cwd / "solution.cpp").exists() and (cwd / "fixtures.json").exists():
        return cwd
    raise SystemExit(f"problem not found: {name}")


def load_json(path: Path) -> dict:
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def dump_json(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def append_attempt(problem: Path, record: dict) -> None:
    log = problem / ".attempts.jsonl"
    with log.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")
