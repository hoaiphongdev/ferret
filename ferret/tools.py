"""Màn hình của các công cụ mạnh tay: ép dọn cache và làm mới iPhone (backup → xoá → khôi phục)."""

from __future__ import annotations

from .i18n import tr

import asyncio
from pathlib import Path

from rich.style import Style
from rich.text import Text
from textual import on, work
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen, Screen
from textual.widgets import Button, Footer, Input, ProgressBar, Static

from . import backup, device, history, iphone, purge
from .iphone import IPhoneSnapshot
from .units import human, pct
from .widgets import gradient_text

MUTED, TEXT, OK, WARN, BAD = "#565f89", "#c0caf5", "#9ece6a", "#e0af68", "#f7768e"


def _check_line(c: backup.Check) -> Text:
    t = Text()
    if c.ok is True:
        t.append("  ✓ ", Style(color=OK, bold=True))
    elif c.ok is False:
        t.append("  ✗ " if c.blocking else "  ! ", Style(color=BAD if c.blocking else WARN, bold=True))
    else:
        t.append("  · ", Style(color=MUTED))
    t.append(f"{c.name}: ", Style(color=TEXT))
    t.append(c.detail, Style(color=MUTED))
    return t


# ============================================================ ép dọn cache
class PurgeScreen(ModalScreen[purge.PurgeResult | None]):
    """Tiến trình ghi file mồi, có nút Dừng. Trả về PurgeResult (hoặc None nếu lỗi)."""

    BINDINGS = [("escape", "stop", tr('Dừng'))]

    def __init__(self, udid: str | None) -> None:
        super().__init__()
        self.udid = udid
        self.cancel = asyncio.Event()

    def compose(self) -> ComposeResult:
        with Vertical(id="purge-box"):
            head = Text()
            head.append(tr(' ÉP DỌN CACHE '), Style(bgcolor=WARN, color="#1a1b26", bold=True))
            head.append(tr('  chưa chắc hiệu quả · file mồi luôn được xoá khi xong hoặc khi dừng'), Style(color=MUTED))
            yield Static(head)
            yield ProgressBar(id="purge-bar", show_eta=False)
            yield Static(id="purge-stats")
            with Horizontal(classes="actions"):
                yield Button(tr('Dừng (Esc)'), id="stop", variant="warning")

    def on_mount(self) -> None:
        self.run()

    def _update(self, p: purge.PurgeProgress) -> None:
        bar = self.query_one("#purge-bar", ProgressBar)
        bar.update(total=max(p.target, 1), progress=min(p.written, p.target))
        eta = (p.target - p.written) / p.speed if p.speed else 0
        t = Text()
        t.append(f"\n{p.message}\n\n", Style(color=TEXT, bold=True))
        t.append(tr('Đã ghi      {0} / {1}\n').format(human(p.written), human(p.target)), Style(color=TEXT))
        t.append(tr('Còn trống   {0}\n').format(human(p.state.free)), Style(color=OK))
        t.append(f"Purgeable   {human(p.state.purgeable)}\n", Style(color=WARN))
        if p.speed:
            t.append(tr('Tốc độ      {0:.0f} MB/s · còn khoảng {1:.0f} phút\n').format(p.speed / 1e6, eta / 60), Style(color=MUTED))
        self.query_one("#purge-stats", Static).update(t)

    @work(exclusive=True)
    async def run(self) -> None:
        try:
            result = await purge.pressure_purge(self.udid, self._update, self.cancel)
        except Exception as e:
            self.app.notify(tr('Ép dọn cache lỗi: {0}').format(e), severity="error", timeout=10)
            self.dismiss(None)
            return
        self.dismiss(result)

    def action_stop(self) -> None:
        self.cancel.set()
        self.query_one("#stop", Button).label = tr('Đang dừng và xoá file mồi…')
        self.query_one("#stop", Button).disabled = True

    @on(Button.Pressed, "#stop")
    def _stop(self) -> None:
        self.action_stop()


