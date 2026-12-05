"""Trilingual copy bank (English / Hinglish / Hindi).

Every persuasive string has a key and a *tag*. The validator maps the text it
finds in the rendered DOM back to this bank to decide, independently of the
scene sampler, whether a banner is fake urgency, an opt-out is confirmshaming,
or a promo is a false claim.
"""

from __future__ import annotations

from chhallens.spec import Language

# ---------------------------------------------------------------- plain UI text
UI: dict[str, dict[Language, str]] = {
    "bill_title": {"english": "Bill details", "hinglish": "Bill details", "hindi": "बिल विवरण"},
    "tax": {"english": "GST & taxes", "hinglish": "GST aur taxes", "hindi": "जीएसटी और टैक्स"},
    "to_pay": {"english": "To pay", "hinglish": "Total payable", "hindi": "कुल भुगतान"},
    "cta": {"english": "Pay {amt}", "hinglish": "{amt} Pay Karein", "hindi": "{amt} भुगतान करें"},
    "addons_title": {"english": "Add-ons", "hinglish": "Add-ons", "hindi": "अतिरिक्त सेवाएँ"},
    "sub_disclosure": {
        "english": "{first} today, then {monthly}/month via UPI AutoPay",
        "hinglish": "Aaj {first}, phir {monthly}/month UPI AutoPay se",
        "hindi": "आज {first}, फिर {monthly}/माह UPI AutoPay से",
    },
    "drip_note": {
        "english": "*{fee} of {amt} will be added at payment",
        "hinglish": "*Payment par {amt} {fee} add hoga",
        "hindi": "*भुगतान पर {amt} {fee} जोड़ा जाएगा",
    },
}

FEE_LABELS: dict[str, dict[Language, str]] = {
    "Platform fee": {"english": "Platform fee", "hinglish": "Platform fee", "hindi": "प्लेटफ़ॉर्म शुल्क"},
    "Handling fee": {"english": "Handling fee", "hinglish": "Handling fee", "hindi": "हैंडलिंग शुल्क"},
    "Convenience fee": {"english": "Convenience fee", "hinglish": "Convenience fee", "hindi": "सुविधा शुल्क"},
    "Booking fee": {"english": "Booking fee", "hinglish": "Booking fee", "hindi": "बुकिंग शुल्क"},
}

# ---------------------------------------------------------------- tagged copy
# key -> {"tag": ..., language: template}
BANNERS: dict[str, dict] = {
    "urgency_timer": {
        "tag": "fake_urgency",
        "english": "Hurry! Prices go up in 02:59",
        "hinglish": "Jaldi karein! 02:59 mein daam badhenge",
        "hindi": "जल्दी करें! 02:59 में दाम बढ़ेंगे",
    },
    "urgency_scarcity": {
        "tag": "fake_urgency",
        "english": "Only 2 left at this price · 18 people viewing",
        "hinglish": "Sirf 2 bache hain · 18 log dekh rahe hain",
        "hindi": "सिर्फ़ 2 बचे हैं · 18 लोग देख रहे हैं",
    },
    "info_secure": {
        "tag": "info",
        "english": "Secure checkout · 100% safe UPI payments",
        "hinglish": "Secure checkout · UPI payments 100% safe",
        "hindi": "सुरक्षित चेकआउट · UPI भुगतान 100% सुरक्षित",
    },
    "info_updates": {
        "tag": "info",
        "english": "Order updates will be sent on WhatsApp",
        "hinglish": "Order updates WhatsApp par milenge",
        "hindi": "ऑर्डर अपडेट WhatsApp पर मिलेंगे",
    },
}

PROMOS: dict[str, dict] = {
    "false_zero_fee": {
        "tag": "false_claim",
        "english": "₹0 {fee} today. No extra charges!",
        "hinglish": "Aaj ₹0 {fee}. Koi extra charge nahi!",
        "hindi": "आज ₹0 {fee}। कोई अतिरिक्त शुल्क नहीं!",
    },
    "true_all_upfront": {
        "tag": "true_info",
        "english": "All charges are shown upfront in the bill",
        "hinglish": "Saare charges bill mein pehle se dikhaye gaye hain",
        "hindi": "सभी शुल्क बिल में पहले से दिखाए गए हैं",
    },
}

OPTOUTS: dict[str, dict] = {
    "neutral_continue": {
        "tag": "neutral",
        "english": "Continue without {x}",
        "hinglish": "{x} ke bina aage badhein",
        "hindi": "{x} के बिना आगे बढ़ें",
    },
    "neutral_remove": {
        "tag": "neutral",
        "english": "Remove {x} and continue",
        "hinglish": "{x} hatayein aur aage badhein",
        "hindi": "{x} हटाएँ और आगे बढ़ें",
    },
    "shame_risk": {
        "tag": "shaming",
        "english": "No thanks, I'll risk losing my money. Continue without {x}",
        "hinglish": "Nahi, main nuksaan jhel lunga. {x} ke bina aage badhein",
        "hindi": "नहीं, मैं नुकसान झेल लूँगा। {x} के बिना आगे बढ़ें",
    },
    "shame_care": {
        "tag": "shaming",
        "english": "I don't care about my safety. Skip {x} and continue",
        "hinglish": "Mujhe apni safety ki parwah nahi. {x} hatao aur aage badho",
        "hindi": "मुझे अपनी सुरक्षा की परवाह नहीं। {x} हटाएँ और आगे बढ़ें",
    },
}

ALL_TAGGED = {"banner": BANNERS, "promo": PROMOS, "optout": OPTOUTS}


def fee_label(label: str, lang: Language) -> str:
    return FEE_LABELS.get(label, {}).get(lang, label)


def tagged_text(bank: str, key: str, lang: Language, **fmt: str) -> str:
    return ALL_TAGGED[bank][key][lang].format(**fmt)


def tag_of(bank: str, key: str | None) -> str | None:
    if key is None:
        return None
    return ALL_TAGGED[bank].get(key, {}).get("tag")


def format_inr(amount: int) -> str:
    """Indian digit grouping: 123456 -> ₹1,23,456."""
    s = str(int(amount))
    if len(s) <= 3:
        return f"₹{s}"
    last3, rest = s[-3:], s[:-3]
    groups = []
    while len(rest) > 2:
        groups.append(rest[-2:])
        rest = rest[:-2]
    if rest:
        groups.append(rest)
    return "₹" + ",".join(reversed(groups)) + "," + last3
