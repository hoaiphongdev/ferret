"""Song ngữ vi/en. Chuỗi gốc tiếng Việt là khoá; bản tiếng Anh nằm trong en.json."""

from __future__ import annotations

import json
from importlib import resources

LANGS = {"vi": "Tiếng Việt", "en": "English"}
_lang = "vi"
_en: dict[str, str] | None = None


def set_lang(lang: str | None) -> None:
    global _lang
    _lang = lang if lang in LANGS else "vi"


def lang() -> str:
    return _lang


def tr(text: str) -> str:
    global _en
    if _lang == "vi":
        return text
    if _en is None:
        _en = json.loads(resources.files("ferret").joinpath("en.json").read_text("utf-8"))
    return _en.get(text) or text
