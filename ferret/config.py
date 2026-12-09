"""Cấu hình người dùng (ngôn ngữ, lần kiểm tra cập nhật gần nhất). Không import gì có chuỗi giao diện."""

from __future__ import annotations

import json
import os
from pathlib import Path

DATA_DIR = Path(os.environ.get("FERRET_HOME", Path.home() / "Library/Application Support/ferret"))
CONFIG = DATA_DIR / "config.json"


def load() -> dict:
    try:
        return json.loads(CONFIG.read_text())
    except (OSError, ValueError):
        return {}


def save(**updates) -> dict:
    cfg = {**load(), **updates}
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmp = CONFIG.with_suffix(".tmp")
    tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=1))
    tmp.replace(CONFIG)
    return cfg


def saved_lang() -> str | None:
    env = os.environ.get("FERRET_LANG")
    if env in ("vi", "en"):
        return env
    lang = load().get("lang")
    return lang if lang in ("vi", "en") else None