# ============================================================ khởi động lại
class RestartScreen(ModalScreen[IPhoneSnapshot | None]):
    def __init__(self, udid: str | None) -> None:
        super().__init__()
        self.udid = udid

    def compose(self) -> ComposeResult:
        with Vertical(id="purge-box"):
            head = Text()
            head.append(tr(' KHỞI ĐỘNG LẠI '), Style(bgcolor="#7aa2f7", color="#1a1b26", bold=True))
            yield Static(head)
            yield Static(id="restart-status")

    def on_mount(self) -> None:
        self.run()

    def _status(self, msg: str) -> None:
        self.query_one("#restart-status", Static).update(Text(f"\n{msg}", style=Style(color=TEXT, bold=True)))

    @work(exclusive=True)
    async def run(self) -> None:
        try:
            self._status(tr('Đang gửi lệnh khởi động lại…'))
            await device.restart(self.udid)
            snap = await device.wait_until_back(self.udid, self._status)
        except Exception as e:
            self.app.notify(tr('Khởi động lại lỗi: {0}').format(e), severity="error", timeout=10)
            self.dismiss(None)
            return
        self.dismiss(snap)


# ============================================================ làm mới iPhone
STEP_TITLES = [tr('Kiểm tra'), tr('Mã hoá'), "Backup", tr('Xác minh'), tr('Xoá máy'), tr('Khôi phục'), tr('Đo lại')]


