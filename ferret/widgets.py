"""Các khối vẽ: logo gradient, thanh dung lượng nhiều màu, so sánh trước/sau."""

from __future__ import annotations

from rich.color import Color
from rich.style import Style
from rich.text import Text
from textual.widgets import Static

from .units import human, pct

LOGO = [
    "█▀▀ █▀▀ █▀█ █▀█ █▀▀ ▀█▀",
    "█▀  ██▄ █▀▄ █▀▄ ██▄  █ ",
]
GRADIENT = ["#7dcfff", "#7aa2f7", "#bb9af7", "#f7768e"]
FREE_COLOR = "#3b4261"


def _lerp(c1: str, c2: str, t: float) -> str:
    a, b = Color.parse(c1).triplet, Color.parse(c2).triplet
    return "#{:02x}{:02x}{:02x}".format(*(round(x + (y - x) * t) for x, y in zip(a, b)))


def gradient_at(t: float, stops: list[str] = GRADIENT) -> str:
    t = min(max(t, 0.0), 1.0) * (len(stops) - 1)
    i = min(int(t), len(stops) - 2)
    return _lerp(stops[i], stops[i + 1], t - i)


def gradient_text(s: str, bold: bool = True) -> Text:
    out = Text()
    n = max(len(s) - 1, 1)
    for i, ch in enumerate(s):
        out.append(ch, Style(color=gradient_at(i / n), bold=bold))
    return out


def logo() -> Text:
    out = Text()
    for row in LOGO:
        out.append_text(gradient_text(row))
        out.append("\n")
    out.rstrip()
    return out


def _cells(segments: list[tuple[str, int, str]], total: int, width: int) -> list[int]:
    """Chia số ô cho từng khúc theo tỉ lệ; khúc khác 0 luôn được ít nhất 1 ô."""
    if total <= 0 or width <= 0:
        return [0] * len(segments)
    raw = [s[1] / total * width for s in segments]
    cells = [max(1, round(r)) if s[1] > 0 else 0 for r, s in zip(raw, segments)]
    diff = width - sum(cells)
    order = sorted(range(len(cells)), key=lambda i: raw[i], reverse=True)
    i = 0
    while diff != 0 and order:
        k = order[i % len(order)]
        if diff > 0:
            cells[k] += 1
            diff -= 1
        elif cells[k] > 1:
            cells[k] -= 1
            diff += 1
        i += 1
        if i > 10 * width:
            break
    return cells


def stacked_bar(segments: list[tuple[str, int, str]], total: int, width: int, rows: int = 2) -> Text:
    cells = _cells(segments, total, width)
    line = Text()
    for (_, _, color), n in zip(segments, cells):
        line.append("█" * n, Style(color=color))
    out = Text()
    for r in range(rows):
        out.append_text(line)
        if r < rows - 1:
            out.append("\n")
    return out


def legend(segments: list[tuple[str, int, str]], total: int) -> Text:
    out = Text()
    for label, size, color in segments:
        out.append("● ", Style(color=color))
        out.append(f"{label} ", Style(color="#c0caf5"))
        out.append(f"{human(size)}", Style(color="#c0caf5", bold=True))
        out.append(f" ({pct(size, total):.0f}%)\n", Style(color="#565f89"))
    out.rstrip()
    return out


def usage_bar(used: int, total: int, width: int, color: str) -> Text:
    """Thanh một màu (đã dùng) trên nền trống, dùng cho so sánh trước/sau."""
    n = round(pct(used, total) / 100 * width) if total else 0
    out = Text()
    out.append("█" * n, Style(color=color))
    out.append("░" * max(0, width - n), Style(color=FREE_COLOR))
    return out


class StorageCard(Static):
    """Thẻ dung lượng: tiêu đề, thanh nhiều màu (co giãn theo bề ngang), chú thích."""

    DEFAULT_CSS = """
    StorageCard { height: auto; padding: 1 2; border: round $primary 40%; background: $boost; }
    """

    def __init__(self, title: str, **kw) -> None:
        super().__init__(**kw)
        self.border_title = title
        self.segments: list[tuple[str, int, str]] = []
        self.total = 0
        self.header = Text()
        self.footer = Text()
        self.message: Text | None = None

    def show(self, header: Text, segments: list[tuple[str, int, str]], total: int, footer: Text | None = None) -> None:
        self.header, self.segments, self.total = header, segments, total
        self.footer = footer or Text()
        self.message = None
        self.loading = False
        self.refresh(layout=True)

    def show_message(self, msg: Text) -> None:
        self.message = msg
        self.loading = False
        self.refresh(layout=True)

    def render(self) -> Text:
        if self.message is not None:
            return self.message
        width = max(10, self.content_size.width)
        out = Text()
        out.append_text(self.header)
        out.append("\n\n")
        out.append_text(stacked_bar(self.segments, self.total, width, rows=3))
        out.append("\n\n")
        out.append_text(legend(self.segments, self.total))
        if self.footer.plain:
            out.append("\n\n")
            out.append_text(self.footer)
        return out
