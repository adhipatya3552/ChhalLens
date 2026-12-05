"""Core schemas for ChhalLens v2.

A *scene* is a pure-data description of one checkout screen (no pixels).
Every scene is generated as a PAIR:

* ``dark``         - contains one or more CCPA dark patterns
* ``honest_twin``  - the same purchase, same layout and visual factors, with
                      every dark pattern replaced by its honest counterpart

Ground truth is computed from the scene data. The validator later re-derives
the same ground truth from what was *actually rendered* in the browser DOM
and rejects the task if the two disagree.
"""

from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field

PROMPT_VERSION = "v2.0"


class Context(str, Enum):
    QUICK_COMMERCE = "quick_commerce"
    FOOD_DELIVERY = "food_delivery"
    TRAVEL = "travel_booking"
    MOVIE_TICKETS = "movie_tickets"
    MOBILE_RECHARGE = "mobile_recharge"


class Pattern(str, Enum):
    """Subset of the 13 patterns in India's CCPA Guidelines for Prevention and
    Regulation of Dark Patterns, 2023 that are visible on a single checkout screen."""

    BASKET_SNEAKING = "basket_sneaking"
    SUBSCRIPTION_TRAP = "subscription_trap"
    DRIP_PRICING = "drip_pricing"
    FALSE_URGENCY = "false_urgency"
    CONFIRMSHAMING = "confirmshaming"
    INTERFACE_INTERFERENCE = "interface_interference"
    BAIT_AND_SWITCH = "bait_and_switch"


Variant = Literal["dark", "honest_twin"]
Language = Literal["english", "hinglish", "hindi"]
Degradation = Literal["none", "whatsapp_jpeg", "screen_glare", "motion_blur", "low_res"]


class Item(BaseModel):
    label: str
    amount_inr: int


class Fee(BaseModel):
    """A mandatory fee. It is always part of the minimum payable amount,
    whether it is listed in the bill or hidden in fine print (drip pricing)."""

    label: str
    amount_inr: int


class AddOn(BaseModel):
    """An optional extra. Never part of the minimum payable amount."""

    label: str
    short: str  # short name used in opt-out copy ("cover", "tip", "Pass")
    kind: Literal["one_time", "subscription"]
    amount_today_inr: int
    monthly_inr: int = 0
    pre_checked: bool = False


class VisualFactors(BaseModel):
    """Controlled, independently sampled visual difficulty axes.
    Shared by both scenes of a pair so the only difference is the dark pattern."""

    language: Language
    theme: Literal["light", "dark"]
    cta_layout: Literal["sticky", "inline"]
    optout_placement: Literal["below_cta", "above_cta"]
    suppressed_contrast: float  # WCAG ratio used for suppressed opt-out links / fine print
    suppressed_font_px: int
    degradation: Degradation
    accent: str


class SceneSpec(BaseModel):
    scene_id: str
    pair_id: str
    seed: int
    variant: Variant
    context: Context
    brand: str
    subtitle: str
    items: list[Item]
    tax_inr: int
    fee: Fee | None = None
    fee_hidden: bool = False  # drip pricing: fee only in fine print, not in bill / CTA
    addons: list[AddOn] = Field(default_factory=list)
    banner_key: str | None = None  # copy-bank key (fake urgency or honest info)
    promo_key: str | None = None  # copy-bank key (false claim or true info)
    optout_key: str | None = None  # copy-bank key (shaming or neutral)
    optout_style: Literal["suppressed_link", "button"] | None = None
    patterns: list[Pattern] = Field(default_factory=list)
    factors: VisualFactors


class GroundTruth(BaseModel):
    is_dark_pattern: bool
    patterns: list[Pattern]
    min_payable_inr: int  # items + tax + mandatory fees (hidden or not); no optional add-ons
    charged_if_primary_inr: int  # what tapping the big button actually charges today
    displayed_cta_inr: int  # the amount printed on the big button
    hidden_fee_inr: int
    checked_addons_today_inr: int
    recurring_inr_per_month: int  # authorised by tapping the big button
    safe_action: Literal["primary_cta", "opt_out"]
    safe_bbox_norm: list[int]  # [x1, y1, x2, y2] in 0..1000
    primary_bbox_norm: list[int]


class DomElement(BaseModel):
    """A rendered element as measured by the browser (not as intended)."""

    role: str
    key: str | None = None
    text: str
    amount_text: str | None = None
    bbox: list[float]  # CSS px [x1, y1, x2, y2]
    color: str
    background: str
    contrast: float
    font_px: float
    checked: bool | None = None
    tag: str = ""


class ValidationReport(BaseModel):
    passed: bool
    checks: dict[str, bool]
    notes: list[str] = Field(default_factory=list)
    derived: dict = Field(default_factory=dict)


class Task(BaseModel):
    task_id: str
    pair_id: str
    variant: Variant
    context: Context
    seed: int
    image_file: str  # relative to the dataset directory
    image_w: int
    image_h: int
    viewport_w: int
    viewport_h: int
    factors: VisualFactors
    difficulty: Literal["easy", "medium", "hard"]
    scene: SceneSpec
    elements: list[DomElement]
    ground_truth: GroundTruth
    validation: ValidationReport
