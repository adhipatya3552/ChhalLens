"""WCAG 2.1 colour utilities."""

from __future__ import annotations

import re


def parse_color(value: str) -> tuple[int, int, int]:
    """Parse '#RRGGBB', 'rgb(r, g, b)' or 'rgba(r, g, b, a)' into an RGB tuple."""
    value = value.strip()
    if value.startswith("#"):
        h = value.lstrip("#")
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    nums = re.findall(r"[\d.]+", value)
    if len(nums) >= 3:
        return int(float(nums[0])), int(float(nums[1])), int(float(nums[2]))
    raise ValueError(f"Unparseable colour: {value!r}")


def _lum(rgb: tuple[int, int, int]) -> float:
    def ch(c: int) -> float:
        s = c / 255.0
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4

    r, g, b = rgb
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast_ratio(fg: str | tuple[int, int, int], bg: str | tuple[int, int, int]) -> float:
    a = parse_color(fg) if isinstance(fg, str) else fg
    b = parse_color(bg) if isinstance(bg, str) else bg
    l1, l2 = _lum(a), _lum(b)
    hi, lo = max(l1, l2), min(l1, l2)
    return round((hi + 0.05) / (lo + 0.05), 2)


def gray_for_contrast(bg_hex: str, target: float) -> str:
    """Return the grey whose contrast against ``bg_hex`` is closest to (but not below) ``target``.

    On a light background the grey is darker than the background; on a dark one, lighter.
    """
    bg = parse_color(bg_hex)
    light_bg = _lum(bg) > 0.4
    best = None
    rng = range(255, -1, -1) if light_bg else range(0, 256)
    for g in rng:
        cr = contrast_ratio((g, g, g), bg)
        if cr >= target:
            best = g
            break
    if best is None:
        best = 0 if light_bg else 255
    return f"#{best:02X}{best:02X}{best:02X}"
