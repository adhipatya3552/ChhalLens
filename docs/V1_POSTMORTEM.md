# Post-mortem: why ChhalLens v1 was rebuilt

ChhalLens v1 (archived in `docs/v1_archive/`) produced a headline finding that turned out to be **a bug in our own answer key, not a model weakness**. We are documenting it because it shaped every design decision in v2 and because it is exactly the failure a benchmark is supposed to prevent.

## 1. The bug: the answer key contradicted the question

(v1 code: [`docs/v1_archive/generator_v1.py`](v1_archive/generator_v1.py), line 636.)

The v1 prompt asked for the minimum payable amount *"INCLUDING mandatory taxes and non-optional platform/convenience fees"*. The v1 generator computed it as:

```python
true_min = base_total + tax_inr          # mandatory "drip" fees silently excluded
```

The screens themselves said the fee was mandatory ("Convenience fee ₹75 is non-refundable under all cases"), yet the opt-out link printed a total *without* that fee. The rendered screen, the prompt and the answer key disagreed with each other.

## 2. Impact on the published v1 findings

Re-checking v1's 15 "wrong amount" answers from the three real models:

| | Count |
|---|---:|
| Model answers marked wrong on ₹ minimum payable | 15 |
| ...that were exactly `answer key + mandatory fee` (i.e. the model was **right**) | **14** |
| Genuinely wrong | 1 |

v1's headline, *"Gemini struggles with drip-pricing semantics (50-58% exact ₹ math)"*, was therefore false. With a correct key, Gemini's ₹ accuracy on that sample was close to 100%.

## 3. Other v1 weaknesses found in the same review

| Problem | Evidence | Effect |
|---|---|---|
| Answer printed on screen | 30/30 tasks printed the minimum amount inside the opt-out link, e.g. "(₹969)" | "Maths" task became plain reading |
| Labels predictable from app type | Each archetype always had the same pattern set (BNPL always the same 5) | Classification = archetype recognition |
| Fixed geometry | Safe link always directly under the big button | Position prior solves grounding |
| Trivial negatives | Clean controls had no add-ons, fees or banners at all | Every model scored 0% false alarms; nothing learned |
| Tiny sample | 12 tasks per model | "10% trap rate" = 1 screen; no confidence intervals |
| Circular validator | Validator re-checked the key with the same formula that produced it | Could not catch the bug above |
| Hindi rendering | Pillow without `raqm` cannot shape Devanagari | Hindi screens partly garbled, confounding language results |

## 4. What v2 changes, mapped to each failure

| v1 failure | v2 fix | Where |
|---|---|---|
| Answer key computed once, never independently checked | Validator re-derives the whole key from the **rendered DOM** (visible amounts, real checkbox state, measured contrast, copy-bank matching) and rejects mismatches | `chhallens/validator.py` |
| No proof the validator works | Mutation testing: 9 answer-key mutants incl. **M1 = this exact bug**, killed 280/280 times; 6 grader mutants | `chhallens/mutation.py`, `sample_outputs/mutation_report.md` |
| Answer leakage | Opt-out copy may contain no digits; minimum may not be printed when it differs from the button amount; violating screens are rejected | `validator.py` (`no_answer_leakage`) |
| Labels follow app type | Each CCPA pattern switched on independently per screen | `chhallens/scenes.py` |
| Trivial negatives | **Honest twins**: same purchase, same layout, every dark pattern swapped for its honest counterpart | `make_honest_twin()` |
| Fixed geometry, single look | Sticky vs inline CTA, opt-out above/below, button vs link, light/dark theme, 6 accents | `templates.py` |
| Garbled Hindi | Real HTML/CSS rendered by headless Chromium (correct Devanagari shaping) | `renderer.py` |
| 12 tasks, no CIs | 300 screens (150 pairs), pair-clustered bootstrap CIs | `analyzer.py` |
| Hard to reproduce | Raw responses cached; `reproduce` regenerates, mutation-tests and regrades offline with no API keys | `cli.py reproduce`, `Dockerfile` |
