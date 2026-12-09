"""Một mục có thể dọn trên iPhone."""

from __future__ import annotations

from .i18n import tr

from dataclasses import dataclass

RISK_SAFE, RISK_MED, RISK_CAREFUL = tr('an toàn'), tr('vừa'), tr('cẩn thận')


@dataclass
class Target:
    key: str
    title: str
    desc: str
    risk: str
    default_on: bool
    mode: str  # iphone_crash
    size: int = 0
    count: int = 0
    note: str = ""
    available: bool = True
