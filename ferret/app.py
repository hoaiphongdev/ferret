"""Giao diện Textual của ferret: chỉ iPhone."""

from __future__ import annotations

from .i18n import tr

import asyncio
import os
from datetime import datetime

from rich.style import Style
from rich.text import Text
from textual import on, work
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import (
    Button,
    DataTable,
    Footer,
    ProgressBar,
    SelectionList,
    Sparkline,
    Static,
    TabbedContent,
    TabPane,
)
from textual.widgets.selection_list import Selection

from . import apps as appreset
from . import backup, config, history, i18n, iphone, purge
from . import __version__
from .iphone import IPhoneSnapshot, IPhoneUnavailable
from .screens import ConfirmScreen, DeviceDelta, ResultScreen, RunResult
from .tools import PurgeScreen, RefreshDone, RefreshScreen, RestartScreen
from .targets import RISK_CAREFUL, RISK_MED, RISK_SAFE, Target
from .units import human, pct
from .widgets import StorageCard, gradient_at, gradient_text, logo

RISK_COLOR = {RISK_SAFE: "#9ece6a", RISK_MED: "#e0af68", RISK_CAREFUL: "#f7768e"}
MUTED, TEXT, ACCENT, WARN = "#565f89", "#c0caf5", "#7aa2f7", "#e0af68"

GUIDE_STEPS: list[tuple[str, str]] = [
    (
        tr('Khởi động lại iPhone'),
        tr('Giữ nút nguồn + nút giảm âm lượng → trượt để tắt, rồi bật lại.\n\nKhởi động lại khiến iOS dọn file tạm và cache log. Thường là bước rẻ nhất, nên làm trước.'),
    ),
    (
        tr('Xoá dữ liệu trang web của Safari'),
        tr('Cài đặt → Ứng dụng → Safari → Xoá lịch sử và dữ liệu trang web.\n\nCache Safari được iOS tính vào Dữ liệu hệ thống.'),
    ),
    (
        tr('Giới hạn thời gian lưu tin nhắn'),
        tr("Cài đặt → Ứng dụng → Tin nhắn → Lưu tin nhắn → 1 năm hoặc 30 ngày.\n\nRồi vào Cài đặt chung → Dung lượng iPhone → Tin nhắn → xem lại 'Tệp đính kèm lớn'."),
    ),
    (
        tr('Xoá bản cập nhật iOS đã tải'),
        tr("Cài đặt chung → Dung lượng iPhone → tìm mục 'iOS 26.x' → Xoá bản cập nhật.\n\nBản cập nhật đã tải nhưng chưa cài có thể chiếm 5–10 GB."),
    ),
    (
        tr("Xoá vĩnh viễn ảnh trong 'Đã xoá gần đây'"),
        tr('Ảnh → Album → Đã xoá gần đây → Chọn → Xoá tất cả.\n\nẢnh đã xoá vẫn giữ chỗ 30 ngày.'),
    ),
    (
        tr('Xoá & cài lại app có nhiều dữ liệu'),
        tr("Xem tab 'Ứng dụng', cột 'Dữ liệu'. Với app nặng nhưng dữ liệu nằm trên mạng (YouTube, TikTok, Shopee…): xoá app rồi cài lại.\n\nLưu ý: 'Gỡ bỏ ứng dụng' (Offload) KHÔNG xoá dữ liệu. Phải 'Xoá ứng dụng'. Với Zalo/WeChat hãy sao lưu tin nhắn trước."),
    ),
    (
        tr('Cách chắc ăn cuối cùng: backup → xoá máy → khôi phục'),
        tr('Backup mã hoá bằng Finder → Cài đặt chung → Chuyển hoặc đặt lại iPhone → Xoá tất cả nội dung → khôi phục từ backup.\n\nĐây là cách duy nhất chắc chắn đưa Dữ liệu hệ thống về mức bình thường. Ferret làm sẵn các bước có kiểm tra an toàn: tab Công cụ hoặc phím w.'),
    ),
]


class Banner(Horizontal):
    def compose(self) -> ComposeResult:
        yield Static(logo(), id="logo")
        yield Static(id="banner-info")


