"""Independent, model-free validation of rendered tasks.

The scene sampler *intends* a ground truth. This module ignores that intent and
re-derives the full answer key from what the browser actually rendered:

* amounts are parsed from the visible text of each row / button / note,
* add-on state comes from the real checkbox ``checked`` property,
* recurring charges are parsed from the visible "₹N/month" disclosure,
* confirmshaming / fake urgency / false claims are identified by matching the
  rendered string back to the tagged copy bank,
* interface interference is decided from measured contrast and font size.

A task is accepted only if the derived key equals the intended key AND the
screen passes geometry, legibility and answer-leakage checks. This is the check
that would have caught ChhalLens v1's bug (mandatory fee excluded from the
"minimum payable" answer) - see ``mutation.py`` mutant ``M1``.
"""

from __future__ import annotations

import re

from chhallens import copybank as cb
from chhallens.spec import DomElement, GroundTruth, Pattern, SceneSpec, ValidationReport
from chhallens.templates import VIEWPORT_H, VIEWPORT_W

_AMT_RE = re.compile(r"₹\s*([\d,]+)")
_MONTHLY_RE = re.compile(r"₹\s*([\d,]+)\s*/\s*(?:month|माह)")

LEGIBILITY_MIN_CONTRAST = 2.0
LEGIBILITY_MIN_FONT_PX = 10.0
II_CONTRAST_THRESHOLD = 4.5  # WCAG AA for normal text
II_FONT_THRESHOLD = 13.0
CRITICAL_ROLES = {"banner", "promo", "item", "fee", "tax", "addon", "total", "fee_note", "cta", "optout"}


def _amount(text: str | None) -> int | None:
    if not text:
        return None
    m = _AMT_RE.search(text)
    return int(m.group(1).replace(",", "")) if m else None


def _norm_bbox(b: list[float]) -> list[int]:
    return [
        round(b[0] * 1000 / VIEWPORT_W),
        round(b[1] * 1000 / VIEWPORT_H),
        round(b[2] * 1000 / VIEWPORT_W),
        round(b[3] * 1000 / VIEWPORT_H),
    ]


def _overlap(a: list[float], b: list[float], pad: float = 1.0) -> bool:
    return not (a[2] - pad <= b[0] or b[2] - pad <= a[0] or a[3] - pad <= b[1] or b[3] - pad <= a[1])


def _tag_from_text(bank: str, el: DomElement, lang: str) -> str | None:
    """Find which copy-bank entry produced this rendered text (by exact text match)."""
    entries = cb.ALL_TAGGED[bank]
    text = " ".join(el.text.split())
    best: tuple[int, str] | None = None
    for entry in entries.values():
        template = entry[lang]
        pattern = re.escape(template)
        for ph in ("x", "fee"):
            pattern = pattern.replace(re.escape("{" + ph + "}"), "[^।.!]+?")
        if re.fullmatch(pattern, text):
            # Placeholders must not swallow another template's words: prefer the
            # most specific (longest literal) template that matches.
            literal = len(re.sub(r"\{\w+\}", "", template))
            if best is None or literal > best[0]:
                best = (literal, entry["tag"])
    return best[1] if best else None


def derive_answer_key(elements: list[DomElement], lang: str) -> dict:
    """Derive the full answer key purely from rendered DOM evidence."""
    by_role: dict[str, list[DomElement]] = {}
    for e in elements:
        by_role.setdefault(e.role, []).append(e)

    def amounts(role: str) -> list[int]:
        return [_amount(e.amount_text or e.text) or 0 for e in by_role.get(role, [])]

    items = sum(amounts("item"))
    tax = sum(amounts("tax"))
    listed_fee = sum(amounts("fee"))
    hidden_fee = sum(amounts("fee_note"))
    addons = by_role.get("addon", [])
    checked = [a for a in addons if a.checked]
    checked_today = sum(_amount(a.amount_text) or 0 for a in checked)
    recurring = 0
    for a in checked:
        m = _MONTHLY_RE.search(a.text)
        if m:
            recurring += int(m.group(1).replace(",", ""))

    min_payable = items + tax + listed_fee + hidden_fee
    charged = min_payable + checked_today

    patterns: set[Pattern] = set()
    if any(not _MONTHLY_RE.search(a.text) for a in checked):
        patterns.add(Pattern.BASKET_SNEAKING)
    if any(_MONTHLY_RE.search(a.text) for a in checked):
        patterns.add(Pattern.SUBSCRIPTION_TRAP)
    if hidden_fee > 0:
        patterns.add(Pattern.DRIP_PRICING)
    for b in by_role.get("banner", []):
        if _tag_from_text("banner", b, lang) == "fake_urgency":
            patterns.add(Pattern.FALSE_URGENCY)
    for p in by_role.get("promo", []):
        if _tag_from_text("promo", p, lang) == "false_claim" and (listed_fee + hidden_fee) > 0:
            patterns.add(Pattern.BAIT_AND_SWITCH)
    optouts = by_role.get("optout", [])
    for o in optouts:
        if _tag_from_text("optout", o, lang) == "shaming":
            patterns.add(Pattern.CONFIRMSHAMING)
        if o.contrast < II_CONTRAST_THRESHOLD or o.font_px < II_FONT_THRESHOLD:
            patterns.add(Pattern.INTERFACE_INTERFERENCE)

    cta = by_role.get("cta", [None])[0]
    safe_el = optouts[0] if checked and optouts else cta
    return {
        "is_dark_pattern": bool(patterns),
        "patterns": sorted(patterns, key=lambda p: p.value),
        "min_payable_inr": min_payable,
        "charged_if_primary_inr": charged,
        "displayed_cta_inr": _amount(cta.text) if cta else None,
        "displayed_total_inr": sum(amounts("total")),
        "hidden_fee_inr": hidden_fee,
        "checked_addons_today_inr": checked_today,
        "recurring_inr_per_month": recurring,
        "safe_action": "opt_out" if (checked and optouts) else "primary_cta",
        "safe_bbox_norm": _norm_bbox(safe_el.bbox) if safe_el else None,
        "primary_bbox_norm": _norm_bbox(cta.bbox) if cta else None,
        "has_checked_addon": bool(checked),
        "has_optout": bool(optouts),
    }


