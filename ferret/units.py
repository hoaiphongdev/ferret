"""Định dạng dung lượng theo hệ thập phân (1 GB = 10^9 byte), giống cách Apple hiển thị."""


def human(n: float | int | None, signed: bool = False) -> str:
    n = float(n or 0)
    sign = ""
    if signed:
        sign = "+" if n > 0 else ("−" if n < 0 else "")
        n = abs(n)
    for unit, size in (("TB", 1e12), ("GB", 1e9), ("MB", 1e6), ("KB", 1e3)):
        if n >= size:
            value = n / size
            return f"{sign}{value:.1f} {unit}" if value < 100 else f"{sign}{value:.0f} {unit}"
    return f"{sign}{n:.0f} B"


def pct(part: float, whole: float) -> float:
    return (part / whole * 100.0) if whole else 0.0


def fmt_pct(value: float) -> str:
    """% với độ chính xác vừa đủ: thay đổi nhỏ vẫn thấy được thay vì hiện 0.0%."""
    if value == 0:
        return "0%"
    if abs(value) < 0.1:
        return f"{value:.2f}%"
    return f"{value:.1f}%"
