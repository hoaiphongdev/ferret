"""Đặt lại app nặng: gỡ app khỏi iPhone từ Mac để xoá sạch cache/dữ liệu của nó.

Ferret KHÔNG cài lại được app (App Store cần Apple ID trên máy). Sau khi gỡ, ferret lưu danh sách
kèm link App Store để người dùng cài lại. Cài lại thì phần app (StaticDiskUsage) quay về; phần thật
sự giải phóng lâu dài là dữ liệu/cache (DynamicDiskUsage).
"""

from __future__ import annotations

from .i18n import tr

import plistlib
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .iphone import AppUsage, _connect
from .targets import RISK_CAREFUL, RISK_MED, Target

MIN_DATA = 200 * 10**6  # chỉ gợi ý app giữ từ 200 MB dữ liệu trở lên

# App mà dữ liệu nằm chủ yếu trên máy: gỡ là mất (tin nhắn, file đã tải…).
LOCAL_DATA_HINTS = (
    "zalo", "wechat", "tencent.xin", "whatsapp", "telegram", "naver.line", "viber", "signal", "kakao",
    "messenger", "skype", "discord", "notes", "notion", "obsidian", "documents", "vlc", "infuse",
)


@dataclass
class UninstallResult:
    app: AppUsage
    ok: bool
    note: str = ""
    store_url: str = ""


def candidates(apps: list[AppUsage]) -> list[Target]:
    out = []
    for a in apps:
        if a.kind != "User" or a.data_bytes < MIN_DATA:
            continue
        local = any(h in a.bundle_id.lower() or h in a.name.lower() for h in LOCAL_DATA_HINTS)
        desc = (
            tr('Gỡ {0} khỏi iPhone để xoá {1:.1f} GB dữ liệu/cache. Cài lại từ App Store sau (app nặng {2:.1f} GB sẽ tải lại). Phải đăng nhập lại.').format(a.name, a.data_bytes / 1e9, a.app_bytes / 1e9)
        )
        if local:
            desc += tr(' ⚠ App này có thể lưu dữ liệu chỉ trên máy (tin nhắn, file tải về): SAO LƯU TRƯỚC khi gỡ.')
        out.append(
            Target(
                key=f"app:{a.bundle_id}",
                title=tr('Xoá & cài lại {0}').format(a.name),
                desc=desc,
                risk=RISK_CAREFUL if local else RISK_MED,
                default_on=False,
                mode="uninstall",
                size=a.data_bytes,
                note=a.bundle_id,
            )
        )
    return out


async def _store_urls(lockdown, bundle_ids: list[str]) -> dict[str, str]:
    from pymobiledevice3.services.installation_proxy import InstallationProxyService

    urls: dict[str, str] = {}
    async with InstallationProxyService(lockdown=lockdown) as ip:
        apps = await ip.browse(
            options={"ApplicationType": "User", "BundleIDs": bundle_ids, "ReturnAttributes": ["CFBundleIdentifier", "iTunesMetadata"]}
        )
    for a in apps:
        md = a.get("iTunesMetadata")
        try:
            meta = plistlib.loads(md) if isinstance(md, (bytes, bytearray)) else (md or {})
        except Exception:
            meta = {}
        if meta.get("itemId"):
            urls[a["CFBundleIdentifier"]] = f"https://apps.apple.com/app/id{meta['itemId']}"
    return urls


async def uninstall(apps: list[AppUsage], udid: str | None, out_dir: Path) -> tuple[list[UninstallResult], Path]:
    """Gỡ từng app; ghi danh sách cài lại (Markdown) trước khi gỡ để không bao giờ mất link."""
    from pymobiledevice3.services.installation_proxy import InstallationProxyService

    lockdown = await _connect(udid)
    urls = await _store_urls(lockdown, [a.bundle_id for a in apps])
    out_dir.mkdir(parents=True, exist_ok=True)
    note = out_dir / f"cai-lai-{datetime.now():%Y%m%d-%H%M%S}.md"
    lines = [tr('# App ferret đã gỡ, cần cài lại'), ""]
    lines += [f"- [{a.name}]({urls.get(a.bundle_id, f'https://apps.apple.com/search?term={a.name}')}) · `{a.bundle_id}`" for a in apps]
    note.write_text("\n".join(lines) + "\n")

    results: list[UninstallResult] = []
    async with InstallationProxyService(lockdown=lockdown) as ip:
        for a in apps:
            try:
                await ip.uninstall(a.bundle_id)
                results.append(UninstallResult(a, True, store_url=urls.get(a.bundle_id, "")))
            except Exception as e:
                results.append(UninstallResult(a, False, f"{type(e).__name__}: {e}"[:120], urls.get(a.bundle_id, "")))
    return results, note
