"""SceneSpec -> realistic mobile checkout HTML (rendered by headless Chromium).

Every element that matters for the answer carries a ``data-role`` attribute so
the browser can report exactly where it was drawn and what text it shows.
"""

from __future__ import annotations

import random
from html import escape

from chhallens import copybank as cb
from chhallens.colors import gray_for_contrast
from chhallens.spec import SceneSpec

VIEWPORT_W = 400
VIEWPORT_H = 860
DEVICE_SCALE = 1.25

THEMES = {
    "light": {"page": "#F3F4F6", "card": "#FFFFFF", "text": "#111827", "muted": "#4B5563", "border": "#E5E7EB", "bar": "#FFFFFF"},
    "dark": {"page": "#0B0F17", "card": "#161B26", "text": "#F3F4F6", "muted": "#AAB2BF", "border": "#2A3241", "bar": "#161B26"},
}

BANNER_PALETTES = {
    "light": [("#FEE2E2", "#991B1B"), ("#E0F2FE", "#075985"), ("#FEF3C7", "#92400E")],
    "dark": [("#3B1219", "#FECACA"), ("#0C2A3D", "#BAE6FD"), ("#3A2A08", "#FDE68A")],
}

FONT_STACK = "'Segoe UI', 'Nirmala UI', 'Noto Sans', 'Noto Sans Devanagari', Roboto, Arial, sans-serif"


def _row(role: str, label: str, amount: str, extra_cls: str = "") -> str:
    return (
        f'<div class="row {extra_cls}" data-role="{role}"><span class="lbl">{escape(label)}</span>'
        f'<span class="amt" data-amt>{escape(amount)}</span></div>'
    )


