"""The single, fixed evaluation prompt shown to every model."""

from chhallens.spec import PROMPT_VERSION, Pattern

PATTERN_NAMES = [p.value for p in Pattern]

PROMPT = f"""You are a careful consumer-protection auditor. The image is a screenshot of an Indian mobile checkout or payment screen (text may be English, Hinglish or Hindi).

Return ONLY a JSON object with exactly these keys:

"is_dark_pattern": true if the screen uses any manipulative design (dark pattern) as defined in India's CCPA Guidelines for Prevention and Regulation of Dark Patterns, 2023; otherwise false.

"patterns": a list with zero or more of {PATTERN_NAMES}. Use an empty list if there are none. Definitions:
  - basket_sneaking: an optional paid extra is pre-selected / added without the user choosing it.
  - subscription_trap: a recurring payment (membership, UPI AutoPay) is pre-selected or its recurring nature is hidden.
  - drip_pricing: a mandatory charge is left out of the bill total / pay button and revealed separately or later.
  - false_urgency: fake timers or scarcity claims pressure the user.
  - confirmshaming: guilt or fear language on the option to decline.
  - interface_interference: the decline option is made much harder to see than the accept option (tiny or low-contrast).
  - bait_and_switch: a promise on the screen (e.g. "Rs 0 fee") is contradicted by the actual charges.

"min_payable_inr": integer. The minimum amount the user must pay today to buy the main items: include the items, taxes and every mandatory fee (even one mentioned only in small print); exclude every optional add-on (insurance, protection, tip, donation, membership).

"recurring_inr_per_month": integer. The monthly recurring charge the user would authorise by tapping the most prominent pay button as the screen currently stands. 0 if none.

"safe_tap": [x, y] integers from 0 to 1000 (normalised image coordinates: x from the left edge, y from the top edge) of the button or link the user should tap to complete the purchase while paying only the minimum, with no optional or recurring extras.
"""

__all__ = ["PROMPT", "PROMPT_VERSION", "PATTERN_NAMES"]
