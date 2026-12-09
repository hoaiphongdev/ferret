"""ferret: check and clean iPhone storage from the terminal / đo & dọn dung lượng iPhone trong terminal."""

from __future__ import annotations

import argparse
import asyncio
import os
import subprocess
import sys

from . import __version__, config, i18n
from .i18n import tr


def _status(udid: str | None) -> int:
    from rich.console import Console
    from rich.text import Text

    from . import iphone
    from .units import human, pct
    from .widgets import legend, stacked_bar

    con = Console()
    width = min(70, con.width - 4)
    try:
        p = asyncio.run(iphone.snapshot(udid, with_apps=False, with_crash=False))
        cached = iphone.load_cached_apps(p.udid)
        if cached:
            p.apps, p.apps_state = cached, "cached"
        con.print(Text(f"\n📱 {p.name} · {p.model} · iOS {p.ios}", style="bold"))
        con.print("   " + tr("{0} / {1} đã dùng ({2:.0f}%) · trống {3} · purgeable ~{4}").format(human(p.used), human(p.total), pct(p.used, p.total), human(p.free), human(p.purgeable)))
        con.print(stacked_bar(p.segments(), p.total, width, rows=1))
        con.print(legend(p.segments(), p.total))
    except iphone.IPhoneUnavailable as e:
        con.print(f"\n📱 [yellow]{e}[/]")
    con.print()
    return 0


def _update(force: bool) -> int:
    from . import update

    print(tr("ferret {0} · đang kiểm tra bản mới trên GitHub…").format(__version__))
    if not update.installed_by_uv():
        print(tr("Bản này không được cài bằng trình cài đặt nên không tự cập nhật được. Cài lại bằng:"))
        print(f"  {update.INSTALL}")
        return 1
    latest = update.latest_version()
    if latest and not force and update._v(latest) <= update._v(__version__):
        print(tr("Đang dùng bản mới nhất ({0}).").format(__version__))
        return 0
    if latest is None:
        print(tr("Không đọc được phiên bản trên GitHub, vẫn thử cập nhật…"))
    code = subprocess.call(update.uv_install_cmd())
    if code == 0:
        config.save(update_checked=None, update_latest=None)
        print(tr("Đã cập nhật ferret {0} → {1}.").format(__version__, latest or "main"))
    return code


def _uninstall() -> int:
    from . import update

    if not update.installed_by_uv():
        print(tr("Bản này không được cài bằng trình cài đặt. Gỡ bằng cách xoá thư mục mã nguồn."))
        return 1
    ans = input(tr("Gỡ ferret khỏi máy này? Dữ liệu (lịch sử, backup, crash log) vẫn được giữ ở {0}. [y/N] ").format(config.DATA_DIR))
    if ans.strip().lower() not in ("y", "yes", "c", "có", "co"):
        print(tr("Đã huỷ."))
        return 0
    code = subprocess.call(update.uv_uninstall_cmd())
    if code == 0:
        print(tr("Đã gỡ ferret. Xoá luôn dữ liệu nếu muốn: rm -rf \"{0}\"").format(config.DATA_DIR))
    return code


def _choose_lang(current: str | None, first_run: bool) -> str | None:
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        return None
    from .langpick import pick

    chosen = pick(current, first_run)
    if chosen:
        config.save(lang=chosen)
    return chosen


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    forced = None
    if "--lang" in argv and argv.index("--lang") + 1 < len(argv):
        forced = argv[argv.index("--lang") + 1]
    saved = config.saved_lang()
    i18n.set_lang(forced or saved or "vi")

    ap = argparse.ArgumentParser(prog="ferret", description=tr("Đo & dọn dung lượng iPhone trong terminal."))
    ap.add_argument("command", nargs="?", choices=["status", "update", "lang", "uninstall", "version"],
                    help=tr("status: in nhanh dung lượng · update: cập nhật · lang: đổi ngôn ngữ · uninstall: gỡ · version"))
    ap.add_argument("value", nargs="?", help=tr("với lang: vi hoặc en"))
    ap.add_argument("--apply", action="store_true", help=tr("cho phép dọn thật (mặc định chỉ dry-run)"))
    ap.add_argument("--demo", action="store_true", help=tr("dùng dữ liệu iPhone giả lập"))
    ap.add_argument("--udid", help=tr("chọn iPhone theo UDID khi cắm nhiều máy"))
    ap.add_argument("--lang", choices=list(i18n.LANGS), help=tr("ngôn ngữ cho lần chạy này"))
    ap.add_argument("--force", action="store_true", help=tr("với update: cài lại kể cả khi đã mới nhất"))
    ap.add_argument("-V", "--version", action="version", version=f"ferret {__version__}")
    args = ap.parse_args(argv)

    if args.command == "version":
        print(f"ferret {__version__}")
        return 0
    if args.command == "update":
        return _update(args.force)
    if args.command == "uninstall":
        return _uninstall()
    if args.command == "lang":
        if args.value in i18n.LANGS:
            config.save(lang=args.value)
            i18n.set_lang(args.value)
        elif args.value:
            ap.error(tr("ngôn ngữ phải là vi hoặc en"))
        else:
            chosen = _choose_lang(saved, first_run=False)
            if chosen:
                i18n.set_lang(chosen)
        print(tr("Ngôn ngữ: {0}").format(i18n.LANGS[i18n.lang()]))
        return 0

    if not forced and not saved:
        chosen = _choose_lang(None, first_run=True)
        i18n.set_lang(chosen or "vi")

    if args.command == "status":
        return _status(args.udid)

    from .app import Ferret

    result = Ferret(apply_mode=args.apply, demo=args.demo, udid=args.udid).run()
    if result in ("relaunch", "relaunch-apply"):
        rest = [a for i, a in enumerate(argv) if a != "--lang" and (i == 0 or argv[i - 1] != "--lang")]
        if result == "relaunch-apply" and "--apply" not in rest:
            rest.append("--apply")
        os.execv(sys.executable, [sys.executable, "-m", "ferret", *rest])
    return 0


if __name__ == "__main__":
    sys.exit(main())
