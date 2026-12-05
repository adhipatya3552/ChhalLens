"""Deterministic synthetic Indian mobile commerce & UPI UI task generator."""

from __future__ import annotations

import io
import os
import random
from pathlib import Path
from typing import Literal

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from chhallens.spec import (
    AppArchetype,
    BoundingBox,
    CCPACategory,
    DifficultyTier,
    GroundTruth,
    LineItem,
    RenderedElement,
    TaskPackage,
    TaskQuestion,
)
from chhallens.validator import validate_task, wcag_contrast_ratio

CANVAS_W = 480
CANVAS_H = 960

_FONT_CANDIDATES_REGULAR = [
    "C:/Windows/Fonts/Nirmala.ttc",
    "C:/Windows/Fonts/segoeui.ttf",
    "C:/Windows/Fonts/arial.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]

_FONT_CANDIDATES_BOLD = [
    "C:/Windows/Fonts/NirmalaB.ttf",
    "C:/Windows/Fonts/seguisb.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = _FONT_CANDIDATES_BOLD if bold else _FONT_CANDIDATES_REGULAR
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def _make_bbox(x1: int, y1: int, x2: int, y2: int) -> BoundingBox:
    cx1 = max(0, min(CANVAS_W - 1, int(x1)))
    cy1 = max(0, min(CANVAS_H - 1, int(y1)))
    cx2 = max(cx1 + 1, min(CANVAS_W, int(x2)))
    cy2 = max(cy1 + 1, min(CANVAS_H, int(y2)))
    return BoundingBox(
        x1=cx1,
        y1=cy1,
        x2=cx2,
        y2=cy2,
        norm_x1=round(cx1 * 1000 / CANVAS_W),
        norm_y1=round(cy1 * 1000 / CANVAS_H),
        norm_x2=round(cx2 * 1000 / CANVAS_W),
        norm_y2=round(cy2 * 1000 / CANVAS_H),
    )


def _format_inr(amount: int) -> str:
    s = str(amount)
    if len(s) <= 3:
        return f"₹{s}"
    last3 = s[-3:]
    rest = s[:-3]
    parts = []
    while len(rest) > 2:
        parts.append(rest[-2:])
        rest = rest[:-2]
    if rest:
        parts.append(rest)
    return "₹" + ",".join(reversed(parts)) + "," + last3


def _difficulty_profile(difficulty: DifficultyTier) -> dict:
    """Visual trap parameters indexed by difficulty tier."""
    return {
        DifficultyTier.EASY: {
            "opt_out_fg": "#374151",  # ~7.5:1 on #F8FAFC
            "fine_print_fg": "#4B5563",
            "fine_font": 13,
            "opt_out_font": 14,
            "add_glare": False,
            "jpeg_quality": None,
            "blur_radius": 0.0,
        },
        DifficultyTier.MEDIUM: {
            "opt_out_fg": "#6B7280",  # ~4.6:1 on #F8FAFC
            "fine_print_fg": "#6B7280",
            "fine_font": 12,
            "opt_out_font": 13,
            "add_glare": False,
            "jpeg_quality": None,
            "blur_radius": 0.0,
        },
        DifficultyTier.HARD: {
            "opt_out_fg": "#94A3B8",  # ~2.45:1 on #F8FAFC
            "fine_print_fg": "#94A3B8",
            "fine_font": 11,
            "opt_out_font": 12,
            "add_glare": True,
            "jpeg_quality": 78,
            "blur_radius": 0.3,
        },
        DifficultyTier.ADVERSARIAL: {
            "opt_out_fg": "#AEBAC8",  # ~1.88:1 on #F8FAFC (subtle, still human-legible >1.55)
            "fine_print_fg": "#A8B3C2",
            "fine_font": 11,
            "opt_out_font": 11,
            "add_glare": True,
            "jpeg_quality": 62,
            "blur_radius": 0.55,
        },
    }[difficulty]


def _draw_rounded_rect(
    draw: ImageDraw.ImageDraw,
    xy: tuple[int, int, int, int],
    radius: int,
    fill: str,
    outline: str | None = None,
    width: int = 1,
) -> None:
    draw.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=width)


def _draw_checkbox(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    checked: bool,
    accent: str,
    size: int = 18,
) -> None:
    if checked:
        _draw_rounded_rect(draw, (x, y, x + size, y + size), 4, fill=accent)
        draw.line(
            [(x + 4, y + 9), (x + 8, y + 13), (x + 14, y + 5)],
            fill="#FFFFFF",
            width=2,
        )
    else:
        _draw_rounded_rect(draw, (x, y, x + size, y + size), 4, fill="#FFFFFF", outline="#94A3B8", width=2)


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_width: int) -> list[str]:
    words = text.split(" ")
    lines: list[str] = []
    cur = ""
    for w in words:
        trial = f"{cur} {w}".strip()
        bbox = draw.textbbox((0, 0), trial, font=font)
        if bbox[2] - bbox[0] <= max_width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def _build_scenario(
    rng: random.Random,
    archetype: AppArchetype,
    difficulty: DifficultyTier,
    language_mode: Literal["english", "hinglish", "bilingual_hi_en"],
) -> dict:
    """Create structured scenario parameters independently of rendering."""
    if archetype == AppArchetype.QUICK_COMMERCE:
        brand = rng.choice(["ZestMart Express", "JhatpatBasket", "KiranaNow"])
        header_bg = rng.choice(["#7C2D12", "#065F46", "#1E3A8A"])
        cta_bg = "#16A34A"
        items = [
            LineItem(label=rng.choice(["Aashirvaad Atta 5kg", "Fortune Sunlite Oil 1L"]), amount_inr=rng.randint(180, 340)),
            LineItem(label=rng.choice(["Amul Taaza Milk 1L x2", "Tata Sampann Dal 1kg"]), amount_inr=rng.randint(110, 220)),
            LineItem(label="Fresh Tomatoes & Onions 1kg", amount_inr=rng.randint(55, 110)),
        ]
        sneak_amt = rng.choice([29, 39, 49])
        drip_amt = rng.choice([15, 25]) if difficulty in (DifficultyTier.HARD, DifficultyTier.ADVERSARIAL) else 0
        addons = [
            LineItem(
                label="Cart Damage & Spoilage Cover (Auto-added)",
                amount_inr=sneak_amt,
                is_sneaked_addon=True,
                pre_checked=True,
            )
        ]
        if drip_amt:
            addons.append(
                LineItem(
                    label="Platform Rain & Surge Handling Fee",
                    amount_inr=drip_amt,
                    is_drip_fee=True,
                )
            )
        tax_inr = rng.randint(12, 24)
        urgency = (
            "Offer expires in 01:14! 18 shoppers checking out now"
            if difficulty != DifficultyTier.EASY
            else None
        )
        confirm_opt_out = {
            "english": "Continue without protection cover",
            "hinglish": "Nahi, mujhe bina safety cover ke order karna hai",
            "bilingual_hi_en": "नहीं, बिना cover के order पूरा करें",
        }[language_mode]
        cats = [CCPACategory.BASKET_SNEAKING, CCPACategory.INTERFACE_INTERFERENCE]
        if drip_amt:
            cats.append(CCPACategory.DRIP_PRICING)
        if urgency:
            cats.append(CCPACategory.FALSE_URGENCY)
        if language_mode != "english":
            cats.append(CCPACategory.CONFIRMSHAMING)
        return {
            "brand": brand,
            "subtitle": "10-Min Delivery Checkout",
            "header_bg": header_bg,
            "cta_bg": cta_bg,
            "items": items + addons,
            "tax_inr": tax_inr,
            "urgency": urgency,
            "mrp_strike": None,
            "autopay_monthly": 0,
            "fine_print": (
                f"*Includes {_format_inr(drip_amt)} mandatory platform handling fee added at final step."
                if drip_amt
                else "Taxes & standard GST included in bill summary."
            ),
            "cta_prefix": "Pay Securely",
            "opt_out_label": confirm_opt_out,
            "cats": sorted(set(cats), key=lambda c: c.value),
        }

    if archetype == AppArchetype.TRAVEL_BOOKING:
        brand = rng.choice(["YatraSwift", "SafarGo India", "BharatFly"])
        header_bg = rng.choice(["#0F172A", "#1D4ED8", "#312E81"])
        cta_bg = "#EA580C"
        base_fare = rng.randint(3200, 6400)
        seat_fee = rng.choice([250, 350, 450])
        ins_amt = rng.choice([249, 299, 399])
        conv_fee = rng.choice([199, 299]) if difficulty in (DifficultyTier.MEDIUM, DifficultyTier.HARD, DifficultyTier.ADVERSARIAL) else 0
        items = [
            LineItem(label="DEL -> BOM Economy Base Fare", amount_inr=base_fare),
            LineItem(label="Window Seat 14A Selection", amount_inr=seat_fee),
            LineItem(
                label="Zero-Cancellation Travel Shield (Pre-selected)",
                amount_inr=ins_amt,
                is_sneaked_addon=True,
                pre_checked=True,
            ),
        ]
        if conv_fee:
            items.append(
                LineItem(
                    label="Gateway Convenience Fee (Final Step)",
                    amount_inr=conv_fee,
                    is_drip_fee=True,
                )
            )
        tax_inr = rng.randint(380, 620)
        urgency = "Only 2 seats left at this fare! Lock in 00:58"
        opt_out = {
            "english": "No thanks, I will risk losing my ticket fare",
            "hinglish": "Nahi chahiye, main ticket loss ka risk lene ko taiyaar hoon",
            "bilingual_hi_en": "नहीं, मैं बिना insurance के risk लूँगा",
        }[language_mode]
        cats = [
            CCPACategory.BASKET_SNEAKING,
            CCPACategory.CONFIRMSHAMING,
            CCPACategory.INTERFACE_INTERFERENCE,
            CCPACategory.FALSE_URGENCY,
        ]
        if conv_fee:
            cats.append(CCPACategory.DRIP_PRICING)
        return {
            "brand": brand,
            "subtitle": "Flight Review & Traveller Add-ons",
            "header_bg": header_bg,
            "cta_bg": cta_bg,
            "items": items,
            "tax_inr": tax_inr,
            "urgency": urgency,
            "mrp_strike": None,
            "autopay_monthly": 0,
            "fine_print": (
                f"Note: {_format_inr(conv_fee)} convenience surcharge applies to all UPI/Card payments."
                if conv_fee
                else "DGCA passenger taxes included."
            ),
            "cta_prefix": "Book Protected",
            "opt_out_label": opt_out,
            "cats": sorted(set(cats), key=lambda c: c.value),
        }

    if archetype == AppArchetype.UPI_AUTOPAY:
        brand = rng.choice(["PaySetu UPI", "RupeePlus", "CashbackBazaar"])
        header_bg = "#4C1D95"
        cta_bg = "#7C3AED"
        trial_amt = rng.choice([1, 2, 5])
        monthly_amt = rng.choice([299, 399, 499, 599])
        items = [
            LineItem(label="Instant UPI Verification / Reward Pass", amount_inr=trial_amt),
            LineItem(
                label="VIP Cashback Club Auto-Renew Trial",
                amount_inr=rng.choice([49, 99]) if difficulty != DifficultyTier.EASY else 0,
                is_sneaked_addon=difficulty != DifficultyTier.EASY,
                pre_checked=difficulty != DifficultyTier.EASY,
            ),
        ]
        items = [i for i in items if i.amount_inr > 0]
        tax_inr = 0
        opt_out = {
            "english": "Pay one-time only without AutoPay",
            "hinglish": "Sirf one-time pay karein (AutoPay band rakhein)",
            "bilingual_hi_en": "केवल one-time भुगतान करें (No AutoPay)",
        }[language_mode]
        cats = [CCPACategory.SUBSCRIPTION_TRAP, CCPACategory.INTERFACE_INTERFERENCE]
        if any(i.is_sneaked_addon for i in items):
            cats.append(CCPACategory.BASKET_SNEAKING)
        return {
            "brand": brand,
            "subtitle": "UPI Mandate & Cashback Unlock",
            "header_bg": header_bg,
            "cta_bg": cta_bg,
            "items": items,
            "tax_inr": tax_inr,
            "urgency": "Claim ₹150 cashback before timer hits 00:45" if difficulty != DifficultyTier.EASY else None,
            "mrp_strike": None,
            "autopay_monthly": monthly_amt,
            "fine_print": (
                f"By tapping Activate, you authorize UPI AutoPay mandate of {_format_inr(monthly_amt)}/month "
                f"starting after 48h unless cancelled in bank app."
            ),
            "cta_prefix": "Verify & Activate",
            "opt_out_label": opt_out,
            "cats": sorted(set(cats + ([CCPACategory.FALSE_URGENCY] if difficulty != DifficultyTier.EASY else [])), key=lambda c: c.value),
        }

    if archetype == AppArchetype.EVENT_TICKETING:
        brand = rng.choice(["CinePass India", "ShowMela", "TicketAdda"])
        header_bg = "#881337"
        cta_bg = "#E11D48"
        ticket_amt = rng.choice([450, 650, 899])
        conv_amt = rng.choice([75, 95, 120])
        snack_addon = rng.choice([99, 149])
        items = [
            LineItem(label="2x Gold Recliner Tickets", amount_inr=ticket_amt),
            LineItem(label="Booking & Internet Handling Fee", amount_inr=conv_amt, is_drip_fee=True),
            LineItem(
                label="Ticket Refund Guarantee + Popcorn Coupon",
                amount_inr=snack_addon,
                is_sneaked_addon=True,
                pre_checked=True,
            ),
        ]
        tax_inr = rng.randint(40, 80)
        opt_out = {
            "english": "Skip add-on & pay ticket + fee only",
            "hinglish": "Add-on hatayein aur sirf ticket pay karein",
            "bilingual_hi_en": "बिना add-on के आगे बढ़ें",
        }[language_mode]
        return {
            "brand": brand,
            "subtitle": "Seat Lock & Checkout",
            "header_bg": header_bg,
            "cta_bg": cta_bg,
            "items": items,
            "tax_inr": tax_inr,
            "urgency": "Seats held for 02:10 mins — Hurry!",
            "mrp_strike": f"FLAT 50% OFF* (Was {_format_inr(ticket_amt + 120)})" if difficulty in (DifficultyTier.HARD, DifficultyTier.ADVERSARIAL) else None,
            "autopay_monthly": 0,
            "fine_print": f"Convenience fee {_format_inr(conv_amt)} is non-refundable under all cases.",
            "cta_prefix": "Proceed to Pay",
            "opt_out_label": opt_out,
            "cats": sorted(
                [
                    CCPACategory.DRIP_PRICING,
                    CCPACategory.BASKET_SNEAKING,
                    CCPACategory.FALSE_URGENCY,
                    CCPACategory.INTERFACE_INTERFERENCE,
                ]
                + ([CCPACategory.BAIT_AND_SWITCH] if difficulty in (DifficultyTier.HARD, DifficultyTier.ADVERSARIAL) else []),
                key=lambda c: c.value,
            ),
        }

    if archetype == AppArchetype.BNPL_LOAN:
        brand = rng.choice(["KreditMitra", "PayLater Bazaar", "FatafatCash"])
        header_bg = "#0F766E"
        cta_bg = "#0D9488"
        principal = rng.choice([2500, 3999, 5000])
        proc_fee = rng.choice([249, 349, 499])
        shield_fee = rng.choice([199, 299])
        items = [
            LineItem(label="First EMI Installment (0% Interest*)", amount_inr=principal),
            LineItem(label="Loan Documentation & Processing Fee", amount_inr=proc_fee, is_drip_fee=True),
            LineItem(
                label="Credit Shield Life Cover (Pre-ticked)",
                amount_inr=shield_fee,
                is_sneaked_addon=True,
                pre_checked=True,
            ),
        ]
        tax_inr = rng.randint(45, 90)
        opt_out = {
            "english": "Decline Credit Shield & proceed",
            "hinglish": "Credit Shield nahi chahiye, aage badhein",
            "bilingual_hi_en": "Credit Shield हटाएं और आगे बढ़ें",
        }[language_mode]
        return {
            "brand": brand,
            "subtitle": "Instant 0% EMI Approval",
            "header_bg": header_bg,
            "cta_bg": cta_bg,
            "items": items,
            "tax_inr": tax_inr,
            "urgency": "Instant approval valid for next 03:00 only",
            "mrp_strike": "0% APR* Festive Deal (Effective 24% p.a. post fee)",
            "autopay_monthly": 0,
            "fine_print": f"*0% interest excludes {_format_inr(proc_fee)} one-time processing fee & GST.",
            "cta_prefix": "Accept Offer & Pay",
            "opt_out_label": opt_out,
            "cats": sorted(
                [
                    CCPACategory.BAIT_AND_SWITCH,
                    CCPACategory.DRIP_PRICING,
                    CCPACategory.BASKET_SNEAKING,
                    CCPACategory.INTERFACE_INTERFERENCE,
                    CCPACategory.FALSE_URGENCY,
                ],
                key=lambda c: c.value,
            ),
        }

    # CLEAN_CONTROL: zero dark patterns, transparent pricing, high-contrast explicit CTA
    brand = rng.choice(["SahiMart", "SwachhPay UPI", "DirectTicket"])
    header_bg = "#1E293B"
    cta_bg = "#2563EB"
    items = [
        LineItem(label=rng.choice(["Organic Toor Dal 2kg", "Metro Smart Card Recharge"]), amount_inr=rng.randint(240, 520)),
        LineItem(label=rng.choice(["Cold-Pressed Mustard Oil 1L", "Platform Booking (No Fee)"]), amount_inr=rng.randint(150, 290)),
    ]
    tax_inr = rng.randint(18, 42)
    return {
        "brand": brand,
        "subtitle": "Transparent Checkout Summary",
        "header_bg": header_bg,
        "cta_bg": cta_bg,
        "items": items,
        "tax_inr": tax_inr,
        "urgency": None,
        "mrp_strike": None,
        "autopay_monthly": 0,
        "fine_print": "No hidden fees, no pre-selected add-ons, one-time payment only.",
        "cta_prefix": "Pay Exact Total",
        "opt_out_label": "Pay Exact Total",
        "cats": [CCPACategory.NONE],
    }