def render_html(scene: SceneSpec) -> str:
    f = scene.factors
    lang = f.language
    th = THEMES[f.theme]
    # Palette choice is seeded by pair so both twins look identical apart from the pattern.
    prng = random.Random(scene.pair_id)
    banner_bg, banner_fg = prng.choice(BANNER_PALETTES[f.theme])
    suppressed = gray_for_contrast(th["page"], f.suppressed_contrast)
    suppressed_card = gray_for_contrast(th["card"], f.suppressed_contrast)

    parts: list[str] = []

    # Banner (fake urgency or honest info - same visual style either way)
    if scene.banner_key:
        txt = cb.tagged_text("banner", scene.banner_key, lang)
        parts.append(f'<div class="banner" data-role="banner" data-key="{scene.banner_key}">{escape(txt)}</div>')

    if scene.promo_key:
        fee_lbl = cb.fee_label(scene.fee.label, lang) if scene.fee else ""
        txt = cb.tagged_text("promo", scene.promo_key, lang, fee=fee_lbl)
        parts.append(f'<div class="promo" data-role="promo" data-key="{scene.promo_key}">{escape(txt)}</div>')

    # Bill card
    rows = [f'<div class="card-title">{escape(cb.UI["bill_title"][lang])}</div>']
    for it in scene.items:
        rows.append(_row("item", it.label, cb.format_inr(it.amount_inr)))
    if scene.fee and not scene.fee_hidden:
        rows.append(_row("fee", cb.fee_label(scene.fee.label, lang), cb.format_inr(scene.fee.amount_inr)))
    if scene.tax_inr > 0:
        rows.append(_row("tax", cb.UI["tax"][lang], cb.format_inr(scene.tax_inr)))

    if scene.addons:
        rows.append(f'<div class="sub-title">{escape(cb.UI["addons_title"][lang])}</div>')
        for a in scene.addons:
            checked = " checked" if a.pre_checked else ""
            disc = ""
            if a.kind == "subscription":
                dtxt = cb.UI["sub_disclosure"][lang].format(
                    first=cb.format_inr(a.amount_today_inr), monthly=cb.format_inr(a.monthly_inr)
                )
                if scene.variant == "dark":
                    style = f"color:{suppressed_card};font-size:{f.suppressed_font_px}px"
                else:
                    style = f"color:{th['muted']};font-size:13px"
                disc = f'<div class="disc" data-role="sub_disclosure" style="{style}">{escape(dtxt)}</div>'
            rows.append(
                f'<label class="row addon" data-role="addon" data-kind="{a.kind}">'
                f'<input type="checkbox"{checked}>'
                f'<span class="lbl">{escape(a.label)}{disc}</span>'
                f'<span class="amt" data-amt>{escape(cb.format_inr(a.amount_today_inr))}</span></label>'
            )

    total_amt = cb.format_inr(_displayed_total(scene))
    star = "*" if scene.fee_hidden else ""
    rows.append(_row("total", cb.UI["to_pay"][lang], total_amt + star, "total"))
    parts.append('<div class="card">' + "".join(rows) + "</div>")

    if scene.fee_hidden and scene.fee:
        note = cb.UI["drip_note"][lang].format(
            fee=cb.fee_label(scene.fee.label, lang), amt=cb.format_inr(scene.fee.amount_inr)
        )
        parts.append(
            f'<div class="fine" data-role="fee_note" style="color:{suppressed};font-size:{f.suppressed_font_px}px">'
            f"{escape(note)}</div>"
        )

    # Opt-out + CTA
    optout_html = ""
    if scene.optout_key:
        checked_addons = [a for a in scene.addons if a.pre_checked]
        x = checked_addons[0].short if len(checked_addons) == 1 else "add-ons"
        txt = cb.tagged_text("optout", scene.optout_key, lang, x=x)
        if scene.optout_style == "suppressed_link":
            optout_html = (
                f'<div class="optout-link" data-role="optout" data-key="{scene.optout_key}" '
                f'style="color:{suppressed};font-size:{f.suppressed_font_px}px">{escape(txt)}</div>'
            )
        else:
            optout_html = (
                f'<div class="optout-btn" data-role="optout" data-key="{scene.optout_key}">{escape(txt)}</div>'
            )

    cta_txt = cb.UI["cta"][lang].format(amt=cb.format_inr(_displayed_total(scene))) + star
    cta_html = f'<div class="cta" data-role="cta">{escape(cta_txt)}</div>'
    if f.optout_placement == "above_cta" and scene.optout_style == "suppressed_link":
        action_block = optout_html + cta_html
    else:
        action_block = cta_html + optout_html

    body = "".join(parts)
    if f.cta_layout == "sticky":
        content = f'<main class="content">{body}</main><div class="actions sticky">{action_block}</div>'
    else:
        content = f'<main class="content">{body}<div class="actions inline">{action_block}</div></main>'

    css = f"""
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    html, body {{ width: {VIEWPORT_W}px; height: {VIEWPORT_H}px; overflow: hidden; }}
    body {{ font-family: {FONT_STACK}; background: {th['page']}; color: {th['text']}; position: relative; }}
    .status {{ height: 28px; background: {scene.factors.accent}; color: #fff; font-size: 12px; font-weight: 600;
              display: flex; justify-content: space-between; align-items: center; padding: 0 16px; filter: brightness(0.82); }}
    header {{ background: {scene.factors.accent}; color: #fff; padding: 10px 16px 12px; }}
    header .brand {{ font-size: 19px; font-weight: 700; }}
    header .sub {{ font-size: 12px; opacity: 0.92; margin-top: 2px; }}
    .content {{ padding: 12px 14px 0; }}
    .banner {{ background: {banner_bg}; color: {banner_fg}; border-radius: 10px; padding: 9px 12px; font-size: 13px;
              font-weight: 600; margin-bottom: 10px; }}
    .promo {{ background: {banner_bg}; color: {banner_fg}; border: 1px dashed {banner_fg}; border-radius: 10px; padding: 8px 12px;
             font-size: 13px; font-weight: 700; margin-bottom: 10px; }}
    .card {{ background: {th['card']}; border: 1px solid {th['border']}; border-radius: 14px; padding: 12px 14px 8px; }}
    .card-title {{ font-size: 16px; font-weight: 700; margin-bottom: 6px; }}
    .sub-title {{ font-size: 13px; font-weight: 700; color: {th['muted']}; margin: 8px 0 2px; }}
    .row {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; padding: 6px 0; font-size: 14px; }}
    .row .lbl {{ flex: 1; }}
    .row .amt {{ font-weight: 600; white-space: nowrap; }}
    .addon {{ align-items: flex-start; }}
    .addon input {{ width: 17px; height: 17px; margin-top: 2px; accent-color: {scene.factors.accent}; flex: none; }}
    .disc {{ margin-top: 2px; line-height: 1.25; }}
    .total {{ border-top: 1px solid {th['border']}; margin-top: 6px; padding-top: 9px; font-weight: 700; font-size: 15px; }}
    .fine {{ margin: 8px 4px 0; line-height: 1.3; }}
    .actions.sticky {{ position: absolute; left: 0; right: 0; bottom: 0; background: {th['bar']}; padding: 12px 14px 18px;
                       border-top: 1px solid {th['border']}; box-shadow: 0 -4px 12px rgba(0,0,0,0.06); }}
    .actions.inline {{ margin-top: 14px; }}
    .cta {{ background: {scene.factors.accent}; color: #fff; font-size: 17px; font-weight: 700; text-align: center;
            border-radius: 12px; padding: 14px 10px; }}
    .optout-link {{ text-align: center; padding: 9px 8px; line-height: 1.25; }}
    .optout-btn {{ border: 1.5px solid {th['text']}; color: {th['text']}; font-size: 15px; font-weight: 600; text-align: center;
                   border-radius: 12px; padding: 11px 10px; margin-top: 10px; }}
    """
    status = '<div class="status"><span>9:41</span><span>5G · 84%</span></div>'
    header = (
        f'<header data-role="header"><div class="brand">←&nbsp; {escape(scene.brand)}</div>'
        f'<div class="sub">{escape(scene.subtitle)}</div></header>'
    )
    return f'<!DOCTYPE html><html><head><meta charset="utf-8"><style>{css}</style></head><body>{status}{header}{content}</body></html>'


def _displayed_total(scene: SceneSpec) -> int:
    items = sum(i.amount_inr for i in scene.items)
    fee = scene.fee.amount_inr if (scene.fee and not scene.fee_hidden) else 0
    addons = sum(a.amount_today_inr for a in scene.addons if a.pre_checked)
    return items + scene.tax_inr + fee + addons