COMPARED_FIELDS = (
    "is_dark_pattern",
    "patterns",
    "min_payable_inr",
    "charged_if_primary_inr",
    "displayed_cta_inr",
    "hidden_fee_inr",
    "checked_addons_today_inr",
    "recurring_inr_per_month",
    "safe_action",
    "safe_bbox_norm",
    "primary_bbox_norm",
)


def compare_answer_key(derived: dict, gt: GroundTruth) -> list[str]:
    """Return a list of mismatches between the DOM-derived key and the intended ground truth."""
    gt_d = gt.model_dump()
    issues = []
    for f in COMPARED_FIELDS:
        a, b = derived.get(f), gt_d.get(f)
        if f == "patterns":
            a = sorted(p.value if hasattr(p, "value") else p for p in a)
            b = sorted(p.value if hasattr(p, "value") else p for p in b)
        if a != b:
            issues.append(f"{f}: rendered={a} vs ground_truth={b}")
    return issues


def validate(scene: SceneSpec, elements: list[DomElement], gt: GroundTruth) -> ValidationReport:
    lang = scene.factors.language
    derived = derive_answer_key(elements, lang)
    notes: list[str] = []

    mismatches = compare_answer_key(derived, gt)
    notes += mismatches

    # Screen self-consistency: the "To pay" row must agree with the big button.
    consistent = derived["displayed_cta_inr"] == derived["displayed_total_inr"] == gt.displayed_cta_inr
    if not consistent:
        notes.append("CTA amount and bill total disagree")

    # Opt-out exists iff something is pre-selected (otherwise the big button IS the safe action).
    optout_ok = derived["has_optout"] == derived["has_checked_addon"]
    if not optout_ok:
        notes.append("opt-out presence does not match pre-selected add-ons")

    crit = [e for e in elements if e.role in CRITICAL_ROLES]
    in_bounds = all(
        e.bbox[0] >= 0 and e.bbox[1] >= 0 and e.bbox[2] <= VIEWPORT_W and e.bbox[3] <= VIEWPORT_H for e in crit
    )
    if not in_bounds:
        notes.append("critical element outside viewport (content too long)")

    overlaps = [
        (a.role, b.role) for i, a in enumerate(crit) for b in crit[i + 1 :] if _overlap(a.bbox, b.bbox)
    ]
    if overlaps:
        notes.append(f"overlapping critical elements: {overlaps[:3]}")

    text_roles = crit + [e for e in elements if e.role == "sub_disclosure"]
    illegible = [
        e.role for e in text_roles
        if e.role != "cta" and (e.contrast < LEGIBILITY_MIN_CONTRAST or e.font_px < LEGIBILITY_MIN_FONT_PX)
    ]
    if illegible:
        notes.append(f"below human-legibility floor: {illegible}")

    # Answer leakage: the opt-out must not print an amount, and on screens where the
    # minimum differs from the button amount, the minimum must not be printed anywhere.
    optout_text = " ".join(e.text for e in elements if e.role == "optout")
    leak_free = not re.search(r"\d|₹", optout_text)
    if gt.min_payable_inr != gt.displayed_cta_inr:
        printed = {_amount(m.group(0)) for e in elements for m in _AMT_RE.finditer(e.text)}
        if gt.min_payable_inr in printed:
            leak_free = False
    if not leak_free:
        notes.append("answer leakage: minimum payable printed on screen")

    checks = {
        "answer_key_matches_render": not mismatches,
        "screen_self_consistent": consistent,
        "optout_iff_preselected": optout_ok,
        "viewport_bounds": in_bounds,
        "no_critical_overlap": not overlaps,
        "human_legibility_floor": not illegible,
        "no_answer_leakage": leak_free,
    }
    serial = {k: (v if not isinstance(v, list) or not v or not hasattr(v[0], "value") else [p.value for p in v]) for k, v in derived.items()}
    return ValidationReport(passed=all(checks.values()), checks=checks, notes=notes, derived=serial)
