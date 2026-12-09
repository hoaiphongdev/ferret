"""Khởi động lại iPhone từ Mac và chờ máy quay lại (đã mở khoá) để đo tiếp."""

from __future__ import annotations

from .i18n import tr

import asyncio
import time
from typing import Callable

from .iphone import IPhoneSnapshot, IPhoneUnavailable, _connect, snapshot

Status = Callable[[str], None]


async def restart(udid: str | None = None) -> None:
    from pymobiledevice3.services.diagnostics import DiagnosticsService

    lockdown = await _connect(udid)
    # Máy chỉ tắt khi kết nối diagnostics đóng lại, nên phải ra khỏi `async with` trước khi chờ.
    async with DiagnosticsService(lockdown=lockdown) as diag:
        await diag.restart()


async def _reachable(udid: str | None) -> str:
    """'ok' | 'locked' | 'gone' (đọc nhẹ, không cần mở khoá ở bước kết nối)."""
    try:
        lockdown = await _connect(udid)
    except IPhoneUnavailable as e:
        return "locked" if e.kind in ("locked", "untrusted") else "gone"
    close = getattr(lockdown, "close", None)
    if close:
        res = close()
        if asyncio.iscoroutine(res):
            await res
    return "ok"


async def wait_until_back(udid: str | None, status: Status, timeout: float = 900, with_apps: bool = False) -> IPhoneSnapshot:
    """Chờ máy rớt kết nối, rồi chờ máy lên lại và đọc được dung lượng (cần người dùng mở khoá)."""
    start = time.monotonic()
    status(tr('Đang chờ iPhone tắt…'))
    while time.monotonic() - start < 90:
        if await _reachable(udid) == "gone":
            break
        await asyncio.sleep(2)
    status(tr('iPhone đang khởi động lại…'))
    last = ""
    while time.monotonic() - start < timeout:
        try:
            return await snapshot(udid, with_apps=with_apps, with_crash=False)
        except IPhoneUnavailable as e:
            msg = tr('Mở khoá iPhone để ferret đo lại.') if e.kind in ("locked", "untrusted") else tr('Chờ iPhone kết nối lại…')
        except Exception:
            msg = tr('Mở khoá iPhone để ferret đo lại.')
        if msg != last:
            status(msg)
            last = msg
        await asyncio.sleep(3)
    raise IPhoneUnavailable(tr('Quá thời gian chờ iPhone khởi động lại. Kiểm tra cáp rồi bấm r.'))
