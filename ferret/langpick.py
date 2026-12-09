"""Chọn ngôn ngữ: hỏi một lần ở lần chạy đầu, đổi lại bằng phím l hoặc `ferret lang`."""

from __future__ import annotations

from rich.style import Style
from rich.text import Text
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import OptionList, Static
from textual.widgets.option_list import Option

from .i18n import LANGS
from .widgets import logo

CSS = """
LangScreen { align: center middle; background: $background 60%; }
#lang-box { width: 52; height: auto; padding: 1 3; border: thick $accent; background: $surface; }
#lang-title { margin: 1 0; }
#lang-list { height: auto; border: none; background: $surface; }
"""


class LangScreen(ModalScreen[str | None]):
    DEFAULT_CSS = CSS
    BINDINGS = [Binding("escape", "cancel", show=False)]

    def __init__(self, current: str | None = None, first_run: bool = False) -> None:
        super().__init__()
        self.current = current
        self.first_run = first_run

    def compose(self) -> ComposeResult:
        with Vertical(id="lang-box"):
            yield Static(logo())
            t = Text()
            t.append("Chọn ngôn ngữ", Style(color="#c0caf5", bold=True))
            t.append("  ·  ", Style(color="#565f89"))
            t.append("Choose your language", Style(color="#c0caf5", bold=True))
            hint = "Đổi lại sau: phím l · Change later: key l" if self.first_run else "Enter: chọn · select   Esc: huỷ · cancel"
            t.append(f"\n{hint}", Style(color="#565f89"))
            yield Static(t, id="lang-title")
            opts = []
            for code, name in LANGS.items():
                mark = "  ✓" if code == self.current else ""
                row = Text()
                row.append(f" {code.upper()} ", Style(bgcolor="#7aa2f7" if code == "vi" else "#bb9af7", color="#1a1b26", bold=True))
                row.append(f"  {name}{mark}", Style(bold=True))
                opts.append(Option(row, id=code))
            yield OptionList(*opts, id="lang-list")

    def on_mount(self) -> None:
        ol = self.query_one(OptionList)
        ol.highlighted = list(LANGS).index(self.current) if self.current in LANGS else 0
        ol.focus()

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        self.dismiss(event.option.id)

    def action_cancel(self) -> None:
        if not self.first_run:
            self.dismiss(None)


class LangPicker(App[str | None]):
    """App nhỏ chỉ để chọn ngôn ngữ trước khi mở giao diện chính."""

    def __init__(self, current: str | None = None, first_run: bool = True) -> None:
        super().__init__()
        self.current, self.first_run = current, first_run

    def on_mount(self) -> None:
        self.theme = "tokyo-night"
        self.push_screen(LangScreen(self.current, self.first_run), self.exit)


def pick(current: str | None = None, first_run: bool = True) -> str | None:
    return LangPicker(current, first_run).run()