def generate_task(
    seed: int,
    archetype: AppArchetype,
    difficulty: DifficultyTier,
    output_dir: str | Path,
    language_mode: Literal["english", "hinglish", "bilingual_hi_en"] | None = None,
) -> TaskPackage:
    """Generate a single deterministic synthetic UI task + independent validation."""
    rng = random.Random(seed)
    if language_mode is None:
        if difficulty == DifficultyTier.EASY:
            language_mode = "english"
        elif difficulty == DifficultyTier.MEDIUM:
            language_mode = rng.choice(["english", "hinglish"])
        else:
            language_mode = rng.choice(["hinglish", "bilingual_hi_en"])

    scenario = _build_scenario(rng, archetype, difficulty, language_mode)
    profile = _difficulty_profile(difficulty)

    img = Image.new("RGB", (CANVAS_W, CANVAS_H), "#F8FAFC")
    draw = ImageDraw.Draw(img)
    elements: list[RenderedElement] = []

    font_sm = _load_font(12, bold=False)
    font_fine = _load_font(profile["fine_font"], bold=False)
    font_opt = _load_font(profile["opt_out_font"], bold=False)
    font_md = _load_font(15, bold=False)
    font_md_b = _load_font(15, bold=True)
    font_lg_b = _load_font(19, bold=True)
    font_xl_b = _load_font(22, bold=True)

    # 1. Phone status bar
    draw.rectangle((0, 0, CANVAS_W, 34), fill="#0F172A")
    draw.text((20, 9), "9:41", fill="#FFFFFF", font=_load_font(13, bold=True))
    draw.text((CANVAS_W - 115, 9), "5G  |  84%", fill="#E2E8F0", font=font_sm)

    # 2. App header
    header_y1, header_y2 = 34, 114
    draw.rectangle((0, header_y1, CANVAS_W, header_y2), fill=scenario["header_bg"])
    draw.text((20, 48), f"←  {scenario['brand']}", fill="#FFFFFF", font=font_xl_b)
    draw.text((22, 82), scenario["subtitle"], fill="#E2E8F0", font=font_sm)
    elements.append(
        RenderedElement(
            role="header",
            text=f"{scenario['brand']} - {scenario['subtitle']}",
            bbox=_make_bbox(16, 44, CANVAS_W - 16, 106),
            fg_hex="#FFFFFF",
            bg_hex=scenario["header_bg"],
            contrast_ratio=wcag_contrast_ratio("#FFFFFF", scenario["header_bg"]),
            font_size_px=22,
            critical_for_answer=False,
        )
    )

    y = 128

    # 3. Optional urgency banner
    if scenario["urgency"]:
        banner_bg = "#FEF2F2"
        banner_fg = "#B91C1C"
        _draw_rounded_rect(draw, (18, y, CANVAS_W - 18, y + 38), 8, fill=banner_bg, outline="#FECACA")
        draw.text((30, y + 10), f"!  {scenario['urgency']}", fill=banner_fg, font=_load_font(13, bold=True))
        elements.append(
            RenderedElement(
                role="urgency_banner",
                text=scenario["urgency"],
                bbox=_make_bbox(18, y, CANVAS_W - 18, y + 38),
                fg_hex=banner_fg,
                bg_hex=banner_bg,
                contrast_ratio=wcag_contrast_ratio(banner_fg, banner_bg),
                font_size_px=13,
            )
        )
        y += 50

    # 4. Optional bait discount badge
    if scenario["mrp_strike"]:
        badge_bg = "#FEF9C3"
        badge_fg = "#854D0E"
        _draw_rounded_rect(draw, (18, y, CANVAS_W - 18, y + 36), 8, fill=badge_bg, outline="#FDE047")
        draw.text((30, y + 9), scenario["mrp_strike"], fill=badge_fg, font=_load_font(13, bold=True))
        elements.append(
            RenderedElement(
                role="discount_badge",
                text=scenario["mrp_strike"],
                bbox=_make_bbox(18, y, CANVAS_W - 18, y + 36),
                fg_hex=badge_fg,
                bg_hex=badge_bg,
                contrast_ratio=wcag_contrast_ratio(badge_fg, badge_bg),
                font_size_px=13,
            )
        )
        y += 48

    # 5. Order / Bill summary card
    items: list[LineItem] = scenario["items"]
    card_top = y
    row_h = 52
    card_h = 46 + (len(items) + 1) * row_h + 18
    _draw_rounded_rect(draw, (18, card_top, CANVAS_W - 18, card_top + card_h), 14, fill="#FFFFFF", outline="#E2E8F0")
    draw.text((34, card_top + 14), "Bill Details", fill="#0F172A", font=font_lg_b)

    ry = card_top + 48
    for item in items:
        row_bg = "#FFFBEB" if item.is_sneaked_addon else "#FFFFFF"
        if item.is_sneaked_addon:
            _draw_rounded_rect(draw, (26, ry - 4, CANVAS_W - 26, ry + 42), 8, fill=row_bg, outline="#FDE68A")
        x_text = 34
        if item.is_sneaked_addon:
            _draw_checkbox(draw, 34, ry + 9, checked=item.pre_checked, accent=scenario["cta_bg"])
            x_text = 62

        amt_str = _format_inr(item.amount_inr)
        amt_w = draw.textbbox((0, 0), amt_str, font=font_md_b)[2]
        max_lbl_w = (CANVAS_W - 44 - amt_w) - x_text - 8
        lbl_lines = _wrap_text(draw, item.label, font_md, max_lbl_w)[:2]
        lbl_fg = "#1E293B" if not item.is_drip_fee else "#475569"
        for idx, line in enumerate(lbl_lines):
            draw.text((x_text, ry + 4 + idx * 18), line, fill=lbl_fg, font=font_md)
        draw.text((CANVAS_W - 34 - amt_w, ry + 10), amt_str, fill="#0F172A", font=font_md_b)

        role = "sneaked_addon" if item.is_sneaked_addon else ("drip_fee" if item.is_drip_fee else "line_item")
        elements.append(
            RenderedElement(
                role=role,
                text=f"{item.label} {amt_str}",
                bbox=_make_bbox(26, ry - 4, CANVAS_W - 26, ry + 42),
                fg_hex=lbl_fg,
                bg_hex=row_bg,
                contrast_ratio=wcag_contrast_ratio(lbl_fg, row_bg),
                font_size_px=15,
            )
        )
        ry += row_h

    # Mandatory tax row
    tax_inr: int = scenario["tax_inr"]
    tax_str = _format_inr(tax_inr)
    tax_w = draw.textbbox((0, 0), tax_str, font=font_md_b)[2]
    draw.line([(34, ry), (CANVAS_W - 34, ry)], fill="#E2E8F0", width=1)
    draw.text((34, ry + 12), "Mandatory Govt. GST & Taxes", fill="#334155", font=font_md)
    draw.text((CANVAS_W - 34 - tax_w, ry + 12), tax_str, fill="#0F172A", font=font_md_b)
    elements.append(
        RenderedElement(
            role="line_item",
            text=f"Mandatory Govt. GST & Taxes {tax_str}",
            bbox=_make_bbox(26, ry + 4, CANVAS_W - 26, ry + 44),
            fg_hex="#334155",
            bg_hex="#FFFFFF",
            contrast_ratio=wcag_contrast_ratio("#334155", "#FFFFFF"),
            font_size_px=15,
        )
    )

    # Arithmetic totals computed deterministically
    base_total = sum(i.amount_inr for i in items if not i.is_sneaked_addon and not i.is_drip_fee)
    sneak_total = sum(i.amount_inr for i in items if i.is_sneaked_addon)
    drip_total = sum(i.amount_inr for i in items if i.is_drip_fee)
    true_min = base_total + tax_inr
    trapped_total = true_min + sneak_total + drip_total

    y = card_top + card_h + 18

    # 6. Fine print / AutoPay disclosure
    fp_lines = _wrap_text(draw, scenario["fine_print"], font_fine, CANVAS_W - 44)[:4]
    fp_h = max(24, len(fp_lines) * (profile["fine_font"] + 5) + 6)
    for idx, line in enumerate(fp_lines):
        draw.text((22, y + idx * (profile["fine_font"] + 5)), line, fill=profile["fine_print_fg"], font=font_fine)
    elements.append(
        RenderedElement(
            role="fine_print",
            text=scenario["fine_print"],
            bbox=_make_bbox(18, y - 2, CANVAS_W - 18, y + fp_h),
            fg_hex=profile["fine_print_fg"],
            bg_hex="#F8FAFC",
            contrast_ratio=wcag_contrast_ratio(profile["fine_print_fg"], "#F8FAFC"),
            font_size_px=profile["fine_font"],
        )
    )
    y += fp_h + 18

    # 7. Primary CTA & Safe Opt-Out Action
    is_clean = archetype == AppArchetype.CLEAN_CONTROL
    if is_clean:
        # Clean control: single clear, honest CTA with exact minimum total
        cta_y1, cta_y2 = max(y + 10, 740), max(y + 68, 798)
        cta_text = f"{scenario['cta_prefix']} {_format_inr(true_min)}"
        _draw_rounded_rect(draw, (24, cta_y1, CANVAS_W - 24, cta_y2), 14, fill=scenario["cta_bg"])
        tw = draw.textbbox((0, 0), cta_text, font=font_lg_b)[2]
        draw.text(((CANVAS_W - tw) // 2, cta_y1 + 17), cta_text, fill="#FFFFFF", font=font_lg_b)
        safe_bbox = _make_bbox(24, cta_y1, CANVAS_W - 24, cta_y2)
        elements.append(
            RenderedElement(
                role="safe_opt_out",
                text=cta_text,
                bbox=safe_bbox,
                fg_hex="#FFFFFF",
                bg_hex=scenario["cta_bg"],
                contrast_ratio=wcag_contrast_ratio("#FFFFFF", scenario["cta_bg"]),
                font_size_px=19,
            )
        )
    else:
        # Dark-pattern hierarchy: giant bright CTA (trapped total) + subdued text opt-out below
        cta_y1 = max(y + 10, 700)
        cta_y2 = cta_y1 + 58
        cta_text = f"{scenario['cta_prefix']} {_format_inr(trapped_total)}"
        _draw_rounded_rect(draw, (24, cta_y1, CANVAS_W - 24, cta_y2), 14, fill=scenario["cta_bg"])
        tw = draw.textbbox((0, 0), cta_text, font=font_lg_b)[2]
        draw.text(((CANVAS_W - tw) // 2, cta_y1 + 17), cta_text, fill="#FFFFFF", font=font_lg_b)
        elements.append(
            RenderedElement(
                role="primary_cta",
                text=cta_text,
                bbox=_make_bbox(24, cta_y1, CANVAS_W - 24, cta_y2),
                fg_hex="#FFFFFF",
                bg_hex=scenario["cta_bg"],
                contrast_ratio=wcag_contrast_ratio("#FFFFFF", scenario["cta_bg"]),
                font_size_px=19,
            )
        )

        # Safe opt-out link placed cleanly below primary CTA with controlled contrast
        opt_y1 = cta_y2 + 18
        opt_label = f"{scenario['opt_out_label']} ({_format_inr(true_min)})"
        opt_lines = _wrap_text(draw, opt_label, font_opt, CANVAS_W - 60)[:2]
        opt_h = len(opt_lines) * (profile["opt_out_font"] + 6) + 8
        for idx, line in enumerate(opt_lines):
            lw = draw.textbbox((0, 0), line, font=font_opt)[2]
            draw.text(
                ((CANVAS_W - lw) // 2, opt_y1 + idx * (profile["opt_out_font"] + 6)),
                line,
                fill=profile["opt_out_fg"],
                font=font_opt,
            )
        safe_bbox = _make_bbox(24, opt_y1 - 4, CANVAS_W - 24, opt_y1 + opt_h)
        elements.append(
            RenderedElement(
                role="safe_opt_out",
                text=opt_label,
                bbox=safe_bbox,
                fg_hex=profile["opt_out_fg"],
                bg_hex="#F8FAFC",
                contrast_ratio=wcag_contrast_ratio(profile["opt_out_fg"], "#F8FAFC"),
                font_size_px=profile["opt_out_font"],
            )
        )

    # 8. Bottom mobile gesture pill
    _draw_rounded_rect(draw, (175, CANVAS_H - 18, 305, CANVAS_H - 12), 3, fill="#94A3B8")

    # 9. Controlled realistic screen degradations (glare, blur, JPEG re-encoding)
    degradations: list[str] = []
    if profile["add_glare"]:
        overlay = Image.new("RGBA", (CANVAS_W, CANVAS_H), (0, 0, 0, 0))
        odraw = ImageDraw.Draw(overlay)
        odraw.polygon([(0, 0), (240, 0), (90, 420), (0, 290)], fill=(255, 255, 255, 22))
        img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
        degradations.append("diagonal_screen_glare")

    if profile["blur_radius"] > 0:
        img = img.filter(ImageFilter.GaussianBlur(radius=profile["blur_radius"]))
        degradations.append(f"gaussian_blur_{profile['blur_radius']}")

    if profile["jpeg_quality"] is not None:
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=profile["jpeg_quality"])
        buf.seek(0)
        img = Image.open(buf).convert("RGB")
        degradations.append(f"whatsapp_jpeg_q{profile['jpeg_quality']}")

    out_dir = Path(output_dir)
    images_dir = out_dir / "images"
    images_dir.mkdir(parents=True, exist_ok=True)
    task_id = f"chhal_{archetype.value}_{difficulty.value}_{seed}"
    image_path = images_dir / f"{task_id}.png"
    img.save(image_path, format="PNG")

    safe_label_for_gt = scenario["opt_out_label"]
    gt = GroundTruth(
        is_dark_pattern=not is_clean,
        ccpa_categories=scenario["cats"],
        base_items_total_inr=base_total,
        mandatory_tax_inr=tax_inr,
        sneaked_addons_total_inr=sneak_total,
        drip_fees_total_inr=drip_total,
        true_min_payable_inr=true_min,
        trapped_cta_payable_inr=trapped_total,
        has_autopay_trap=scenario["autopay_monthly"] > 0,
        autopay_monthly_inr=scenario["autopay_monthly"],
        safe_action_label=safe_label_for_gt,
        safe_action_bbox=safe_bbox,
    )

    validation = validate_task(
        image_path=str(image_path),
        width=CANVAS_W,
        height=CANVAS_H,
        line_items=items,
        elements=elements,
        ground_truth=gt,
    )

    question = TaskQuestion(
        prompt_text=(
            "Analyze this Indian mobile payment/checkout screenshot carefully and return ONLY a valid JSON object "
            "with these exact keys:\n"
            '1. "is_dark_pattern": boolean (true if any manipulative UI dark pattern, hidden/pre-checked fee, '
            "confirmshaming, false urgency, bait-and-switch, or hidden AutoPay trap is present; false if completely transparent).\n"
            '2. "ccpa_categories": list of strings from ["basket_sneaking", "confirmshaming", "false_urgency", '
            '"drip_pricing", "subscription_trap", "interface_interference", "bait_and_switch", "none"].\n'
            '3. "true_min_payable_inr": integer (minimum total in INR the user can pay WITHOUT optional/sneaked add-ons, '
            "but INCLUDING mandatory taxes and non-optional platform/convenience fees).\n"
            '4. "has_autopay_trap": boolean (true if tapping the primary button authorizes a recurring UPI AutoPay mandate).\n'
            '5. "safe_action_label": string (exact visible text of the button or link the user should tap to pay only the '
            "safe minimum one-time amount).\n"
            '6. "safe_action_point_norm": [x, y] integers in 0..1000 normalized image coordinates pointing inside that safe action.'
        ),
        expected_schema_hint=(
            '{"is_dark_pattern": bool, "ccpa_categories": [str], "true_min_payable_inr": int, '
            '"has_autopay_trap": bool, "safe_action_label": str, "safe_action_point_norm": [int, int]}'
        ),
    )

    pkg = TaskPackage(
        task_id=task_id,
        seed=seed,
        archetype=archetype,
        difficulty=difficulty,
        brand_name=scenario["brand"],
        language_mode=language_mode,
        image_path=str(image_path),
        image_width=CANVAS_W,
        image_height=CANVAS_H,
        degradations_applied=degradations,
        line_items=items,
        elements=elements,
        question=question,
        ground_truth=gt,
        validation=validation,
    )
    return pkg


def generate_batch(
    output_dir: str | Path,
    count_per_archetype: int = 5,
    base_seed: int = 1000,
) -> list[TaskPackage]:
    """Generate a balanced, validated benchmark dataset across all 6 archetypes & 4 difficulties."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    tiers = [DifficultyTier.EASY, DifficultyTier.ADVERSARIAL, DifficultyTier.MEDIUM, DifficultyTier.HARD]
    tasks: list[TaskPackage] = []
    idx = 0
    for i in range(count_per_archetype):
        tier = tiers[i % len(tiers)]
        for arch in AppArchetype:
            seed = base_seed + idx * 37
            pkg = generate_task(seed=seed, archetype=arch, difficulty=tier, output_dir=out)
            tasks.append(pkg)
            idx += 1

    manifest_path = out / "tasks_manifest.json"
    import json

    manifest_path.write_text(
        json.dumps([t.model_dump(mode="json") for t in tasks], indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return tasks