class RefreshScreen(Screen[None]):
    """Trình hướng dẫn 7 bước. Mọi bước làm thay đổi máy chỉ bật ở chế độ --apply."""

    BINDINGS = [("escape", "app.pop_screen", tr('Quay lại'))]

    def __init__(self, phone: IPhoneSnapshot | None, udid: str | None, apply_mode: bool) -> None:
        super().__init__()
        self.phone = phone
        self.udid = udid or (phone.udid if phone else backup.load_state().get("udid", ""))
        self.apply_mode = apply_mode
        self.state = backup.load_state()
        if self.state.get("udid") not in (None, self.udid):
            self.state = {}
        self.step = self._resume_step()

    def _resume_step(self) -> int:
        s = self.state
        if s.get("done"):
            return 6
        if s.get("restored"):
            return 6
        if s.get("verified"):
            return 4
        if s.get("backup_dir"):
            return 3
        return 0

    # ---------- layout ----------
    def compose(self) -> ComposeResult:
        yield Static(id="stepper")
        with VerticalScroll(id="refresh-body"):
            yield Static(id="intro")
            with Vertical(classes="step", id="s0"):
                yield Static(id="pf-checks")
            with Vertical(classes="step", id="s1"):
                yield Static(id="enc-text")
                yield Input(placeholder=tr('Mật khẩu backup mới (ít nhất 6 ký tự)'), password=True, id="pw1")
                yield Input(placeholder=tr('Nhập lại mật khẩu'), password=True, id="pw2")
                yield Button(tr('Bật mã hoá backup'), id="btn-enc", variant="primary")
            with Vertical(classes="step", id="s2"):
                yield Static(id="bk-text")
                yield ProgressBar(id="bk-bar", show_eta=False)
                yield Button(tr('Bắt đầu backup'), id="btn-bk", variant="primary")
            with Vertical(classes="step", id="s3"):
                yield Static(id="vf-checks")
                yield Button(tr('Xác minh & nhân bản backup'), id="btn-vf", variant="primary")
            with Vertical(classes="step", id="s4"):
                yield Static(id="er-text")
                yield Button(tr("Tôi đã xoá máy và chọn 'Từ máy Mac hoặc PC'"), id="btn-er", variant="error")
            with Vertical(classes="step", id="s5"):
                yield Static(id="rs-text")
                yield Input(placeholder=tr('Mật khẩu backup'), password=True, id="pw-restore")
                yield ProgressBar(id="rs-bar", show_eta=False)
                yield Button(tr('Khôi phục backup vào iPhone'), id="btn-rs", variant="primary")
            with Vertical(classes="step", id="s6"):
                yield Static(id="ms-text")
                yield Button(tr('Đo lại & so sánh'), id="btn-ms", variant="success")
        yield Footer()

    def on_mount(self) -> None:
        for i, title in enumerate(STEP_TITLES):
            self.query_one(f"#s{i}").border_title = f"{i + 1}. {title}"
        intro = Text()
        intro.append_text(gradient_text(tr('Làm mới iPhone')))
        intro.append(tr('  backup → xoá máy → khôi phục: cách duy nhất chắc chắn xoá Dữ liệu hệ thống phình to.\n'), Style(color=MUTED))
        if not self.apply_mode:
            intro.append(tr('DRY-RUN: chỉ xem các bước và chạy kiểm tra. Mở lại bằng '), Style(color=WARN))
            intro.append("ferret --apply", Style(color="#7aa2f7", bold=True))
            intro.append(tr(' để thực hiện.'), Style(color=WARN))
        self.query_one("#intro", Static).update(intro)
        self.query_one("#bk-bar").display = False
        self.query_one("#rs-bar").display = False
        self._static_texts()
        self._sync()
        if self.phone and self.step == 0:
            self.run_preflight()

    def _static_texts(self) -> None:
        enc = Text()
        enc.append(tr('Chỉ backup MÃ HOÁ mới giữ Keychain, mật khẩu Wi-Fi, dữ liệu Sức khoẻ.\n'), Style(color=TEXT))
        enc.append(tr('Sau khi bấm, iPhone sẽ hỏi mật mã màn hình để xác nhận.\n'), Style(color=MUTED))
        enc.append(tr('NHỚ MẬT KHẨU NÀY: mất là không khôi phục được backup. Ferret không lưu nó.'), Style(color=BAD, bold=True))
        self.query_one("#enc-text", Static).update(enc)
        size = backup.estimated_backup_size(self.phone) if self.phone else 0
        bk = Text()
        bk.append(tr('Backup đầy đủ vào Mac, ước tính ~{0}. Có thể mất 20–60 phút. Giữ cáp cắm và iPhone mở khoá.\n').format(human(size)), Style(color=TEXT))
        bk.append(tr('Lưu tại: {0}. Backup cũ (nếu có) được đổi tên, không bị ghi đè.').format(backup.BACKUP_ROOT), Style(color=MUTED))
        self.query_one("#bk-text", Static).update(bk)
        er = Text()
        er.append(tr('Bước này BẠN làm trên iPhone (ferret không tự xoá máy):\n\n'), Style(color=TEXT, bold=True))
        for line in (
            tr('1. Cài đặt → Cài đặt chung → Chuyển hoặc đặt lại iPhone → Xoá tất cả nội dung và cài đặt.'),
            tr('2. Nhập mật mã và mật khẩu Apple ID khi được hỏi (để tắt Find My và Khoá kích hoạt).'),
            tr("3. Chờ máy khởi động lại, làm theo màn hình cài đặt tới 'Chuyển ứng dụng & dữ liệu'."),
            tr("4. Chọn 'Từ máy Mac hoặc PC', cắm cáp, bấm 'Tin cậy' trên iPhone."),
        ):
            er.append(f"   {line}\n", Style(color=TEXT))
        er.append(tr('\nChỉ làm khi bước 4 (Xác minh) đã xanh hết.'), Style(color=BAD, bold=True))
        self.query_one("#er-text", Static).update(er)
        rs = Text()
        rs.append(tr('Ferret đẩy backup trở lại iPhone, rồi iPhone tự khởi động lại và tải lại app từ App Store.\n'), Style(color=TEXT))
        rs.append(tr('Nhập mật khẩu backup đã đặt ở bước 2.'), Style(color=MUTED))
        self.query_one("#rs-text", Static).update(rs)
        ms = Text()
        before = self.state.get("before")
        if before:
            ms.append(tr('Trước khi làm mới: đã dùng {0}, ảnh/media/dữ liệu hệ thống {1}.\n').format(human(before['used']), human(before['other'])), Style(color=TEXT))
        ms.append(tr('Sau khi khôi phục xong và iPhone đã mở khoá, bấm để đo lại.'), Style(color=MUTED))
        self.query_one("#ms-text", Static).update(ms)

    def _sync(self) -> None:
        line = Text("  ")
        for i, title in enumerate(STEP_TITLES):
            if i < self.step:
                line.append(f" ✓ {title} ", Style(color="#1a1b26", bgcolor=OK, bold=True))
            elif i == self.step:
                line.append(f" ● {title} ", Style(color="#1a1b26", bgcolor="#7aa2f7", bold=True))
            else:
                line.append(f" {i + 1} {title} ", Style(color=MUTED))
            if i < len(STEP_TITLES) - 1:
                line.append(" ─ ", Style(color=MUTED))
        self.query_one("#stepper", Static).update(line)
        for i in range(len(STEP_TITLES)):
            sec = self.query_one(f"#s{i}")
            sec.set_class(i == self.step, "current")
            sec.set_class(i < self.step, "done")
        # Dry-run không khoá nút (nút khoá bấm vào im lặng): bấm sẽ hỏi bật --apply, xem _gate().
        self.query_one("#btn-enc", Button).disabled = self.step != 1
        self.query_one("#btn-bk", Button).disabled = self.step != 2
        self.query_one("#btn-vf", Button).disabled = not (self.step == 3)
        self.query_one("#btn-er", Button).disabled = not (self.step == 4 and self.state.get("verified"))
        self.query_one("#btn-rs", Button).disabled = self.step != 5
        self.query_one("#btn-ms", Button).disabled = self.step != 6
        try:
            self.query_one(f"#s{self.step}").scroll_visible()
        except Exception:
            pass

    def _go(self, step: int) -> None:
        self.step = step
        self._sync()

    # ---------- 1. kiểm tra ----------
    @work(exclusive=True, group="refresh")
    async def run_preflight(self) -> None:
        box = self.query_one("#pf-checks", Static)
        box.loading = True
        try:
            checks = await backup.preflight(self.phone, self.udid)
        except Exception as e:
            box.loading = False
            box.update(Text(tr('Lỗi kiểm tra: {0}').format(e), style=BAD))
            return
        box.loading = False
        t = Text()
        for c in checks:
            t.append_text(_check_line(c))
            t.append("\n")
        blocking = [c for c in checks if c.blocking and c.ok is False]
        enc = next((c for c in checks if c.name.startswith(tr('Backup đã bật mã hoá'))), None)
        if blocking:
            t.append(tr('\nCòn vấn đề cần xử lý trước khi tiếp tục.'), Style(color=BAD, bold=True))
        box.update(t)
        if self.step == 0 and not blocking:
            self._go(2 if enc and enc.ok else 1)

    # ---------- 2. mã hoá ----------
    def _gate(self, what: str) -> bool:
        """True nếu đang dry-run (đã hỏi bật --apply, không làm gì thêm)."""
        if self.apply_mode:
            return False
        self.app.offer_apply(what)
        return True

    @on(Button.Pressed, "#btn-enc")
    def _enc(self) -> None:
        if self._gate(tr('Bật mã hoá backup')):
            return
        p1, p2 = self.query_one("#pw1", Input).value, self.query_one("#pw2", Input).value
        if len(p1) < 6:
            self.app.notify(tr('Mật khẩu cần ít nhất 6 ký tự.'), severity="warning")
            return
        if p1 != p2:
            self.app.notify(tr('Hai lần nhập mật khẩu không khớp.'), severity="warning")
            return
        self.do_encrypt(p1)

    @work(exclusive=True, group="refresh")
    async def do_encrypt(self, password: str) -> None:
        self.query_one("#btn-enc", Button).disabled = True
        self.app.notify(tr('Mở khoá iPhone và nhập mật mã khi được hỏi.'), timeout=8)
        try:
            await backup.enable_encryption(password, self.udid)
        except Exception as e:
            self.app.notify(tr('Chưa bật được mã hoá: {0}').format(e), severity="error", timeout=10)
            self._sync()
            return
        for pid in ("#pw1", "#pw2"):
            self.query_one(pid, Input).value = ""
        self.app.notify(tr('Đã bật mã hoá backup.'), severity="information")
        self._go(2)

    # ---------- 3. backup ----------
    @on(Button.Pressed, "#btn-bk")
    def _bk(self) -> None:
        if self._gate(tr('Bắt đầu backup')):
            return
        self.do_backup()

    @work(exclusive=True, group="refresh")
    async def do_backup(self) -> None:
        bar = self.query_one("#bk-bar", ProgressBar)
        bar.display = True
        bar.update(total=100, progress=0)
        self.query_one("#btn-bk", Button).disabled = True
        self.state = backup.save_state(udid=self.udid, before=backup.record(self.phone), started=True)
        try:
            path = await backup.run_backup(self.udid, lambda pct_: bar.update(progress=float(pct_)))
        except Exception as e:
            self.app.notify(tr('Backup lỗi: {0}').format(e), severity="error", timeout=12)
            self._sync()
            return
        self.state = backup.save_state(backup_dir=str(path))
        self.app.notify(tr('Backup xong. Đang xác minh…'))
        self._go(3)
        self.do_verify()

    # ---------- 4. xác minh ----------
    @on(Button.Pressed, "#btn-vf")
    def _vf(self) -> None:
        self.do_verify()

    @work(exclusive=True, group="refresh")
    async def do_verify(self) -> None:
        box = self.query_one("#vf-checks", Static)
        path = Path(self.state.get("backup_dir") or backup.BACKUP_ROOT / self.udid)
        checks = await asyncio.to_thread(backup.verify, path, self.udid, self.phone)
        t = Text()
        for c in checks:
            t.append_text(_check_line(c))
            t.append("\n")
        ok = all(c.ok for c in checks)
        if ok:
            try:
                cl = await backup.clone(path)
                t.append_text(_check_line(backup.Check(tr('Nhân bản APFS'), True, str(cl))))
                self.state = backup.save_state(verified=True, clone=str(cl))
            except Exception as e:
                t.append_text(_check_line(backup.Check(tr('Nhân bản APFS'), False, str(e))))
                ok = False
        if not ok:
            t.append(tr('\n\nBackup CHƯA đạt. Đừng xoá máy. Chạy lại bước Backup.'), Style(color=BAD, bold=True))
        box.update(t)
        self._go(4 if ok else 2)

    # ---------- 5. xoá máy (người dùng làm) ----------
    @on(Button.Pressed, "#btn-er")
    def _er(self) -> None:
        if self._gate(tr('Tiếp tục làm mới iPhone')):
            return
        self.state = backup.save_state(erased_confirmed=True)
        self._go(5)

    # ---------- 6. khôi phục ----------
    @on(Button.Pressed, "#btn-rs")
    def _rs(self) -> None:
        if self._gate(tr('Khôi phục backup vào iPhone')):
            return
        pw = self.query_one("#pw-restore", Input).value
        if not pw:
            self.app.notify(tr('Nhập mật khẩu backup.'), severity="warning")
            return
        self.do_restore(pw)

    @work(exclusive=True, group="refresh")
    async def do_restore(self, password: str) -> None:
        bar = self.query_one("#rs-bar", ProgressBar)
        bar.display = True
        bar.update(total=100, progress=0)
        self.query_one("#btn-rs", Button).disabled = True
        self.app.notify(tr("Nếu iPhone hỏi 'Tin cậy máy tính này?', bấm Tin cậy."), timeout=10)
        try:
            await backup.restore(self.udid, password, lambda pct_: bar.update(progress=float(pct_)))
        except Exception as e:
            self.app.notify(tr('Khôi phục lỗi: {0}').format(e), severity="error", timeout=12)
            self._sync()
            return
        self.query_one("#pw-restore", Input).value = ""
        self.state = backup.save_state(restored=True)
        self.app.notify(tr('Đã khôi phục. iPhone đang khởi động lại.'))
        self._go(6)

    # ---------- 7. đo lại ----------
    @on(Button.Pressed, "#btn-ms")
    def _ms(self) -> None:
        self.do_measure()

    @work(exclusive=True, group="refresh")
    async def do_measure(self) -> None:
        box = self.query_one("#ms-text", Static)

        def status(msg: str) -> None:
            box.update(Text(msg, style=Style(color=TEXT, bold=True)))

        try:
            snap = await iphone.snapshot(self.udid, with_crash=False)
        except Exception:
            try:
                snap = await device.wait_until_back(self.udid, status, timeout=1800)
            except Exception as e:
                status(str(e))
                return
        before = self.state.get("before") or (self.phone or snap).to_record()
        history.append("refresh", snap.to_record(), freed=max(0, before["used"] - snap.used))
        self.state = backup.save_state(done=True, after=snap.to_record())
        t = Text()
        t.append_text(gradient_text(human(max(0, before["used"] - snap.used))))
        t.append(tr(' giải phóng\n\n'), Style(color=MUTED))
        for label, k in ((tr('Đã dùng'), "used"), (tr('Ảnh, media & dữ liệu hệ thống'), "other"), (tr('Trống'), "free")):
            b, a = before[k], snap.to_record()[k]
            t.append(f"{label:<32}", Style(color=TEXT))
            t.append(f"{human(b):>9} → {human(a):>9}", Style(color=TEXT, bold=True))
            t.append(f"   ({human(a - b, signed=True)}, {pct(abs(a - b), b):.1f}%)\n", Style(color=MUTED))
        box.update(t)
        self.app.post_message(RefreshDone(snap))


from textual.message import Message  # noqa: E402


class RefreshDone(Message):
    def __init__(self, snap: IPhoneSnapshot) -> None:
        super().__init__()
        self.snap = snap
