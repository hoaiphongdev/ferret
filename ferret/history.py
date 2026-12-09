"""Lưu lịch sử dung lượng giữa các lần chạy, để thấy System Data có phình lại không."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from .config import DATA_DIR
HISTORY = DATA_DIR / "history.json"
CRASH_ARCHIVE = DATA_DIR / "crashlogs"
MAX_ENTRIES = 500


def load() -> list[dict]:
    try:
        return json.loads(HISTORY.read_text())
    except (OSError, ValueError):
        return []


def append(kind: str, iphone: dict | None, **extra) -> dict:
    entry = {"ts": datetime.now().isoformat(timespec="seconds"), "kind": kind, "iphone": iphone, **extra}
    entries = load()
    entries.append(entry)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmp = HISTORY.with_suffix(".tmp")
    tmp.write_text(json.dumps(entries[-MAX_ENTRIES:], ensure_ascii=False, indent=1))
    tmp.replace(HISTORY)
    return entry
