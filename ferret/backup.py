"""Làm mới iPhone: backup mã hoá → kiểm tra → nhân bản → (bạn xoá máy) → khôi phục → đo lại.

Đây là cách duy nhất chắc chắn đưa "Dữ liệu hệ thống" về mức bình thường. Thiết kế an toàn, học từ
ios-system-data-cleaner:
- Bắt buộc backup MÃ HOÁ (chỉ backup mã hoá mới giữ Keychain, mật khẩu Wi-Fi, dữ liệu Sức khoẻ).
- Không bao giờ ghi đè backup cũ: bản cũ được đổi tên sang một bên trước khi backup mới.
- Backup phải qua đủ các bước kiểm tra, và được nhân bản APFS (tức thì, gần như không tốn chỗ),
  thì mới cho sang bước xoá máy.
- Ferret KHÔNG tự xoá iPhone. Bạn tự xoá trong Cài đặt: iOS sẽ hỏi mật khẩu Apple ID để tắt
  Find My và Khoá kích hoạt, việc đó phải là của chủ máy.
- Ferret không bao giờ xoá backup nào.
- Trạng thái được lưu ra đĩa, nên tắt ferret giữa chừng vẫn làm tiếp được.
"""

from __future__ import annotations

from .i18n import tr

import asyncio
import json
import plistlib
import shutil
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

from .history import DATA_DIR
from .iphone import IPhoneSnapshot, _connect

BACKUP_ROOT = DATA_DIR / "backups"
STATE_FILE = DATA_DIR / "refresh-state.json"
APPLE_EPOCH = datetime(2001, 1, 1, tzinfo=timezone.utc)

STEPS = ["preflight", "encrypt", "backup", "verify", "erase", "restore", "measure"]


@dataclass
class Check:
    name: str
    ok: bool | None  # None = chỉ để biết
    detail: str
    blocking: bool = True


# ---------- trạng thái lưu đĩa ----------
def load_state() -> dict:
    try:
        return json.loads(STATE_FILE.read_text())
    except (OSError, ValueError):
        return {}


def save_state(**updates) -> dict:
    state = load_state()
    state.update(updates)
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=1, default=str))
    return state


def clear_state() -> None:
    STATE_FILE.unlink(missing_ok=True)


# ---------- kiểm tra trước ----------
async def will_encrypt(lockdown) -> bool:
    try:
        return bool(await lockdown.get_value("com.apple.mobile.backup", "WillEncrypt"))
    except Exception:
        return False


async def find_my_on(lockdown) -> bool | None:
    try:
        return bool(await lockdown.get_value("com.apple.fmip", "IsAssociated"))
    except Exception:
        return None


def estimated_backup_size(phone: IPhoneSnapshot) -> int:
    """Ước lượng thận trọng: mọi thứ đã dùng trừ phần iOS và phần cài đặt app (backup không chứa app)."""
    return max(1, phone.used - phone.system - sum(a.app_bytes for a in phone.apps))


async def preflight(phone: IPhoneSnapshot, udid: str | None = None) -> list[Check]:
    lockdown = await _connect(udid)
    checks = [Check(tr('iPhone đã kết nối và mở khoá'), True, f"{phone.name} · iOS {phone.ios}")]

    BACKUP_ROOT.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(BACKUP_ROOT).free
    need = int(estimated_backup_size(phone) * 1.2) + 5 * 10**9
    checks.append(Check(tr('Mac đủ chỗ cho backup'), free >= need, tr('cần ~{0:.0f} GB, Mac đang trống {1:.0f} GB').format(need / 1e9, free / 1e9)))

    enc = await will_encrypt(lockdown)
    checks.append(
        Check(
            tr('Backup đã bật mã hoá'),
            enc,
            tr('đã bật') if enc else tr('chưa bật: ferret sẽ bật ở bước sau (giữ được Keychain, mật khẩu Wi-Fi, Sức khoẻ)'),
            blocking=False,
        )
    )

    fm = await find_my_on(lockdown)
    checks.append(
        Check(
            "Find My",
            None if fm is None else not fm,
            tr('đang bật: sẽ được tắt khi bạn xoá máy trong Cài đặt (iOS hỏi mật khẩu Apple ID)') if fm else tr('đang tắt'),
            blocking=False,
        )
    )

    try:
        bat = await lockdown.get_value("com.apple.mobile.battery", None)
        level, charging = int(bat.get("BatteryCurrentCapacity", 0)), bool(bat.get("BatteryIsCharging"))
        checks.append(Check("Pin", level >= 50 or charging, tr('{0}%{1} (nên ≥ 50% hoặc đang sạc)').format(level, tr(' · đang sạc') if charging else ''), blocking=False))
    except Exception:
        pass

    try:
        info = await lockdown.get_value("com.apple.mobile.backup", None)
        if info.get("CloudBackupEnabled") and info.get("LastCloudBackupDate"):
            when = APPLE_EPOCH + timedelta(seconds=float(info["LastCloudBackupDate"]))
            checks.append(Check(tr('Lưới an toàn thứ hai: iCloud Backup'), None, tr('bản gần nhất {0:%d/%m/%Y %H:%M}').format(when.astimezone()), blocking=False))
    except Exception:
        pass
    return checks


