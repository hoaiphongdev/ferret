"""Hộp thoại: xác nhận dọn thật, và màn hình kết quả trước/sau."""

from __future__ import annotations

from .i18n import tr

from dataclasses import dataclass, field

from rich.style import Style
from rich.table import Table
from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Static

from .units import fmt_pct, human, pct
from .widgets import gradient_text, usage_bar


@dataclass
class DeviceDelta:
    label: str
    total: int
    used_before: int
    used_after: int
    color: str

    @property
    def freed(self) -> int:
        return max(0, self.used_before - self.used_after)

    @property
    def free_before(self) -> int:
        return self.total - self.used_before


@dataclass
class RunResult:
    dry: bool
    devices: list[DeviceDelta]
    rows: list[tuple[str, int, str]] = field(default_factory=list)  # (mục, byte, ghi chú)

    @property
    def freed(self) -> int:
        return sum(r[1] for r in self.rows)


def _device_block(d: DeviceDelta, width: int = 44) -> Text:
    out = Text()
    out.append(f"{d.label}\n", Style(bold=True, color="#c0caf5"))
    for name, used in ((tr('Trước'), d.used_before), (tr("Sau  "), d.used_after)):
        out.append(f"  {name} ", Style(color="#565f89"))
        out.append_text(usage_bar(used, d.total, width, d.color if name.strip() == "Sau" else "#565f89"))
        out.append(f"  {human(used)} / {human(d.total)}  ({pct(used, d.total):.1f}%)\n", Style(color="#a9b1d6"))
    out.append("  ↳ ", Style(color="#565f89"))
    out.append(tr('giải phóng {0}').format(human(d.freed)), Style(color="#9ece6a", bold=True))
    out.append(tr(' · đã dùng giảm {0}').format(fmt_pct(pct(d.freed, d.used_before))), Style(color="#a9b1d6"))
    out.append(tr(' · trống tăng {0}').format(fmt_pct(pct(d.freed, d.free_before))), Style(color="#a9b1d6"))
    return out


class ResultScreen(ModalScreen[None]):
    BINDINGS = [("escape", "dismiss", tr('Đóng')), ("enter", "dismiss", tr('Đóng'))]

    def __init__(self, result: RunResult) -> None:
        super().__init__()
        self.result = result

    def compose(self) -> ComposeResult:
        r = self.result
        with Vertical(id="result-box"):
            title = Text()
            if r.dry:
                title.append(" DRY-RUN ", Style(bgcolor="#9ece6a", color="#1a1b26", bold=True))
                title.append(tr('  Dự kiến, chưa xoá gì cả'), Style(color="#a9b1d6"))
            else:
                title.append(tr(' ĐÃ DỌN '), Style(bgcolor="#f7768e", color="#1a1b26", bold=True))
                title.append(tr('  Số đo lại sau khi dọn'), Style(color="#a9b1d6"))
            yield Static(title, id="result-title")

            big = Text()
            big.append_text(gradient_text(human(r.freed), bold=True))
            big.append(tr('  có thể giải phóng') if r.dry else tr('  đã giải phóng'), Style(color="#a9b1d6"))
            yield Static(big, id="result-big")

            with VerticalScroll(id="result-body"):
                for d in r.devices:
                    yield Static(_device_block(d), classes="result-device")
                table = Table(box=None, expand=True, show_header=True, header_style="bold #7aa2f7", pad_edge=False)
                table.add_column(tr('Mục'))
                table.add_column(tr('Dung lượng'), justify="right")
                table.add_column(tr('Ghi chú'), style="#565f89")
                for name, size, note in r.rows:
                    table.add_row(name, Text(human(size), style="bold #9ece6a" if size else "#565f89"), note)
                yield Static(table, id="result-table")
            with Horizontal(id="result-actions"):
                yield Button(tr('Đóng (Enter)'), id="close", variant="primary")

    def on_button_pressed(self, _: Button.Pressed) -> None:
        self.dismiss()


class ConfirmScreen(ModalScreen[bool]):
    BINDINGS = [("escape", "cancel", tr('Huỷ'))]

    KINDS = {
        "apply": (tr('BẬT DỌN THẬT'), tr('Đang ở chế độ DRY-RUN nên chưa có gì thay đổi. Tiếp tục: ferret mở lại ở chế độ --apply (vẫn đọc lại iPhone), rồi bạn bấm lại nút. Mỗi thao tác vẫn hỏi xác nhận riêng trước khi làm.')),
        "clean": (tr('DỌN THẬT'), tr('Crash log được kéo về Mac lưu trữ trước. App bị gỡ được ghi vào danh sách kèm link App Store để cài lại.')),
        "restart": (tr('KHỞI ĐỘNG LẠI'), tr('iPhone sẽ tắt và bật lại. Khi máy lên, mở khoá để ferret đo lại.')),
        "purge": (tr('ÉP DỌN CACHE'), tr('Trong lúc chạy iPhone gần đầy: có thể chậm hoặc app tự đóng. Giữ cáp cắm. Bấm Dừng bất cứ lúc nào, file mồi luôn được xoá.')),
    }

    def __init__(self, rows: list[tuple[str, int, str]], kind: str = "clean") -> None:
        super().__init__()
        self.rows = rows
        self.kind = kind

    def compose(self) -> ComposeResult:
        total = sum(r[1] for r in self.rows)
        with Vertical(id="confirm-box"):
            head = Text()
            label, foot = self.KINDS.get(self.kind, self.KINDS["clean"])
            head.append(f" {label} ", Style(bgcolor="#f7768e", color="#1a1b26", bold=True))
            if total:
                head.append(tr('  {0} mục · khoảng {1}').format(len(self.rows), human(total)), Style(color="#c0caf5", bold=True))
            yield Static(head)
            body = Text()
            for name, size, risk in self.rows:
                body.append("\n  • ", Style(color="#f7768e"))
                body.append(f"{name}  ", Style(color="#c0caf5"))
                if size:
                    body.append(human(size), Style(color="#9ece6a", bold=True))
                if risk:
                    body.append(f"  [{risk}]", Style(color="#565f89"))
            body.append(f"\n\n{foot}", Style(color="#565f89"))
            yield Static(body)
            with Horizontal(id="confirm-actions"):
                yield Button(tr('Huỷ (Esc)'), id="cancel")
                yield Button(tr('Tiếp tục'), id="ok", variant="error")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss(event.button.id == "ok")

    def action_cancel(self) -> None:
        self.dismiss(False)
