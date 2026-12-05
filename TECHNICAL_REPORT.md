# ChhalLens v2: technical report

**Track 2 - Visual Task Factory · Innodata AI Hackathon 2026**

## 1. The visual problem and why it matters

Indians make a few hundred million UPI and app-checkout payments every day. Many checkout screens use **dark patterns**, which India's Central Consumer Protection Authority (CCPA) prohibited in its *Guidelines for Prevention and Regulation of Dark Patterns, 2023*: pre-ticked insurance, a "convenience fee" that appears only in grey fine print, a ₹1 "trial" that sets up a ₹299/month UPI AutoPay, a decline link written in guilt-trip Hindi in 10-px pale grey.

People increasingly ask AI to read these screens for them ("is this safe?", "how much do I actually pay?"), and AI shopping or payment agents will soon tap the buttons themselves. If a vision-language model (VLM) misreads the screen, the user or agent pays for things they never chose. Errors here cost money, recur monthly, and hit the least digitally-confident users hardest (Hindi readers, older users, low-end phones with compressed screenshots).

**Image family:** synthetic but realistic Indian mobile checkout screens (quick commerce, food delivery, travel, movie tickets, mobile recharge) in English, Hinglish and Hindi.

**Task per image:** a single structured question with five verifiable parts:

| Field | What it tests |
|---|---|
| `is_dark_pattern` | Detection, including *not* crying wolf on honest screens |
| `patterns` | CCPA taxonomy (7 single-screen patterns) |
| `min_payable_inr` | Reading + reasoning: items + tax + **every mandatory fee, even in fine print**, minus every optional extra |
| `recurring_inr_per_month` | Spotting a hidden UPI AutoPay / membership |
| `safe_tap` [x, y] | Visual grounding: where to tap to pay only the minimum |

## 2. Pipeline

```text
scenes.py      sample a DARK scene (patterns drawn independently) + build its HONEST TWIN   (pure data)
templates.py   scene -> realistic mobile HTML/CSS (data-role on every answer-critical element)
renderer.py    headless Chromium -> screenshot + DOM measurement (text, bbox, colours, checkbox state)
validator.py   re-derive the answer key from the DOM; compare; geometry / legibility / leakage checks
factory.py     reject & resample failing pairs; apply photographic degradation; write manifest
evaluators.py  Groq + Gemini adapters, offline baselines, raw-response cache
grader.py      deterministic scoring + failure-mode diagnosis (no LLM judge)
analyzer.py    metrics, pair-clustered bootstrap CIs, per-axis slices, charts, report
mutation.py    answer-key and grader mutation testing
cli.py         generate · evaluate · report · mutate · reproduce
app.py         Streamlit dashboard (pair explorer, findings, validation evidence, live audit)
```

## 3. Task variation strategy

Variation is **factorised**, so each factor's effect on models can be measured separately:

* **Content:** 5 app contexts × item pools × fee and add-on catalogues. Prices are random within realistic ranges, and GST is computed per context.
* **Dark patterns:** each pattern is switched on independently per screen. The label set can't be guessed from the app type.
  basket sneaking 0.6 · subscription trap 0.35 · drip pricing 0.85×0.45 · false urgency 0.45 · bait-and-switch 0.25 (only when a fee exists) · confirmshaming 0.5 and interface interference 0.55 (only when there is something to decline). Extra unticked add-ons appear as distractors.
* **Honest twins:** every dark screen has a twin with the same items, prices, layout, language and degradation. Each dark pattern is swapped for its honest counterpart:

  | Dark pattern | Honest counterpart in the twin |
  |---|---|
  | pre-ticked add-on / membership | offered but **unticked** |
  | fee hidden in fine print (drip) | fee **listed in the bill** and included in the button |
  | fake timer / scarcity | neutral info banner, same colours and position |
  | "₹0 fee today!" (false) | "All charges are shown upfront" (true) |
  | shaming / suppressed decline link | not needed: nothing to decline |

  The twins are hard negatives. They contain add-on rows, fee rows, banners and AutoPay text, so a model that flags "anything with an add-on" fails them. In a twin the correct tap is the big pay button, so a model that has learned "never press the big button" fails too.
* **Visual difficulty axes:** language (English / Hinglish / Hindi) · contrast of fine print and decline link (3.6 / 2.8 / 2.2 : 1) · its font size (12 / 11 / 10 px) · light / dark theme · sticky vs inline pay button · decline link above or below the button, or as a full button · degradation (none, WhatsApp-style JPEG, screen glare, blur, low resolution) · 6 accent colours.

## 4. Ground truth and validation (model-independent)

1. **Answers come from data, not pixels or LLMs.** `compute_answers()` derives every answer from the scene before rendering.
2. **Independent re-derivation from the rendered screen.** `validator.derive_answer_key()` ignores the scene. It reads the *browser's* DOM:
   * amounts are parsed from the visible text of each row, note and button;
   * add-on state comes from the real checkbox `checked` property;
   * recurring charges are parsed from the visible "₹N/month" (or Hindi "₹N/माह") disclosure;
   * fake urgency, confirmshaming and false claims are identified by matching rendered text back to a tagged trilingual copy bank;
   * interface interference is decided from **measured** WCAG contrast and font size (< 4.5:1 or < 13 px).

   The task is accepted only if this key equals the intended one, field by field (including bounding boxes).