# ---------- mã hoá ----------
async def enable_encryption(password: str, udid: str | None = None) -> None:
    """Bật mã hoá backup. iPhone sẽ hỏi mật mã màn hình để xác nhận."""
    from pymobiledevice3.services.mobilebackup2 import Mobilebackup2Service

    lockdown = await _connect(udid)
    BACKUP_ROOT.mkdir(parents=True, exist_ok=True)
    async with Mobilebackup2Service(lockdown) as mb:
        await mb.change_password(backup_directory=BACKUP_ROOT, new=password)
    if not await will_encrypt(await _connect(udid)):
        raise RuntimeError(tr('iPhone chưa xác nhận bật mã hoá. Nhập mật mã trên iPhone khi được hỏi rồi thử lại.'))


# ---------- backup ----------
async def run_backup(udid: str, progress: Callable[[float], None]) -> Path:
    from pymobiledevice3.services.mobilebackup2 import Mobilebackup2Service

    lockdown = await _connect(udid)
    if not await will_encrypt(lockdown):
        raise RuntimeError(tr('Backup chưa bật mã hoá. Làm bước mã hoá trước.'))
    BACKUP_ROOT.mkdir(parents=True, exist_ok=True)
    target = BACKUP_ROOT / udid
    if target.exists():  # không bao giờ ghi đè backup cũ
        target.rename(BACKUP_ROOT / f"{udid}-cu-{datetime.now():%Y%m%d-%H%M%S}")
    async with Mobilebackup2Service(lockdown) as mb:
        await mb.backup(full=True, backup_directory=BACKUP_ROOT, progress_callback=progress)
    return target


def _plist(p: Path) -> dict:
    with p.open("rb") as f:
        return plistlib.load(f)


def _du(p: Path) -> tuple[int, int]:
    total = count = 0
    for f in p.rglob("*"):
        if f.is_file():
            total += f.stat().st_size
            count += 1
    return total, count


def verify(backup_dir: Path, udid: str, phone: IPhoneSnapshot | None = None) -> list[Check]:
    checks: list[Check] = []
    files = ["Info.plist", "Manifest.plist", "Manifest.db", "Status.plist"]
    missing = [f for f in files if not (backup_dir / f).exists()]
    checks.append(Check(tr('Đủ 4 file lõi của backup'), not missing, tr('đủ') if not missing else tr('thiếu {0}').format(', '.join(missing))))
    if missing:
        return checks
    try:
        status, manifest, info = _plist(backup_dir / "Status.plist"), _plist(backup_dir / "Manifest.plist"), _plist(backup_dir / "Info.plist")
    except Exception as e:
        checks.append(Check(tr('Đọc được plist'), False, str(e)))
        return checks
    checks.append(Check(tr('Backup đã hoàn tất'), status.get("SnapshotState") == "finished", f"SnapshotState = {status.get('SnapshotState')}"))
    checks.append(Check(tr('Là backup đầy đủ'), bool(status.get("IsFullBackup")), f"IsFullBackup = {status.get('IsFullBackup')}"))
    checks.append(Check(tr('Backup được mã hoá'), bool(manifest.get("IsEncrypted")), f"IsEncrypted = {manifest.get('IsEncrypted')}"))
    ident = str(info.get("Target Identifier") or info.get("Unique Identifier") or "")
    checks.append(Check(tr('Đúng iPhone này'), ident.lower() == udid.lower(), f"{ident or '?'}"))
    size, count = _du(backup_dir)
    expect = estimated_backup_size(phone) * 0.3 if phone else 1e9
    checks.append(Check(tr('Dung lượng backup hợp lý'), size >= min(expect, 1e9) and count >= 500, f"{size / 1e9:.1f} GB · {count} file"))
    return checks


async def clone(backup_dir: Path) -> Path:
    """Nhân bản APFS (cp -c): tức thì, không tốn thêm chỗ cho tới khi một bản thay đổi."""
    dst = backup_dir.parent / f"{backup_dir.name}-truoc-khi-xoa-{datetime.now():%Y%m%d-%H%M%S}"
    proc = await asyncio.create_subprocess_exec("cp", "-c", "-R", str(backup_dir), str(dst), stderr=asyncio.subprocess.PIPE)
    _, err = await proc.communicate()
    if proc.returncode != 0:
        raise RuntimeError(tr('Không nhân bản được backup: {0}').format(err.decode(errors='replace')[:200]))
    return dst


# ---------- khôi phục ----------
async def restore(udid: str, password: str, progress: Callable[[float], None]) -> None:
    from pymobiledevice3.lockdown import create_using_usbmux
    from pymobiledevice3.services.mobilebackup2 import Mobilebackup2Service

    # Sau khi xoá máy, Mac phải được tin cậy lại: autopair=True để iPhone hiện hộp "Tin cậy".
    lockdown = await create_using_usbmux(serial=udid, autopair=True)
    if await find_my_on(lockdown):
        raise RuntimeError(tr('Find My vẫn đang bật trên iPhone. Tắt Find My rồi thử lại.'))
    async with Mobilebackup2Service(lockdown) as mb:
        await mb.restore(
            backup_directory=BACKUP_ROOT,
            system=True,
            reboot=True,
            copy=False,  # đã có bản nhân bản APFS
            settings=True,
            remove=False,
            password=password,
            source=udid,
            progress_callback=progress,
        )


def record(phone: IPhoneSnapshot) -> dict:
    return {"taken_at": phone.taken_at.isoformat(timespec="seconds"), **phone.to_record()}


__all__ = ["Check", "STEPS", "asdict"]
