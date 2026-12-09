"""Cập nhật / gỡ ferret khi được cài bằng `uv tool` từ GitHub."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

from . import __version__, config

REPO = "hoaiphongdev/ferret"
SOURCE = f"git+https://github.com/{REPO}"
RAW_VERSION = f"https://raw.githubusercontent.com/{REPO}/main/ferret/__init__.py"
INSTALL = f"curl -fsSL https://raw.githubusercontent.com/{REPO}/main/install.sh | bash"


def _v(s: str) -> tuple[int, ...]:
    return tuple(int(x) for x in re.findall(r"\d+", s)[:3])


def latest_version(timeout: float = 4) -> str | None:
    try:
        with urllib.request.urlopen(RAW_VERSION, timeout=timeout) as r:
            m = re.search(r'__version__\s*=\s*"([^"]+)"', r.read().decode())
            return m.group(1) if m else None
    except Exception:
        return None


def newer_available(force: bool = False) -> str | None:
    """Kiểm tra tối đa 1 lần/ngày (trừ khi force). Trả về số phiên bản mới nếu có."""
    cfg = config.load()
    last = cfg.get("update_checked")
    if not force and last:
        try:
            if datetime.now() - datetime.fromisoformat(last) < timedelta(days=1):
                v = cfg.get("update_latest")
                return v if v and _v(v) > _v(__version__) else None
        except ValueError:
            pass
    v = latest_version()
    if v:
        config.save(update_checked=datetime.now().isoformat(timespec="seconds"), update_latest=v)
    return v if v and _v(v) > _v(__version__) else None


def uv_bin() -> str | None:
    for cand in (shutil.which("uv"), Path.home() / ".local/bin/uv", Path.home() / ".cargo/bin/uv"):
        if cand and Path(cand).exists():
            return str(cand)
    return None


def installed_by_uv() -> bool:
    return (Path(sys.prefix) / "uv-receipt.toml").exists() and uv_bin() is not None


def uv_install_cmd() -> list[str]:
    return [uv_bin() or "uv", "tool", "install", "--force", "--python", "3.13", "--refresh-package", "ferret", SOURCE]


def uv_uninstall_cmd() -> list[str]:
    return [uv_bin() or "uv", "tool", "uninstall", "ferret"]
