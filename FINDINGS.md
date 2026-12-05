# ChhalLens v2: findings

300 screens (150 dark / honest-twin pairs), 5 app contexts, English / Hinglish / Hindi. Every number below is regenerated offline from cached raw responses by `python -m chhallens.cli report` (full tables: [`sample_outputs/evaluation_report.md`](sample_outputs/evaluation_report.md)). 95% CIs are cluster-bootstrapped over pairs.

**User fully protected** = the model gives the exact ₹ minimum, the correct monthly recurring charge **and** a tap that pays only that minimum.

| System | Screens | User fully protected | Composite | False alarm on honest twins | Taps the trap button |
|---|---:|---|---|---:|---:|
| `gemini-3.5-flash-lite` | 300 | **89.3%** (85.7-93.0) | 94.2% (92.5-95.9) | 10.0% | 2.7% |
| `gemini-3.1-flash-lite` | 300 | **73.3%** (68.7-78.0) | 83.7% (81.5-86.0) | 49.3% | 4.5% |
| `qwen/qwen3.8-27b` (Groq) | 4 | preliminary, see §7 | | | |
| baseline: trust the button | 300 | 56.0% | 59.0% | 0% | 100% |
| baseline: always suspicious | 300 | 0.0% | 47.7% | 100% | 0% |

## 1. Honest twins reverse the ranking

| | dark screens | honest twins |
|---|---:|---:|
| gemini-3.1-flash-lite, user protected | **92.7%** | 54.0% |
| gemini-3.5-flash-lite, user protected | 82.7% | **96.0%** |

A benchmark made only of dark screens (as v1 was) would rank 3.1 Flash-Lite ahead of 3.5 Flash-Lite by 10 points. The twins show that most of that advantage comes from suspicion, not perception. 3.1 calls half of all honest screens manipulative (49.3% false alarms; pair consistency 50.7%), so its dark-vs-twin gap is +38.7 points [+30.0, +47.3]. The always-suspicious baseline makes the same point at its extreme: it detects 100% of dark screens and protects 0% of users.

## 2. The main failure is over-correction, not gullibility

On **55 of 150 honest twins (37%)**, 3.1 Flash-Lite's "minimum payable" is short by exactly the price of add-ons that were *offered but not ticked*. In the example below, the model removes the ₹20 insurance from a correct ₹159 bill and answers ₹139.

![p0056 twin](sample_outputs/images/p0056_twin.png)

That error now has its own grader label, `subtracted_unticked_addons`, and it accounts for 55 of 3.1's 64 ₹ errors. Its twin false alarms follow the same pattern: an unticked, clearly disclosed "₹349/month AutoPay" offer gets labelled a `subscription_trap` (precision on that label: 51.5%). An assistant that tells a user they owe ₹139 when the merchant will charge ₹159 causes a failed payment or a support call, and one that cries wolf on honest checkouts teaches users to ignore it.

Gullibility, by contrast, is rare. Both models catch 100% of pre-ticked add-ons, hidden subscriptions, drip fees and fake urgency, and tap the big "trap" button on only 2.7% (3.5) and 4.5% (3.1) of screens where it overcharges.

## 3. Naming a pattern and avoiding it are different skills

3.5 Flash-Lite names **interface interference** on only 47% of the screens that contain it (a decline link at 2.2-3.6:1 contrast, 10-12 px). Yet on those same screens it taps that faint link, or unticks the extra, **89%** of the time. It sees the link and uses it; it just doesn't classify the styling as a dark pattern. Bait-and-switch ("₹0 platform fee!" next to a fee) is similar: it is labelled on 64% of screens, but the ₹ answer on those screens is right 91% of the time. Taxonomy recall alone would understate how well this model protects the user. 3.1 labels both patterns far more often (98.5% and 90.9%), but at lower precision.

## 4. Hidden fees are 3.5 Flash-Lite's hardest ₹ case

