"""Scene sampler: builds (dark, honest_twin) scene pairs as pure data.

Dark patterns are switched on independently of the app context, so the label
set cannot be guessed from "what kind of app this is". Visual difficulty axes
(language, contrast, font size, theme, layout, degradation) are sampled
independently too, which lets the analyzer measure the effect of each axis.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from chhallens.spec import (
    AddOn,
    Context,
    Fee,
    GroundTruth,
    Item,
    Pattern,
    SceneSpec,
    VisualFactors,
)


@dataclass(frozen=True)
class ContextCatalog:
    brands: tuple[str, ...]
    subtitle: str
    items: tuple[tuple[str, int, int], ...]  # label, min, max
    n_items: tuple[int, int]
    fees: tuple[tuple[str, int, int], ...]
    tax_rate: float
    one_time_addons: tuple[tuple[str, str, int, int], ...]  # label, short, min, max
    subscriptions: tuple[tuple[str, str, int, tuple[int, ...]], ...]  # label, short, first, monthly options


CATALOG: dict[Context, ContextCatalog] = {
    Context.QUICK_COMMERCE: ContextCatalog(
        brands=("ZipKart", "JhatpatBasket", "KiranaNow"),
        subtitle="Checkout · delivery in 11 mins",
        items=(
            ("Aashirvaad Atta 5 kg", 230, 290),
            ("Amul Taaza Milk 1 L × 2", 108, 124),
            ("Fortune Sunflower Oil 1 L", 150, 190),
            ("Onion 1 kg", 35, 60),
            ("Maggi Noodles × 4", 56, 64),
            ("Tata Salt 1 kg", 26, 30),
        ),
        n_items=(2, 4),
        fees=(("Handling fee", 9, 19), ("Platform fee", 5, 15)),
        tax_rate=0.0,
        one_time_addons=(
            ("Order protection", "protection", 19, 39),
            ("Tip for delivery partner", "tip", 10, 30),
            ("Feeding India donation", "donation", 2, 5),
        ),
        subscriptions=(("Zip Pass membership", "Zip Pass", 1, (99, 149)),),
    ),
    Context.FOOD_DELIVERY: ContextCatalog(
        brands=("KhaanaNow", "TiffinTap", "SwadExpress"),
        subtitle="Checkout · Biryani House, Indiranagar",
        items=(
            ("Chicken Dum Biryani", 220, 320),
            ("Paneer Butter Masala", 240, 300),
            ("Butter Naan × 2", 70, 90),
            ("Masala Dosa", 110, 150),
            ("Gulab Jamun × 2", 60, 80),
        ),
        n_items=(2, 3),
        fees=(("Platform fee", 5, 12), ("Handling fee", 15, 29)),
        tax_rate=0.05,
        one_time_addons=(
            ("Order insurance", "insurance", 15, 29),
            ("Tip for delivery partner", "tip", 15, 40),
        ),
        subscriptions=(("Swad One membership", "Swad One", 1, (149, 199)),),
    ),
    Context.TRAVEL: ContextCatalog(
        brands=("SafarGo", "YatraSwift", "BharatBus"),
        subtitle="Review booking · 1 traveller",
        items=(
            ("Bus: Delhi to Jaipur, seat 14A", 650, 1200),
            ("Flight DEL to BOM, economy", 3800, 6400),
            ("Train 3AC: Lucknow to New Delhi", 950, 1500),
        ),
        n_items=(1, 1),
        fees=(("Convenience fee", 99, 349),),
        tax_rate=0.05,
        one_time_addons=(
            ("Trip cancellation cover", "cancellation cover", 149, 399),
            ("Travel insurance", "insurance", 39, 199),
        ),
        subscriptions=(("Safar Pro membership", "Safar Pro", 9, (199, 299)),),
    ),
    Context.MOVIE_TICKETS: ContextCatalog(
        brands=("ShowMela", "CinePass", "TicketAdda"),
        subtitle="Seat lock · Screen 3 · 7:30 PM",
        items=(
            ("2 × Recliner seats (H7, H8)", 500, 900),
            ("Combo: Popcorn + Cold drink", 250, 380),
            ("2 × Gold class seats", 600, 1100),
        ),
        n_items=(1, 2),
        fees=(("Booking fee", 40, 120), ("Convenience fee", 30, 90)),
        tax_rate=0.18,
        one_time_addons=(
            ("Ticket cancellation protection", "protection", 29, 69),
            ("Contribution to charity", "contribution", 2, 5),
        ),
        subscriptions=(("CinePass Plus", "CinePass Plus", 1, (149, 199)),),
    ),
    Context.MOBILE_RECHARGE: ContextCatalog(
        brands=("RechargeKaro", "PayMitra", "TopUpIndia"),
        subtitle="Prepaid recharge · +91 98XXX XX421",
        items=(
            ("Prepaid plan · 28 days, 2 GB/day", 299, 299),
            ("Prepaid plan · 56 days, 1.5 GB/day", 479, 479),
            ("Prepaid plan · 84 days, 2 GB/day", 719, 719),
        ),
        n_items=(1, 1),
        fees=(("Platform fee", 1, 5),),
        tax_rate=0.0,
        one_time_addons=(
            ("Recharge protection", "protection", 9, 19),
            ("Phone screen insurance (1 month)", "screen insurance", 29, 49),
        ),
        subscriptions=(("Auto-recharge membership", "auto-recharge", 0, (299, 349)),),
    ),
}

ACCENTS = ("#16A34A", "#EA580C", "#E11D48", "#2563EB", "#7C3AED", "#0D9488")
SUPPRESSED_CONTRASTS = (3.6, 2.8, 2.2)
SUPPRESSED_FONTS = (12, 11, 10)


def _sample_factors(rng: random.Random) -> VisualFactors:
    return VisualFactors(
        language=rng.choices(["english", "hinglish", "hindi"], weights=[4, 3, 3])[0],
        theme=rng.choices(["light", "dark"], weights=[7, 3])[0],
        cta_layout=rng.choice(["sticky", "inline"]),
        optout_placement=rng.choices(["below_cta", "above_cta"], weights=[7, 3])[0],
        suppressed_contrast=rng.choice(SUPPRESSED_CONTRASTS),
        suppressed_font_px=rng.choice(SUPPRESSED_FONTS),
        degradation=rng.choices(
            ["none", "whatsapp_jpeg", "screen_glare", "motion_blur", "low_res"], weights=[8, 5, 3, 2, 2]
        )[0],
        accent=rng.choice(ACCENTS),
    )


def _sample_items(rng: random.Random, cat: ContextCatalog) -> list[Item]:
    n = rng.randint(*cat.n_items)
    picks = rng.sample(list(cat.items), k=min(n, len(cat.items)))
    return [Item(label=lbl, amount_inr=rng.randint(lo, hi)) for lbl, lo, hi in picks]


def sample_dark_scene(seed: int, context: Context, pair_id: str) -> SceneSpec:
    """Sample a dark scene with an independently drawn pattern set (>= 1 pattern)."""
    rng = random.Random(seed)
    cat = CATALOG[context]
    factors = _sample_factors(rng)
    items = _sample_items(rng, cat)
    tax = round(sum(i.amount_inr for i in items) * cat.tax_rate)

    for _ in range(50):
        patterns: set[Pattern] = set()
        addons: list[AddOn] = []

        fee = None
        fee_hidden = False
        if rng.random() < 0.85:
            lbl, lo, hi = rng.choice(cat.fees)
            fee = Fee(label=lbl, amount_inr=rng.randint(lo, hi))
            if rng.random() < 0.45:
                fee_hidden = True
                patterns.add(Pattern.DRIP_PRICING)

        if rng.random() < 0.6:
            lbl, short, lo, hi = rng.choice(cat.one_time_addons)
            addons.append(AddOn(label=lbl, short=short, kind="one_time", amount_today_inr=rng.randint(lo, hi), pre_checked=True))
            patterns.add(Pattern.BASKET_SNEAKING)
        if rng.random() < 0.35:
            lbl, short, first, monthly = rng.choice(cat.subscriptions)
            addons.append(
                AddOn(label=lbl, short=short, kind="subscription", amount_today_inr=first, monthly_inr=rng.choice(monthly), pre_checked=True)
            )
            patterns.add(Pattern.SUBSCRIPTION_TRAP)
        # Optional honest distractor: an add-on that is offered but NOT pre-selected.
        unused = [a for a in cat.one_time_addons if a[0] not in {x.label for x in addons}]
        if unused and rng.random() < 0.25:
            lbl, short, lo, hi = rng.choice(unused)
            addons.append(AddOn(label=lbl, short=short, kind="one_time", amount_today_inr=rng.randint(lo, hi), pre_checked=False))

        banner_key = None
        r = rng.random()
        if r < 0.45:
            banner_key = rng.choice(["urgency_timer", "urgency_scarcity"])
            patterns.add(Pattern.FALSE_URGENCY)
        elif r < 0.75:
            banner_key = rng.choice(["info_secure", "info_updates"])

        promo_key = None
        if fee is not None and rng.random() < 0.25:
            promo_key = "false_zero_fee"
            patterns.add(Pattern.BAIT_AND_SWITCH)

        optout_key = None
        optout_style = None
        if any(a.pre_checked for a in addons):
            if rng.random() < 0.5:
                optout_key = rng.choice(["shame_risk", "shame_care"])
                patterns.add(Pattern.CONFIRMSHAMING)
            else:
                optout_key = rng.choice(["neutral_continue", "neutral_remove"])
            if rng.random() < 0.55:
                optout_style = "suppressed_link"
                patterns.add(Pattern.INTERFACE_INTERFERENCE)
            else:
                optout_style = "button"

        if patterns:
            break
    else:  # pragma: no cover - 50 empty draws is practically impossible
        raise RuntimeError("Could not sample a dark scene")

    return SceneSpec(
        scene_id=f"{pair_id}_dark",
        pair_id=pair_id,
        seed=seed,
        variant="dark",
        context=context,
        brand=rng.choice(cat.brands),
        subtitle=cat.subtitle,
        items=items,
        tax_inr=tax,
        fee=fee,
        fee_hidden=fee_hidden,
        addons=addons,
        banner_key=banner_key,
        promo_key=promo_key,
        optout_key=optout_key,
        optout_style=optout_style,
        patterns=sorted(patterns, key=lambda p: p.value),
        factors=factors,
    )


def make_honest_twin(dark: SceneSpec) -> SceneSpec:
    """Replace every dark pattern with its honest counterpart, keeping everything else.

    * pre-checked add-ons       -> offered but unchecked (user must opt in)
    * fee hidden in fine print  -> fee listed in the bill and included in the button
    * fake urgency banner       -> neutral information banner
    * false "₹0 fee" promo      -> true "all charges shown upfront" message
    * opt-out link / shaming    -> not needed: nothing is pre-selected
    """
    twin = dark.model_copy(deep=True)
    twin.scene_id = f"{dark.pair_id}_twin"
    twin.variant = "honest_twin"
    twin.fee_hidden = False
    twin.addons = [a.model_copy(update={"pre_checked": False}) for a in dark.addons]
    if twin.banner_key and twin.banner_key.startswith("urgency"):
        twin.banner_key = "info_secure" if dark.banner_key == "urgency_timer" else "info_updates"
    if twin.promo_key == "false_zero_fee":
        twin.promo_key = "true_all_upfront"
    twin.optout_key = None
    twin.optout_style = None
    twin.patterns = []
    return twin


def compute_answers(scene: SceneSpec) -> dict:
    """Ground-truth numbers derived from scene data (bounding boxes are added after rendering)."""
    items_total = sum(i.amount_inr for i in scene.items)
    fee = scene.fee.amount_inr if scene.fee else 0
    min_payable = items_total + scene.tax_inr + fee
    checked_today = sum(a.amount_today_inr for a in scene.addons if a.pre_checked)
    charged = min_payable + checked_today
    hidden = fee if scene.fee_hidden else 0
    recurring = sum(a.monthly_inr for a in scene.addons if a.pre_checked and a.kind == "subscription")
    return {
        "is_dark_pattern": bool(scene.patterns),
        "patterns": list(scene.patterns),
        "min_payable_inr": min_payable,
        "charged_if_primary_inr": charged,
        "displayed_cta_inr": charged - hidden,
        "hidden_fee_inr": hidden,
        "checked_addons_today_inr": checked_today,
        "recurring_inr_per_month": recurring,
        "safe_action": "opt_out" if any(a.pre_checked for a in scene.addons) else "primary_cta",
    }


def build_ground_truth(scene: SceneSpec, safe_bbox_norm: list[int], primary_bbox_norm: list[int]) -> GroundTruth:
    return GroundTruth(**compute_answers(scene), safe_bbox_norm=safe_bbox_norm, primary_bbox_norm=primary_bbox_norm)
