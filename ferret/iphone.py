"""Đọc dung lượng iPhone qua lockdown/usbmux (pymobiledevice3) và dọn crash log.

Những gì iOS cho máy tính đọc được:
- com.apple.disk_usage: tổng dung lượng, phân vùng iOS, dung lượng trống, và
  TotalDataAvailable (trống + phần iOS tự dọn được, gọi là purgeable).
- installation_proxy: dung lượng từng app (StaticDiskUsage = app, DynamicDiskUsage = dữ liệu).
- crash_reports (AFC): crash log và analytics log; xoá được.

Con số "Dữ liệu hệ thống" trong Cài đặt KHÔNG được iOS trả ra trực tiếp. Ferret suy ra phần
"Ảnh, media & dữ liệu hệ thống" = đã dùng − iOS − app. Đây là ước lượng.
"""

from __future__ import annotations

from .i18n import tr

import asyncio
import json
import logging
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from .config import DATA_DIR

for _name in ("pymobiledevice3", "asyncio"):
    logging.getLogger(_name).setLevel(logging.CRITICAL)


class IPhoneUnavailable(Exception):
    """Không đọc được iPhone. message là câu hướng dẫn cho người dùng; kind để code phân loại."""

    def __init__(self, message: str, kind: str = "other") -> None:
        super().__init__(message)
        self.kind = kind  # missing | locked | untrusted | other


@dataclass
class AppUsage:
    bundle_id: str
    name: str
    kind: str  # User / System
    app_bytes: int
    data_bytes: int

    @property
    def total(self) -> int:
        return self.app_bytes + self.data_bytes


@dataclass
class CrashLogs:
    count: int = 0
    bytes: int = 0


@dataclass
class IPhoneSnapshot:
    name: str
    model: str
    ios: str
    udid: str
    total: int  # TotalDiskCapacity
    data_capacity: int  # TotalDataCapacity
    free: int  # AmountDataAvailable
    free_with_purgeable: int  # TotalDataAvailable
    apps: list[AppUsage] = field(default_factory=list)
    crash: CrashLogs = field(default_factory=CrashLogs)
    taken_at: datetime = field(default_factory=datetime.now)
    demo: bool = False
    apps_state: str = "fresh"  # fresh | cached | pending

    @property
    def system(self) -> int:
        """Phân vùng iOS (hệ điều hành)."""
        return max(0, self.total - self.data_capacity)

    @property
    def used(self) -> int:
        return max(0, self.total - self.free)

    @property
    def purgeable(self) -> int:
        return max(0, self.free_with_purgeable - self.free)

    @property
    def apps_total(self) -> int:
        return sum(a.total for a in self.apps)

    @property
    def other(self) -> int:
        """Ảnh, media, tin nhắn và Dữ liệu hệ thống (phần iOS không cho đọc chi tiết).

        Không trừ purgeable: đo thực tế cho thấy purgeable trùng với cache nằm trong
        DynamicDiskUsage của app, nên trừ thêm sẽ bị tính hai lần.
        """
        return max(0, self.used - self.system - self.apps_total)

    def segments(self) -> list[tuple[str, int, str]]:
        """(nhãn, byte, màu) theo thứ tự vẽ trên thanh dung lượng."""
        if self.apps_state == "pending":
            return [
                ("iOS", self.system, "#7aa2f7"),
                (tr('Dữ liệu (đang phân tích app…)'), max(0, self.used - self.system), "#9d7cd8"),
                (tr('Trống'), self.free, "#3b4261"),
            ]
        return [
            ("iOS", self.system, "#7aa2f7"),
            (tr('Ứng dụng'), self.apps_total, "#bb9af7"),
            (tr('Ảnh, media & dữ liệu hệ thống'), self.other, "#f7768e"),
            (tr('Trống'), self.free, "#3b4261"),
        ]

    def to_record(self) -> dict:
        return {
            "name": self.name,
            "model": self.model,
            "ios": self.ios,
            "total": self.total,
            "used": self.used,
            "free": self.free,
            "system": self.system,
            "apps": self.apps_total,
            "purgeable": self.purgeable,
            "other": self.other,
            "crash_bytes": self.crash.bytes,
        }


async def _connect(udid: str | None = None):
    from pymobiledevice3 import exceptions as ex
    from pymobiledevice3.lockdown import create_using_usbmux

    try:
        return await create_using_usbmux(serial=udid, autopair=False)
    except (ex.NoDeviceConnectedError, ex.DeviceNotFoundError):
        raise IPhoneUnavailable(tr('Không thấy iPhone. Cắm cáp và mở khoá máy.'), "missing")
    except ex.PasswordRequiredError:
        raise IPhoneUnavailable(tr('iPhone đang khoá. Mở khoá màn hình rồi thử lại (phím r).'), "locked")
    except (ex.NotPairedError, ex.PairingError, ex.InvalidHostIDError):
        raise IPhoneUnavailable(tr('iPhone chưa tin cậy máy Mac này. Mở khoá iPhone và bấm “Tin cậy”.'), "untrusted")
    except (ex.ConnectionFailedError, ex.MuxException, OSError) as e:
        raise IPhoneUnavailable(tr('Không kết nối được iPhone ({0}).').format(type(e).__name__))


async def _crash_logs(lockdown) -> CrashLogs:
    from pymobiledevice3.services.crash_reports import CrashReportsManager

    result = CrashLogs()
    async with CrashReportsManager(lockdown) as cr:
        async for root, _dirs, files in cr.afc.walk("/"):
            for f in files:
                try:
                    st = await cr.afc.stat(f"{root.rstrip('/')}/{f}")
                except Exception:
                    continue
                result.count += 1
                result.bytes += int(st.get("st_size", 0))
    return result