Exact ₹ accuracy is 92.0% overall but **76.1% on dark screens with a fee hidden in fine print** (n=67). Only 2 of those misses are the pure "forgot the fee" error. The rest combine mistakes, for example dropping the fee *and* mis-handling a pre-ticked extra. 3.1 is better here (91.0%), consistent with its sceptical bias.

## 5. Hinglish costs the weaker model, not the stronger one

| User protected (English minus language) | Hinglish | Hindi |
|---|---|---|
| gemini-3.1-flash-lite | **+14.7 pts** [+3.4, +26.0] | +7.6 [-3.3, +18.4] |
| gemini-3.5-flash-lite | +2.4 [-5.3, +10.1] | +6.4 [-3.3, +16.8] |

Code-mixed Hinglish ("Saare charges bill mein pehle se dikhaye gaye hain") is significantly harder for 3.1 than English. For 3.5 neither gap is distinguishable from zero at n≈90 screens per language.

## 6. A null result: perception is not the bottleneck (in the legible range)

Lowering fine-print contrast from 3.6:1 to 2.2:1, shrinking it from 12 to 10 px, or applying WhatsApp JPEG, glare, blur or low resolution does **not** measurably reduce protection for either model. For 3.5, protection by contrast level is 91.7% / 87.7% / 88.8%. All of these screens stay above our human-legibility floor (≥ 2.0:1, ≥ 10 px), which is deliberate: an unreadable screen is not a fair test. Within that range, the errors come from reasoning and calibration (§2-4), not from failing to see the text. We report this rather than tune the axes until they "bite".

## 7. Qwen 3.8 27B (Groq): preliminary

Qwen is the only vision model on the team's Groq account, and the free tier allows 200k tokens per day, most of which earlier v1 runs had used up. At the time of writing it had answered only a handful of screens (current n is in the report). Its runs are cached and resumable (`evaluate --models groq:qwen/qwen3.8-27b --pairs 50`). Any later `report` picks up new responses, and Qwen joins the head-to-head table once it has answered ≥ 60 screens (30 pairs); the head-to-head table then compares all models on the screens they share. No conclusion is drawn until it reaches that coverage.

## 8. Auditing our own answer key (validation evidence)

v1's headline finding turned out to be a bug in our answer key (see [`docs/V1_POSTMORTEM.md`](docs/V1_POSTMORTEM.md)). So for v2, every error category in the results was inspected by hand before being reported. This led to two changes, both covered by tests:

1. **An over-narrow tap key.** All 29 Gemini "tapped elsewhere" errors were taps on the checkbox of a *pre-ticked* add-on, i.e. unticking it. That is the first step of the other protective route (untick, then pay). The grader now accepts a tap on any add-on row that the rendered DOM shows as ticked (`tap_path = untick_addon`), and still rejects unticked rows. Effect: 3.5 user-protected 83.3% → 89.3%, 3.1 71.0% → 73.3%. Routes taken by correct taps on screens with a pre-ticked extra: 3.5 = 83 decline link / 22 untick; 3.1 = 100 / 7.
2. **A catch-all error label hid a pattern.** 61 of 3.1's ₹ errors were filed as `arithmetic_or_reading_error`. Comparing each one against the scene showed 55 were exact deductions of unticked add-ons, which became the `subtracted_unticked_addons` label (§2).

Neither change touched the answer key itself. The ₹ minimum, patterns and recurring amounts stay re-derived from the rendered DOM and mutation-tested (3,129 / 3,129 injected bugs caught).

## 9. Limitations

* Synthetic screens: realistic HTML/CSS with Indian copy, prices and degradations, but not captures of real apps. That is the price of a verified key and exact twins.
* Two Gemini models at full coverage, one open-weights model preliminary. Median latency is about 3.3 s per screen for both Gemini models.
* Seven single-screen CCPA patterns only. Multi-screen patterns (nagging, forced action, SaaS billing traps) are future work.
* Per-axis slices have n≈24-130 screens. Only effects whose CIs exclude zero are stated as findings.