class Ferret(App):
    CSS_PATH = "app.tcss"
    TITLE = "ferret"
    BINDINGS = [
        ("r", "rescan", tr('Quét lại')),
        ("d", "dry_run", "Dry-run"),
        ("a", "apply", tr('Dọn thật')),
        ("m", "remeasure", tr('Đo lại')),
        ("w", "refresh_wizard", tr('Làm mới máy')),
        ("l", "language", tr('Ngôn ngữ')),
        ("q", "quit", tr('Thoát')),
    ]

    def __init__(self, apply_mode: bool = False, demo: bool = False, udid: str | None = None) -> None:
        super().__init__()
        self.apply_mode = apply_mode and not demo
        self.demo = demo
        self.udid = udid
        self.phone: IPhoneSnapshot | None = None
        self.phone_error: str | None = None
        self.baseline: IPhoneSnapshot | None = None
        self.last_measure: IPhoneSnapshot | None = None
        self.busy = False
        self.apps_loading = False
        self._apps_again = False

    # ---------- layout ----------
    def compose(self) -> ComposeResult:
        yield Banner(id="banner")
        with TabbedContent(id="tabs"):
            with TabPane(tr('Tổng quan'), id="overview"):
                with VerticalScroll():
                    with Horizontal(id="cards"):
                        yield StorageCard("📱 iPhone", id="phone-card")
                        yield Static(id="top-apps")
                    yield Static(id="insights")
            with TabPane(tr('Ứng dụng'), id="apps"):
                yield DataTable(id="apps-table", zebra_stripes=True, cursor_type="row")
            with TabPane(tr('Dọn dẹp'), id="clean"):
                with Horizontal():
                    yield SelectionList[str](id="targets")
                    with Vertical(id="clean-side"):
                        yield Static(id="target-detail")
                        yield Static(id="clean-summary")
                        yield ProgressBar(id="progress", show_eta=False)
                        with Horizontal(id="clean-actions"):
                            yield Button("Dry-run (d)", id="btn-dry", variant="success")
                            yield Button(tr('Dọn thật (a)'), id="btn-apply", variant="error")
            with TabPane(tr('Công cụ'), id="tools"):
                with VerticalScroll():
                    yield Static(id="tools-mode")
                    with Vertical(classes="tool", id="tool-restart"):
                        yield Static(id="tool-restart-text")
                        yield Button(tr('Khởi động lại & đo lại'), id="btn-restart", variant="primary")
                    with Vertical(classes="tool", id="tool-purge"):
                        yield Static(id="tool-purge-text")
                        yield Button(tr('Bắt đầu ép dọn cache'), id="btn-purge", variant="warning")
                    with Vertical(classes="tool", id="tool-refresh"):
                        yield Static(id="tool-refresh-text")
                        yield Button(tr('Mở trình làm mới iPhone (w)'), id="btn-refresh", variant="error")
            with TabPane(tr('Làm trên iPhone'), id="guide"):
                with Horizontal():
                    yield SelectionList[int](id="guide-steps")
                    with Vertical(id="guide-side"):
                        yield Static(id="guide-detail")
                        yield Button(tr('📏 Đo lại (m)'), id="btn-measure", variant="primary")
                        yield Static(id="guide-delta")
            with TabPane(tr('Lịch sử'), id="history"):
                with Vertical():
                    yield Static(id="history-caption")
                    yield Sparkline([], id="history-spark", min_color="#7aa2f7", max_color="#f7768e")
                    yield DataTable(id="history-table", zebra_stripes=True, cursor_type="row")
        yield Footer()

    def on_mount(self) -> None:
        self.theme = "tokyo-night"
        self._render_banner()
        apps = self.query_one("#apps-table", DataTable)
        for label, key in (("#", "rank"), (tr('Ứng dụng'), "name"), (tr('Loại'), "kind"), ("App", "app"), (tr('Dữ liệu'), "data"), (tr('Tổng'), "total"), ("", "bar")):
            apps.add_column(label, key=key)
        hist = self.query_one("#history-table", DataTable)
        for col in (tr('Thời điểm'), tr('Loại'), tr('Đã dùng'), tr('Trống'), tr('Ảnh, media & dữ liệu HT'), tr('Giải phóng')):
            hist.add_column(col)
        steps = self.query_one("#guide-steps", SelectionList)
        steps.border_title = tr('Đánh dấu bước đã làm')
        for i, (title, _) in enumerate(GUIDE_STEPS):
            steps.add_option(Selection(Text(f"{i + 1}. {title}"), i))
        self.query_one("#targets", SelectionList).border_title = tr('Chọn mục cần dọn (Space)')
        self.query_one("#guide-detail", Static).update(self._guide_text(0))
        self.query_one("#progress", ProgressBar).display = False
        self._render_history()
        self.action_rescan()
        if not self.demo and not os.environ.get("FERRET_NO_UPDATE_CHECK"):
            self.check_update()

    @work(exclusive=True, group="update", thread=True)
    def check_update(self) -> None:
        from . import update

        v = update.newer_available()
        if v:
            self.call_from_thread(self.notify, tr('Có bản ferret {0} mới. Thoát rồi chạy: ferret update').format(v), title=tr('Cập nhật'), timeout=12)

    # ---------- language ----------
    def action_language(self) -> None:
        from .langpick import LangScreen

        def chosen(code: str | None) -> None:
            if code and code != i18n.lang():
                config.save(lang=code)
                self.exit("relaunch")

        self.push_screen(LangScreen(i18n.lang()), chosen)

    # ---------- banner ----------
    def _render_banner(self) -> None:
        t = Text()
        if self.demo:
            t.append(" DEMO ", Style(bgcolor="#e0af68", color="#1a1b26", bold=True))
            t.append(" ")
        if self.apply_mode:
            t.append(" APPLY ", Style(bgcolor="#f7768e", color="#1a1b26", bold=True))
            t.append(tr('  dọn thật, có hỏi xác nhận'), Style(color=MUTED))
        else:
            t.append(" DRY-RUN ", Style(bgcolor="#9ece6a", color="#1a1b26", bold=True))
            t.append(tr('  chỉ xem, không xoá gì'), Style(color=MUTED))
        t.append(f"  v{__version__}", Style(color=MUTED))
        t.append("\n")
        if self.phone:
            t.append(f"📱 {self.phone.name}", Style(color=TEXT, bold=True))
            t.append(f"  {self.phone.model} · iOS {self.phone.ios}", Style(color=MUTED))
            if self.apps_loading:
                t.append(tr('  · đang tính dung lượng app…'), Style(color=WARN))
        elif self.phone_error:
            t.append("📱 ", Style(color=TEXT))
            t.append(self.phone_error, Style(color="#e0af68"))
        else:
            t.append(tr('📱 đang tìm iPhone…'), Style(color=MUTED))
        self.query_one("#banner-info", Static).update(t)

    # ---------- scan ----------
    def action_rescan(self) -> None:
        if not self.busy:
            self.scan()

    @work(exclusive=True, group="scan")
    async def scan(self) -> None:
        self.busy = True
        self.query_one("#phone-card").loading = True
        try:
            if self.demo:
                await asyncio.sleep(0.4)
                snap = iphone.demo_snapshot()
            else:
                snap = await iphone.snapshot(self.udid, with_apps=False)
                cached = iphone.load_cached_apps(snap.udid)
                if cached:
                    snap.apps, snap.apps_state = cached, "cached"
            self.phone, self.phone_error = snap, None
            self.baseline = self.baseline or snap
            if not self.demo:
                try:
                    if await purge.remove_leftover(self.udid):
                        self.notify(tr('Đã xoá file mồi còn sót từ lần ép dọn cache trước.'), timeout=6)
                except Exception:
                    pass
            self.last_measure = snap
        except IPhoneUnavailable as e:
            self.phone, self.phone_error = None, str(e)
        except Exception as e:
            self.phone, self.phone_error = None, tr('Lỗi đọc iPhone: {0!r}').format(e)[:160]
        finally:
            self.busy = False
        self._render_all()
        if self.phone and not self.demo:
            self.request_apps(record="scan")

    def adopt(self, snap: IPhoneSnapshot, refresh_apps: bool = True) -> IPhoneSnapshot:
        """Lần đo nhanh (không tính app): giữ danh sách app cũ rồi tính lại ở nền."""
        prev = self.phone or self.last_measure
        if snap.apps_state == "pending" and prev and prev.apps:
            snap.apps, snap.apps_state = prev.apps, "cached"
        if snap.crash.count == 0 and prev:
            snap.crash = prev.crash
        if refresh_apps and not self.demo:
            self.call_after_refresh(self.request_apps)
        return snap

    def request_apps(self, record: str | None = None) -> None:
        """Không huỷ lần tính đang chạy (iOS vẫn tính tiếp ở máy): đợi nó xong rồi tính lại."""
        if self.apps_loading:
            self._apps_again = True
            return
        self.apps_loading = True
        self.refresh_apps(record)

    @work(group="apps")
    async def refresh_apps(self, record: str | None = None) -> None:
        """Tính dung lượng từng app (~20 s) mà không chặn giao diện."""
        self.apps_loading = True
        self._render_banner()
        try:
            apps = await iphone.app_usage(self.udid)
        except Exception:
            apps = None
        finally:
            self.apps_loading = False
        if apps and self.phone:
            self.phone.apps, self.phone.apps_state = apps, "fresh"
            if record:
                history.append(record, self.phone.to_record())
        self._render_all()
        if self._apps_again:
            self._apps_again = False
            self.request_apps()

    def all_targets(self) -> list[Target]:
        if not self.phone:
            return []
        c = self.phone.crash
        return self._crash_targets(c) + appreset.candidates(self.phone.apps)

    def _crash_targets(self, c) -> list[Target]:
        return [
            Target(
                "iphone_crash",
                tr("Crash & analytics log ({0} file)").format(c.count),
                tr('Log lỗi và log phân tích iOS lưu trên máy, nằm trong Dữ liệu hệ thống. Ferret kéo về Mac lưu trữ rồi mới xoá trên iPhone.'),
                RISK_SAFE,
                c.bytes > 0,
                "iphone_crash",
                size=c.bytes,
                count=c.count,
            )
        ]

    # ---------- render ----------
    def _render_all(self) -> None:
        self._render_banner()
        self._render_card()
        self._render_top_apps()
        self._render_insights()
        self._render_apps()
        self._render_targets()
        self._render_history()
        self._render_tools()

    def _render_card(self) -> None:
        pc = self.query_one("#phone-card", StorageCard)
        if not self.phone:
            msg = Text()
            msg.append(tr('Chưa đọc được iPhone\n\n'), Style(color="#e0af68", bold=True))
            msg.append(self.phone_error or "", Style(color=TEXT))
            msg.append(tr('\n\nBấm r để quét lại.'), Style(color=MUTED))
            pc.show_message(msg)
            return
        p = self.phone
        head = Text()
        head.append(human(p.used), Style(color=TEXT, bold=True))
        head.append(tr(' / {0} đã dùng').format(human(p.total)), Style(color=MUTED))
        head.append(f"  ·  {pct(p.used, p.total):.0f}%", Style(color=gradient_at(p.used / p.total), bold=True))
        head.append(tr('     trống {0}').format(human(p.free)), Style(color="#9ece6a", bold=True))
        foot = Text()
        foot.append("♻  ", Style(color="#e0af68"))
        foot.append(tr('iOS báo thêm ~{0} purgeable').format(human(p.purgeable)), Style(color=TEXT))
        foot.append(tr(' (cache iOS tự xoá khi cần chỗ, đã nằm trong các phần trên)'), Style(color=MUTED))
        pc.show(head, p.segments(), p.total, foot)

    def on_resize(self) -> None:
        if self.phone:
            self.call_after_refresh(self._render_top_apps)
            self.call_after_refresh(self._render_targets)

    def _render_top_apps(self) -> None:
        box = self.query_one("#top-apps", Static)
        box.border_title = tr('Dữ liệu app lớn nhất')
        if not self.phone:
            box.update(Text(""))
            return
        if not self.phone.apps:
            box.update(Text(tr('Đang tính dung lượng từng app (~20 giây)…'), style=MUTED))
            return
        top = sorted(self.phone.apps, key=lambda a: a.data_bytes, reverse=True)[:8]
        biggest = top[0].data_bytes if top and top[0].data_bytes else 1
        inner = max(30, (box.size.width or 46) - 6)
        name_w = min(15, max(9, inner - 26))
        bar_w = max(6, min(14, inner - name_w - 10))
        t = Text()
        for a in top:
            t.append(f"{a.name[:name_w - 1]:<{name_w}}", Style(color=TEXT))
            n = max(1, round(a.data_bytes / biggest * (bar_w - 1)))
            for k in range(n):
                t.append("▇", Style(color=gradient_at(k / max(1, bar_w - 2))))
            t.append(" " * (bar_w + 1 - n))
            t.append(f"{human(a.data_bytes):>8}\n", Style(color="#bb9af7", bold=True))
        t.rstrip()
        box.update(t)

    def _render_insights(self) -> None:
        box = self.query_one("#insights", Static)
        box.border_title = tr('Nhận định')
        p = self.phone
        if not p:
            box.update(Text(tr('Cắm iPhone, mở khoá và bấm “Tin cậy” rồi nhấn r.'), style=MUTED))
            return
        t = Text()
        if p.apps_state == "pending":
            t.append(tr('Đang tính dung lượng từng app (~20 giây). Phần nhận định sẽ hiện khi xong.'), Style(color=MUTED))
            box.update(t)
            return
        t.append("● ", Style(color="#f7768e"))
        t.append(tr('Ảnh, media & dữ liệu hệ thống: '), Style(color=TEXT))
        t.append(human(p.other), Style(color="#f7768e", bold=True))
        t.append(tr('  ({0:.0f}% phần đã dùng). iOS không cho máy tính đọc chi tiết phần này.\n').format(pct(p.other, p.used)), Style(color=MUTED))
        t.append(tr("   So với Cài đặt → Cài đặt chung → Dung lượng iPhone để biết bao nhiêu là 'Dữ liệu hệ thống'.\n\n"), Style(color=MUTED))
        heavy = [a for a in sorted(p.apps, key=lambda a: a.data_bytes, reverse=True) if a.data_bytes >= 500e6][:5]
        if heavy:
            t.append("● ", Style(color="#bb9af7"))
            t.append(tr('App giữ nhiều dữ liệu nhất: '), Style(color=TEXT))
            t.append(", ".join(f"{a.name} {human(a.data_bytes)}" for a in heavy), Style(color="#bb9af7", bold=True))
            t.append(tr("\n   Xoá rồi cài lại app (không dùng 'Gỡ bỏ ứng dụng') sẽ xoá cache của nó.\n\n"), Style(color=MUTED))
        t.append("● ", Style(color="#e0af68"))
        t.append(tr("Crash/analytics log: {0} ({1} file)").format(human(p.crash.bytes), p.crash.count), Style(color=TEXT))
        t.append(tr('.  Dọn được ở tab Dọn dẹp.') if p.crash.bytes else ".", Style(color=MUTED))
        if self.baseline and self.baseline is not p:
            gained = p.free - self.baseline.free
            t.append("\n\n● ", Style(color="#9ece6a"))
            t.append(tr('Từ lúc mở ferret: dung lượng trống {0}').format(human(gained, signed=True)), Style(color=TEXT, bold=True))
        box.update(t)

    def _render_apps(self) -> None:
        table = self.query_one("#apps-table", DataTable)
        table.clear()
        if not self.phone:
            return
        apps = self.phone.apps
        top = max((a.total for a in apps), default=1) or 1
        for i, a in enumerate(apps, 1):
            n = max(1, round(a.total / top * 24)) if a.total else 0
            bar = Text()
            for k in range(n):
                bar.append("▇", Style(color=gradient_at(k / 23)))
            table.add_row(
                Text(str(i), style=MUTED),
                Text(a.name[:30], style=TEXT),
                Text(tr('hệ thống') if a.kind == "System" else "", style=MUTED),
                Text(human(a.app_bytes), justify="right", style=MUTED),
                Text(human(a.data_bytes), justify="right", style="bold #bb9af7" if a.data_bytes >= 1e9 else TEXT),
                Text(human(a.total), justify="right", style="bold"),
                bar,
            )
        table.border_title = tr('{0} app · tổng {1}').format(len(apps), human(self.phone.apps_total))

    def _target_prompt(self, t: Target) -> Text:
        txt = Text()
        live = t.available and t.size > 0
        width = (self.query_one("#targets").size.width or 72) - 10
        risk_w = max(len(r) for r in RISK_COLOR)
        title_w = max(16, min(48, width - 9 - 2 - risk_w))
        title = t.title if len(t.title) <= title_w else t.title[: title_w - 1] + "…"
        txt.append(f"{title:<{title_w}}", Style(color=TEXT if live else MUTED))
        size = human(t.size) if live else (tr('trống') if t.available else "—")
        txt.append(f"{size:>9}", Style(color="#9ece6a" if live else MUTED, bold=live))
        txt.append(f"  {t.risk}", Style(color=RISK_COLOR.get(t.risk, MUTED)))
        return txt

    def _render_targets(self) -> None:
        sl = self.query_one("#targets", SelectionList)
        keep = set(sl.selected) if sl.option_count else None
        sl.clear_options()
        for t in self.all_targets():
            on = (t.key in keep) if keep is not None else t.default_on
            live = t.available and t.size > 0
            sl.add_option(Selection(self._target_prompt(t), t.key, on and live, disabled=not live))
        if self.phone and self.phone.apps_state == "pending":
            sl.add_option(Selection(Text(tr('Đang tính dung lượng app để gợi ý app nên đặt lại…'), style=MUTED), "_pending", False, disabled=True))
        self._render_target_detail(0)
        self._render_clean_summary()

    def _render_target_detail(self, index: int) -> None:
        ts = self.all_targets()
        box = self.query_one("#target-detail", Static)
        box.border_title = tr('Chi tiết')
        if not ts:
            box.update(Text(tr('Chưa đọc được iPhone.'), style=MUTED))
            return
        t = ts[min(index, len(ts) - 1)]
        txt = Text()
        txt.append(f"{t.title}\n", Style(color=TEXT, bold=True))
        txt.append(f"{human(t.size)}", Style(color="#9ece6a", bold=True))
        txt.append(tr(' · mức {0}\n\n').format(t.risk), Style(color=RISK_COLOR.get(t.risk, MUTED)))
        txt.append(t.desc, Style(color=TEXT))
        if t.mode == "iphone_crash":
            txt.append(tr('\n\nLưu trữ tại: {0}').format(history.CRASH_ARCHIVE), Style(color=MUTED))
        elif t.mode == "uninstall":
            txt.append(tr('\n\nCách dọn: gỡ app từ Mac ({0}). Danh sách kèm link App Store để cài lại được lưu ở {1}').format(t.note, history.DATA_DIR), Style(color=MUTED))
        if t.note and t.mode != "uninstall":
            txt.append(f"\n⚠ {t.note}", Style(color="#e0af68"))
        box.update(txt)

    def _selected_targets(self) -> list[Target]:
        keys = set(self.query_one("#targets", SelectionList).selected)
        return [t for t in self.all_targets() if t.key in keys and t.available]

    def _render_clean_summary(self) -> None:
        sel = self._selected_targets()
        txt = Text()
        txt.append(tr('Đã chọn '), Style(color=MUTED))
        txt.append(tr('{0} mục · ').format(len(sel)), Style(color=TEXT))
        txt.append_text(gradient_text(human(sum(t.size for t in sel))))
        if not self.apply_mode:
            txt.append(tr('\nĐang ở chế độ DRY-RUN. Chạy '), Style(color=MUTED))
            txt.append("ferret --apply", Style(color=ACCENT, bold=True))
            txt.append(tr(' để dọn thật.'), Style(color=MUTED))
        self.query_one("#clean-summary", Static).update(txt)

    @on(SelectionList.SelectionHighlighted, "#targets")
    def _target_highlighted(self, event: SelectionList.SelectionHighlighted) -> None:
        self._render_target_detail(event.selection_index)

    @on(SelectionList.SelectedChanged, "#targets")
    def _targets_changed(self) -> None:
        self._render_clean_summary()

    # ---------- dry-run / apply ----------
    def action_dry_run(self) -> None:
        sel = self._selected_targets()
        if not sel or not self.phone:
            self.notify(tr('Chưa chọn mục nào ở tab Dọn dẹp.'), severity="warning")
            return
        freed = sum(t.size for t in sel)
        p = self.phone
        device = DeviceDelta(f"📱 {p.name}", p.total, p.used, p.used - freed, "#bb9af7")
        rows = [(t.title, t.size, tr('tính phần dữ liệu; cài lại app thì phần app quay về') if t.mode == "uninstall" else "") for t in sel]
        self.push_screen(ResultScreen(RunResult(True, [device], rows)))

    def offer_apply(self, what: str) -> None:
        """Đang dry-run: hỏi có mở lại ở chế độ --apply không (thay vì nút im lặng)."""
        if self.demo:
            self.notify(tr('Chế độ demo không thay đổi gì trên iPhone.'), severity="warning")
            return

        def go(ok: bool | None) -> None:
            if ok:
                self.exit("relaunch-apply")

        self.push_screen(ConfirmScreen([(what, 0, "")], kind="apply"), go)

    def action_apply(self) -> None:
        if not self.apply_mode:
            sel = self._selected_targets()
            if not sel:
                self.notify(tr('Chưa chọn mục nào ở tab Dọn dẹp.'), severity="warning")
                return
            self.offer_apply(tr('Dọn {0} mục đã chọn').format(len(sel)))
            return
        if self.busy:
            return
        sel = self._selected_targets()
        if not sel:
            self.notify(tr('Chưa chọn mục nào ở tab Dọn dẹp.'), severity="warning")
            return

        def go(ok: bool | None) -> None:
            if ok:
                self.run_clean(sel)

        self.push_screen(ConfirmScreen([(t.title, t.size, t.risk) for t in sel]), go)

    @work(exclusive=True, group="clean")
    async def run_clean(self, sel: list[Target]) -> None:
        self.busy = True
        bar = self.query_one("#progress", ProgressBar)
        bar.display = True
        bar.update(total=len(sel), progress=0)
        before = self.phone
        rows: list[tuple[str, int, str]] = []
        try:
            uninstall = [t for t in sel if t.mode == "uninstall"]
            for t in [t for t in sel if t.mode != "uninstall"]:
                self.notify(tr('Đang dọn: {0}').format(t.title), timeout=2)
                try:
                    if t.mode == "iphone_crash":
                        out = await iphone.clear_crash_logs(history.CRASH_ARCHIVE, self.udid)
                        rows.append((t.title, t.size, tr('lưu tại {0}').format(out)))
                except Exception as e:  # một mục lỗi không chặn các mục khác
                    rows.append((t.title, 0, tr('lỗi: {0}').format(e)[:120]))
                bar.advance(1)
            if uninstall and before:
                by_id = {a.bundle_id: a for a in before.apps}
                targets_apps = [by_id[t.note] for t in uninstall if t.note in by_id]
                self.notify(tr('Đang gỡ {0} app…').format(len(targets_apps)), timeout=3)
                try:
                    results, note = await appreset.uninstall(targets_apps, self.udid, history.DATA_DIR)
                    for r in results:
                        rows.append((tr('Xoá & cài lại {0}').format(r.app.name), r.app.total if r.ok else 0, tr('đã gỡ') if r.ok else r.note))
                    rows.append((tr('Danh sách cài lại'), 0, str(note)))
                except Exception as e:
                    rows.append((tr('Xoá & cài lại app'), 0, tr('lỗi: {0}').format(e)[:120]))
                bar.advance(len(uninstall))
            try:
                self.phone = self.adopt(await iphone.snapshot(self.udid, with_apps=False))
            except Exception:
                self.phone = before
        finally:
            bar.display = False
            self.busy = False
        devices = []
        if before and self.phone:
            devices.append(DeviceDelta(f"📱 {self.phone.name}", self.phone.total, before.used, self.phone.used, "#bb9af7"))
        if self.phone:
            history.append("clean", self.phone.to_record(), freed=sum(r[1] for r in rows), items=[r[0] for r in rows])
        self.last_measure = self.phone
        self._render_all()
        self.push_screen(ResultScreen(RunResult(False, devices, rows)))

    # ---------- tools ----------
    def _render_tools(self) -> None:
        self.query_one("#tool-restart").border_title = tr('Khởi động lại từ Mac')
        self.query_one("#tool-purge").border_title = tr('Ép iOS dọn cache  (chưa chắc hiệu quả)')
        self.query_one("#tool-refresh").border_title = tr('Làm mới iPhone: backup → xoá → khôi phục')
        p = self.phone
        t = Text()
        t.append(tr('Khởi động lại iPhone ngay từ Mac, chờ máy lên lại rồi tự đo và so sánh trước/sau.\n'), Style(color=TEXT))
        t.append(tr('An toàn. iOS dọn file tạm khi khởi động; thường giải phóng ít, nhưng là bước rẻ nhất. Sau khi máy lên, mở khoá để ferret đo.'), Style(color=MUTED))
        self.query_one("#tool-restart-text", Static).update(t)
        t = Text()
        t.append(tr('Ghi file mồi để iPhone gần hết chỗ, buộc iOS xoá cache purgeable, rồi luôn xoá file mồi (cả khi lỗi/dừng).\n'), Style(color=TEXT))
        if p:
            secs = purge.estimate_seconds(p.free)
            t.append(tr('Máy đang trống {0} → cần ghi ~{1}, khoảng {2:.0f} phút qua cáp (~35 MB/s). ').format(human(p.free), human(max(0, p.free - purge.DEFAULT_MARGIN)), secs / 60), Style(color=WARN))
            t.append(tr('Purgeable hiện tại ~{0}.\n').format(human(p.purgeable)), Style(color=WARN))
        t.append(tr('Chưa có nguồn nào xác nhận cách này hiệu quả trên iOS 26: ferret đo trước/sau để bạn tự thấy. Luôn chừa ≥ 3 GB trống. Máy có thể chậm trong lúc chạy.'), Style(color=MUTED))
        self.query_one("#tool-purge-text", Static).update(t)
        t = Text()
        t.append(tr('Cách duy nhất chắc chắn xoá Dữ liệu hệ thống phình to. 7 bước có kiểm tra an toàn: kiểm tra → bật mã hoá → backup → xác minh & nhân bản → BẠN xoá máy → khôi phục → đo lại.\n'), Style(color=TEXT))
        t.append(tr('Ferret không tự xoá máy và không bao giờ xoá backup. Tạm dừng giữa chừng vẫn làm tiếp được.'), Style(color=MUTED))
        st = backup.load_state()
        if st and not st.get("done"):
            t.append(tr('\nĐang có một lần làm mới dở dang: mở lại để làm tiếp.'), Style(color=WARN, bold=True))
        self.query_one("#tool-refresh-text", Static).update(t)
        for bid in ("#btn-restart", "#btn-purge"):
            self.query_one(bid, Button).disabled = p is None
        mode = Text()
        if not self.apply_mode:
            mode.append(" DRY-RUN ", Style(bgcolor="#9ece6a", color="#1a1b26", bold=True))
            mode.append(tr('  Bấm một nút sẽ hỏi bạn có muốn mở lại ferret ở chế độ dọn thật (--apply) không. Chưa có gì bị thay đổi.'), Style(color=MUTED))
        self.query_one("#tools-mode", Static).update(mode)
        self.query_one("#tools-mode", Static).display = not self.apply_mode

    def _need_apply(self, what: str = "") -> bool:
        if not self.apply_mode:
            self.offer_apply(what)
            return True
        if not self.phone or self.busy:
            return True
        return False

    def _compare(self, title: str, before: IPhoneSnapshot, after: IPhoneSnapshot, rows: list) -> None:
        dev = DeviceDelta(f"📱 {after.name}", after.total, before.used, after.used, "#bb9af7")
        history.append("tool", after.to_record(), freed=max(0, before.used - after.used), items=[title])
        self.phone = self.last_measure = after
        self._render_all()
        self.push_screen(ResultScreen(RunResult(False, [dev], rows)))

    @on(Button.Pressed, "#btn-restart")
    def _btn_restart(self) -> None:
        if self._need_apply(tr('Khởi động lại iPhone')):
            return
        before = self.phone

        def done(after: IPhoneSnapshot | None) -> None:
            if after:
                after = self.adopt(after)
                self._compare(tr('Khởi động lại'), before, after, [(tr('Khởi động lại'), max(0, before.used - after.used), "")])

        def go(ok: bool | None) -> None:
            if ok:
                self.push_screen(RestartScreen(self.udid), done)

        self.push_screen(ConfirmScreen([(tr('Khởi động lại iPhone'), 0, tr('an toàn'))], kind="restart"), go)

    @on(Button.Pressed, "#btn-purge")
    def _btn_purge(self) -> None:
        if self._need_apply(tr('Ép iOS dọn cache')):
            return
        before = self.phone

        def done(res: purge.PurgeResult | None) -> None:
            if not res:
                return
            self.measure_after_purge(before, res)

        def go(ok: bool | None) -> None:
            if ok:
                self.push_screen(PurgeScreen(self.udid), done)

        need = max(0, before.free - purge.DEFAULT_MARGIN)
        self.push_screen(ConfirmScreen([(tr('Ghi tạm ~{0} file mồi rồi xoá').format(human(need)), 0, tr('chưa chắc hiệu quả'))], kind="purge"), go)

    @work(exclusive=True, group="tool")
    async def measure_after_purge(self, before: IPhoneSnapshot, res: purge.PurgeResult) -> None:
        try:
            after = self.adopt(await iphone.snapshot(self.udid, with_apps=False, with_crash=False))
        except Exception as e:
            self.notify(tr('Không đo lại được: {0}').format(e), severity="error")
            return
        rows = [
            (tr('Dung lượng trống'), max(0, res.after.free - res.before.free), f"{human(res.before.free)} → {human(res.after.free)}"),
            (tr('Purgeable (iOS báo)'), 0, tr('{0} → {1} · số này có thể cập nhật chậm').format(human(res.before.purgeable), human(res.after.purgeable))),
            (tr('File mồi đã ghi rồi xoá'), 0, tr('{0} trong {1:.0f} phút · {2}').format(human(res.written), res.seconds / 60, res.stopped_reason)),
        ]
        self._compare(tr('Ép dọn cache'), before, after, rows)

    def action_refresh_wizard(self) -> None:
        st = backup.load_state()
        if not self.phone and not st.get("verified"):
            self.notify(tr('Chưa đọc được iPhone.'), severity="warning")
            return
        self.push_screen(RefreshScreen(self.phone, self.udid, self.apply_mode))

    @on(Button.Pressed, "#btn-refresh")
    def _btn_refresh(self) -> None:
        self.action_refresh_wizard()

    def on_refresh_done(self, msg: RefreshDone) -> None:
        self.phone = self.last_measure = self.adopt(msg.snap)
        self._render_all()

    # ---------- guide ----------
    def _guide_text(self, i: int) -> Text:
        title, body = GUIDE_STEPS[i]
        t = Text()
        t.append(f"{i + 1}. {title}\n\n", Style(color=TEXT, bold=True))
        t.append(body, Style(color=TEXT))
        t.append(tr("\n\nLàm xong bước này trên iPhone rồi bấm 'Đo lại' để xem dung lượng thay đổi bao nhiêu."), Style(color=MUTED))
        return t

    @on(SelectionList.SelectionHighlighted, "#guide-steps")
    def _guide_highlighted(self, event: SelectionList.SelectionHighlighted) -> None:
        self.query_one("#guide-detail", Static).update(self._guide_text(event.selection_index))

    def action_remeasure(self) -> None:
        if self.demo:
            self.notify(tr('Chế độ demo không đo iPhone thật.'), severity="warning")
            return
        if not self.busy:
            self.remeasure()

    @work(exclusive=True, group="measure")
    async def remeasure(self) -> None:
        self.busy = True
        delta = self.query_one("#guide-delta", Static)
        delta.loading = True
        try:
            snap = self.adopt(await iphone.snapshot(self.udid, with_apps=False, with_crash=False))
        except Exception as e:
            delta.loading = False
            delta.update(Text(str(e), style="#e0af68"))
            self.busy = False
            return
        prev = self.last_measure or snap
        snap.crash = prev.crash
        self.phone, self.last_measure = snap, snap
        self.baseline = self.baseline or snap
        history.append("measure", snap.to_record())
        self.busy = False
        delta.loading = False
        b = self.baseline
        t = Text()
        t.append(tr('Đo lúc {0:%H:%M:%S}\n\n').format(snap.taken_at), Style(color=MUTED))
        for label, now, before, base in (
            (tr('Trống'), snap.free, prev.free, b.free),
            (tr('Ảnh, media & dữ liệu hệ thống'), snap.other, prev.other, b.other),
            (tr('Ứng dụng'), snap.apps_total, prev.apps_total, b.apps_total),
        ):
            t.append(f"{label}\n", Style(color=TEXT, bold=True))
            t.append(f"  {human(now)}", Style(color=TEXT))
            d1, d0 = now - before, now - base
            good = (d1 > 0) if label == tr('Trống') else (d1 < 0)
            t.append(tr('   so với lần đo trước {0}').format(human(d1, signed=True)), Style(color="#9ece6a" if good and d1 else ("#f7768e" if d1 else MUTED)))
            t.append(tr('   so với lúc mở {0}\n').format(human(d0, signed=True)), Style(color=MUTED))
        delta.update(t)
        self._render_all()

    # ---------- history ----------
    def _render_history(self) -> None:
        entries = [e for e in history.load() if e.get("iphone")]
        spark = self.query_one("#history-spark", Sparkline)
        spark.data = [e["iphone"]["used"] / 1e9 for e in entries[-120:]] or [0]
        cap = Text()
        cap.append(tr('Dung lượng đã dùng qua các lần đo'), Style(color=TEXT, bold=True))
        if entries:
            first, last = entries[0]["iphone"], entries[-1]["iphone"]
            cap.append(f"   {human(first['used'])} → {human(last['used'])}", Style(color=ACCENT))
            cap.append(f" ({human(last['used'] - first['used'], signed=True)})", Style(color=MUTED))
        else:
            cap.append(tr('   chưa có dữ liệu'), Style(color=MUTED))
        self.query_one("#history-caption", Static).update(cap)
        table = self.query_one("#history-table", DataTable)
        table.clear()
        kinds = {"scan": tr('quét'), "measure": tr('đo lại'), "clean": tr('dọn')}
        for e in reversed(entries[-200:]):
            ip = e["iphone"]
            table.add_row(
                datetime.fromisoformat(e["ts"]).strftime("%d/%m %H:%M"),
                kinds.get(e.get("kind"), e.get("kind")),
                human(ip.get("used")),
                human(ip.get("free")),
                human(ip.get("other")),
                human(e["freed"]) if e.get("freed") else "",
            )

    # ---------- buttons ----------
    @on(Button.Pressed, "#btn-dry")
    def _btn_dry(self) -> None:
        self.action_dry_run()

    @on(Button.Pressed, "#btn-apply")
    def _btn_apply(self) -> None:
        self.action_apply()

    @on(Button.Pressed, "#btn-measure")
    def _btn_measure(self) -> None:
        self.action_remeasure()