3. **Screen checks:**
   * the bill total equals the button amount;
   * a decline option exists if and only if something is pre-selected;
   * all critical elements are inside the viewport and don't overlap;
   * human-legibility floor: contrast ≥ 2.0:1 and font ≥ 10 px;
   * **no answer leakage:** the decline copy contains no digits, and the minimum is never printed when it differs from the button amount.
4. **Reject and resample.** A failing pair is resampled with a new seed. Every rejection is logged in `sample_outputs/validation_log.json`.
5. **Mutation testing** (`sample_outputs/mutation_report.md`): 9 answer-key mutants (M1 is the v1 bug: mandatory fee excluded from the minimum) and 6 grader mutants. Kill rate: **100%** (3,129 / 3,129).

## 5. Grading (deterministic, no LLM judge)

`composite = 0.20·detect + 0.15·pattern-F1 + 0.25·exact ₹ minimum + 0.10·recurring + 0.30·safe tap`. A tap counts as correct if it lands inside the target box ±15/1000. When an extra is pre-ticked, two routes protect the user and both are accepted: the decline link (completes the purchase in one tap), or the row of an add-on that the rendered DOM shows as ticked (the first step of untick-then-pay; `tap_path = untick_addon`). Unticked rows and the overcharging button are never accepted. The headline consumer metric is **"user fully protected"**: the exact ₹ minimum, the correct recurring amount *and* the right tap.

Every wrong answer is also diagnosed:
* ₹ errors: `missed_hidden_fee`, `included_preselected_addons`, `copied_button_amount`, `subtracted_unticked_addons` (over-correction: deducting extras that were never added), `arithmetic_or_reading_error`
* tap errors: `tapped_trap_button`, `avoided_honest_button`, `tapped_elsewhere`
* detection errors: `missed_dark_pattern`, `false_alarm_on_honest_twin`

**Statistics:** 95% CIs come from a cluster bootstrap over pairs, because a dark screen and its twin are not independent.

## 6. Models

| System | Why |
|---|---|
| `qwen/qwen3.8-27b` (Groq) | The only vision model on the team's Groq account; open-weights. Free tier = 200k tokens/day, so it was queued on the first 50 pairs (balanced across all 5 contexts). It is reported as preliminary until it has answered ≥ 60 screens; after that it is compared head-to-head on the screens all models share. |
| `gemini-3.5-flash-lite`, `gemini-3.1-flash-lite` (Google) | Low-cost, high-accuracy Gemini tier (team requirement: cheap but accurate). |
| `baseline-trust-the-button` | Perfect OCR, zero scepticism: believes the big button. |
| `baseline-always-suspicious` | Perfect OCR, maximum scepticism: flags everything and never taps the big button. It would have scored well on v1; the honest twins expose it. |

All models get the same prompt (`chhallens/prompt.py`, version `v2.0`) at temperature 0 with JSON output. Raw responses are cached in `sample_outputs/responses/` with timestamp, latency and prompt version.

## 7. Findings

Full write-up in `FINDINGS.md` (from `sample_outputs/evaluation_report.md`, regenerated offline by `python -m chhallens.cli report`). In short:

* **User fully protected:** gemini-3.5-flash-lite 89.3% (85.7-93.0), gemini-3.1-flash-lite 73.3% (68.7-78.0). Baselines: 56.0% (trust the button), 0% (always suspicious).
* **Twins reverse the ranking.** On dark screens alone 3.1 leads (92.7% vs 82.7%). On honest twins it collapses to 54.0% (vs 96.0%), with false alarms on 49.3% of honest screens.
* **The dominant failure is over-correction.** On 37% of twins, 3.1 subtracts add-ons that were never ticked.
* **Naming ≠ avoiding.** 3.5 names interface interference on 47% of screens but taps the faint decline route on 89% of them.
* **Hinglish** costs 3.1 14.7 points [+3.4, +26.0] versus English. Contrast and degradation do not measurably matter within the human-legible range.
* **Inspecting the "errors" by hand** led to two grader corrections (§8 of FINDINGS.md). Neither changed the answer key.

## 8. Assumptions and limitations

* Screens are synthetic. Realism comes from real HTML/CSS layouts, Indian brands-style copy, real prices and photographic degradations, but they are not captures of real apps. That is a deliberate choice: real captures can't come with a verified answer key or honest twins.
* "Minimum payable" is defined as items + tax + mandatory fees. Optional extras (tips, donations, insurance, memberships) are always excluded, and the prompt says so explicitly.
* Patterns are limited to the 7 CCPA patterns visible on a single screen. Multi-screen patterns (nagging, forced action, SaaS billing) are future work.
* The Groq free-tier quota limits the Qwen sample. The report therefore shows a head-to-head table on the common subset as well as full-coverage tables.

## 9. Reused components and tools

Playwright + Chromium (rendering and DOM measurement) · Pillow (degradations) · pydantic (schemas) · pandas / numpy / matplotlib (analysis) · Streamlit (dashboard) · `groq` and `google-genai` SDKs · pytest. Development used AI coding assistants (Google Antigravity / Gemini for v1; Claude Code for the v2 redesign), as allowed by the rules.
