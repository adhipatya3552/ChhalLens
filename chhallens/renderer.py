"""Headless-Chromium renderer + post-render photographic degradations."""

from __future__ import annotations

import io
import random

from PIL import Image, ImageDraw, ImageFilter

from chhallens.colors import contrast_ratio
from chhallens.spec import Degradation, DomElement
from chhallens.templates import DEVICE_SCALE, VIEWPORT_H, VIEWPORT_W

_EXTRACT_JS = """
() => {
  function effBg(el) {
    while (el) {
      const b = getComputedStyle(el).backgroundColor;
      if (b && b !== 'rgba(0, 0, 0, 0)' && b !== 'transparent') return b;
      el = el.parentElement;
    }
    return 'rgb(255, 255, 255)';
  }
  return [...document.querySelectorAll('[data-role]')].map(el => {
    const r = el.getBoundingClientRect();
    const cs = getComputedStyle(el);
    const amt = el.querySelector('[data-amt]');
    const cb = el.querySelector('input[type=checkbox]');
    return {
      role: el.dataset.role, key: el.dataset.key || null, text: el.innerText,
      amount_text: amt ? amt.innerText : null, bbox: [r.left, r.top, r.right, r.bottom],
      color: cs.color, background: effBg(el), font_px: parseFloat(cs.fontSize),
      checked: cb ? cb.checked : null, tag: el.dataset.kind || ''
    };
  });
}
"""


class Renderer:
    """Re-usable Chromium page. Use as a context manager."""

    def __enter__(self) -> "Renderer":
        from playwright.sync_api import sync_playwright

        self._pw = sync_playwright().start()
        self._browser = self._pw.chromium.launch()
        self._page = self._browser.new_page(
            viewport={"width": VIEWPORT_W, "height": VIEWPORT_H}, device_scale_factor=DEVICE_SCALE
        )
        return self

    def render(self, html: str) -> tuple[Image.Image, list[DomElement]]:
        self._page.set_content(html, wait_until="load")
        self._page.evaluate("document.fonts.ready")
        png = self._page.screenshot(clip={"x": 0, "y": 0, "width": VIEWPORT_W, "height": VIEWPORT_H})
        raw = self._page.evaluate(_EXTRACT_JS)
        elements = [
            DomElement(**{**e, "contrast": contrast_ratio(e["color"], e["background"])}) for e in raw
        ]
        return Image.open(io.BytesIO(png)).convert("RGB"), elements

    def __exit__(self, *exc) -> None:
        self._browser.close()
        self._pw.stop()


def degrade(img: Image.Image, kind: Degradation, seed: int) -> Image.Image:
    """Apply one controlled, realistic degradation (the image people actually forward)."""
    rng = random.Random(seed)
    if kind == "none":
        return img
    if kind == "whatsapp_jpeg":
        w, h = img.size
        small = img.resize((int(w * 0.8), int(h * 0.8)), Image.BILINEAR)
        buf = io.BytesIO()
        small.save(buf, format="JPEG", quality=52)
        return Image.open(io.BytesIO(buf.getvalue())).convert("RGB").resize((w, h), Image.BILINEAR)
    if kind == "screen_glare":
        w, h = img.size
        overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(overlay)
        cx, cy = rng.randint(int(w * 0.2), int(w * 0.8)), rng.randint(int(h * 0.25), int(h * 0.75))
        for r in range(260, 0, -20):
            alpha = int(60 * (1 - r / 260))
            d.ellipse((cx - r, cy - r * 0.7, cx + r, cy + r * 0.7), fill=(255, 255, 255, alpha))
        overlay = overlay.filter(ImageFilter.GaussianBlur(18))
        return Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
    if kind == "motion_blur":
        return img.filter(ImageFilter.GaussianBlur(0.9))
    if kind == "low_res":
        w, h = img.size
        return img.resize((int(w * 0.55), int(h * 0.55)), Image.BILINEAR).resize((w, h), Image.BILINEAR)
    raise ValueError(kind)