async def _app_usage(lockdown) -> list[AppUsage]:
    """Phần chậm nhất (~20 s): iOS phải tính dung lượng từng app."""
    from pymobiledevice3.services.installation_proxy import InstallationProxyService

    async with InstallationProxyService(lockdown=lockdown) as ip:
        apps = await ip.get_apps(application_type="Any", calculate_sizes=True)
    return sorted(
        (
            AppUsage(
                bundle_id=bid,
                name=str(a.get("CFBundleDisplayName") or a.get("CFBundleName") or bid),
                kind=str(a.get("ApplicationType", "?")),
                app_bytes=int(a.get("StaticDiskUsage", 0) or 0),
                data_bytes=int(a.get("DynamicDiskUsage", 0) or 0),
            )
            for bid, a in apps.items()
        ),
        key=lambda x: x.total,
        reverse=True,
    )


async def app_usage(udid: str | None = None) -> list[AppUsage]:
    lockdown = await _connect(udid)
    try:
        apps = await _app_usage(lockdown)
        save_cached_apps(lockdown.udid if hasattr(lockdown, "udid") else (udid or ""), apps)
        return apps
    finally:
        close = getattr(lockdown, "close", None)
        if close:
            res = close()
            if asyncio.iscoroutine(res):
                await res


APPS_CACHE = DATA_DIR / "apps-cache.json"


def load_cached_apps(udid: str) -> list[AppUsage] | None:
    """Danh sách app lần quét trước, để hiện ngay trong lúc tính lại."""
    try:
        data = json.loads(APPS_CACHE.read_text()).get(udid)
        return [AppUsage(**a) for a in data["apps"]] if data else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def save_cached_apps(udid: str, apps: list[AppUsage]) -> None:
    if not udid or not apps:
        return
    try:
        cache = json.loads(APPS_CACHE.read_text())
    except (OSError, ValueError):
        cache = {}
    cache[udid] = {"ts": datetime.now().isoformat(timespec="seconds"), "apps": [a.__dict__ for a in apps]}
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        tmp = APPS_CACHE.with_suffix(".tmp")
        tmp.write_text(json.dumps(cache, ensure_ascii=False))
        tmp.replace(APPS_CACHE)
    except OSError:
        pass


async def snapshot(udid: str | None = None, with_apps: bool = True, with_crash: bool = True) -> IPhoneSnapshot:
    from pymobiledevice3.services.installation_proxy import InstallationProxyService

    lockdown = await _connect(udid)
    try:
        values = lockdown.all_values
        du = await lockdown.get_value(domain="com.apple.disk_usage")
        snap = IPhoneSnapshot(
            name=values.get("DeviceName", "iPhone"),
            model=values.get("ProductType", "?"),
            ios=values.get("ProductVersion", "?"),
            udid=values.get("UniqueDeviceID", udid or ""),
            total=int(du.get("TotalDiskCapacity", 0)),
            data_capacity=int(du.get("TotalDataCapacity", 0)),
            free=int(du.get("AmountDataAvailable", 0)),
            free_with_purgeable=int(du.get("TotalDataAvailable", du.get("AmountDataAvailable", 0))),
        )
        if with_apps:
            snap.apps = await _app_usage(lockdown)
            save_cached_apps(snap.udid, snap.apps)
        else:
            snap.apps_state = "pending"
        if with_crash:
            snap.crash = await _crash_logs(lockdown)
        return snap
    finally:
        close = getattr(lockdown, "close", None)
        if close:
            res = close()
            if asyncio.iscoroutine(res):
                await res


async def clear_crash_logs(archive_root: Path, udid: str | None = None) -> Path:
    """Kéo crash log về Mac (lưu trữ) rồi xoá trên iPhone. Trả về thư mục lưu trữ."""
    from pymobiledevice3.services.crash_reports import CrashReportsManager

    lockdown = await _connect(udid)
    out = archive_root / datetime.now().strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True, exist_ok=True)
    async with CrashReportsManager(lockdown) as cr:
        await cr.pull(str(out), entry="/", erase=True, progress_bar=False)
    return out


def demo_snapshot() -> IPhoneSnapshot:
    """Số liệu giả lập một iPhone bị System Data phình to, dùng cho --demo."""
    G = 10**9
    apps = [
        AppUsage("com.google.ios.youtube", "YouTube", "User", int(0.37 * G), int(6.4 * G)),
        AppUsage("com.zing.zalo", "Zalo", "User", int(0.28 * G), int(9.8 * G)),
        AppUsage("com.facebook.Messenger", "Messenger", "User", int(0.31 * G), int(3.1 * G)),
        AppUsage("com.zhiliaoapp.musically", "TikTok", "User", int(1.1 * G), int(4.2 * G)),
        AppUsage("com.apple.mobilesafari", "Safari", "System", int(0.01 * G), int(2.6 * G)),
        AppUsage("com.shopee.vn", "Shopee", "User", int(0.44 * G), int(1.9 * G)),
        AppUsage("com.tencent.xin", "WeChat", "User", int(0.98 * G), int(1.2 * G)),
    ]
    return IPhoneSnapshot(
        name="iPhone (demo)",
        model="iPhone12,3",
        ios="26.6.2",
        udid="DEMO",
        total=256 * G,
        data_capacity=int(248.4 * G),
        free=int(31.2 * G),
        free_with_purgeable=int(39.6 * G),
        apps=apps,
        crash=CrashLogs(count=1842, bytes=int(2.3 * G)),
        demo=True,
    )
