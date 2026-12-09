"""Ép iOS dọn cache bằng "áp lực dung lượng".

iOS chỉ xoá cache purgeable (CacheDelete) khi máy sắp hết chỗ. Ferret ghi các file mồi vào phân
vùng Media qua AFC cho tới khi dung lượng trống xuống gần ngưỡng an toàn, theo dõi purgeable sau
mỗi file, rồi LUÔN xoá file mồi (kể cả khi lỗi hoặc bị huỷ).

Đây là thử nghiệm: chưa có nguồn nào xác nhận iOS 26 dọn System Data theo cách này. Kết quả được đo
trước/sau nên người dùng tự thấy có hiệu quả hay không.

File mồi nằm trong FILLER_DIR. Nếu ferret bị tắt ngang, lần quét sau sẽ tự dọn thư mục này.
"""

from __future__ import annotations

from .i18n import tr

import asyncio
import os
import time
from dataclasses import dataclass
from typing import Callable

from .iphone import _connect

FILLER_DIR = "/.ferret-purge-filler"
CHUNK = 512 * 1024**2  # mỗi file mồi 512 MiB
BUF = 8 * 1024**2
DEFAULT_MARGIN = 3 * 10**9  # luôn chừa lại ít nhất 3 GB trống
ASSUMED_SPEED = 35e6  # byte/giây qua USB, đo được trên iPhone 11 Pro (Lightning)


@dataclass
class DiskState:
    free: int
    free_with_purgeable: int

    @property
    def purgeable(self) -> int:
        return max(0, self.free_with_purgeable - self.free)


@dataclass
class PurgeProgress:
    written: int
    target: int
    state: DiskState
    speed: float  # byte/giây
    message: str = ""


@dataclass
class PurgeResult:
    before: DiskState
    after: DiskState
    lowest_free: int
    written: int
    seconds: float
    cancelled: bool
    stopped_reason: str


def estimate_seconds(free: int, margin: int = DEFAULT_MARGIN, speed: float = ASSUMED_SPEED) -> float:
    return max(0, free - margin) / speed


async def _state(lockdown) -> DiskState:
    du = await lockdown.get_value(domain="com.apple.disk_usage")
    free = int(du.get("AmountDataAvailable", 0))
    return DiskState(free=free, free_with_purgeable=int(du.get("TotalDataAvailable", free)))


async def remove_leftover(udid: str | None = None) -> bool:
    """Xoá file mồi còn sót từ lần chạy bị ngắt. Trả về True nếu đã dọn được thứ gì đó."""
    from pymobiledevice3.services.afc import AfcService

    lockdown = await _connect(udid)
    async with AfcService(lockdown) as afc:
        if await afc.exists(FILLER_DIR):
            await afc.rm(FILLER_DIR, force=True)
            return True
    return False


async def pressure_purge(
    udid: str | None,
    on_progress: Callable[[PurgeProgress], None],
    cancel: asyncio.Event,
    margin: int = DEFAULT_MARGIN,
) -> PurgeResult:
    from pymobiledevice3.services.afc import AfcService

    lockdown = await _connect(udid)
    before = await _state(lockdown)
    target = max(0, before.free - margin)
    written, lowest = 0, before.free
    reason = ""
    t0 = time.monotonic()
    buf = os.urandom(BUF)  # dữ liệu ngẫu nhiên: không bị nén/gộp, chiếm chỗ thật

    async with AfcService(lockdown) as afc:
        try:
            await afc.makedirs(FILLER_DIR)
            idx = 0
            while True:
                state = await _state(lockdown)
                lowest = min(lowest, state.free)
                speed = written / max(time.monotonic() - t0, 0.001)
                if cancel.is_set():
                    reason = tr('bạn đã dừng')
                    break
                if state.free - CHUNK < margin:
                    reason = tr('đã chạm ngưỡng an toàn (chừa {0:.0f} GB trống)').format(margin / 1e9)
                    break
                if before.purgeable > 1e9 and state.purgeable < 0.1 * before.purgeable:
                    reason = tr('iOS đã dọn gần hết phần purgeable')
                    break
                on_progress(PurgeProgress(written, target, state, speed, tr('Đang ghi file mồi #{0}').format(idx + 1)))
                handle = await afc.fopen(f"{FILLER_DIR}/fill-{idx:04d}.bin", "w")
                try:
                    for _ in range(CHUNK // BUF):
                        if cancel.is_set():
                            break
                        await afc.fwrite(handle, buf)
                        written += BUF
                finally:
                    await afc.fclose(handle)
                idx += 1
        finally:
            # Luôn gỡ file mồi, kể cả khi lỗi/huỷ.
            on_progress(PurgeProgress(written, target, await _state(lockdown), 0, tr('Đang xoá file mồi…')))
            await afc.rm(FILLER_DIR, force=True)

    await asyncio.sleep(5)  # cho iOS cập nhật số liệu dung lượng
    after = await _state(lockdown)
    return PurgeResult(before, after, lowest, written, time.monotonic() - t0, cancel.is_set(), reason)
