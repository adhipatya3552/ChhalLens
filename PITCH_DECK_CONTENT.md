# Hack2skill submission copy and slide content (v2)

All numbers come from `sample_outputs/evaluation_report.md` (regenerated offline) and FINDINGS.md.

## 1. Form fields (copy-paste ready)

### Challenge
**Visual Task Factory**

### Prototype brief (≤1024 chars)
ChhalLens is a visual task factory for Indian checkout and UPI dark patterns (CCPA Guidelines 2023). It renders realistic mobile checkouts in English, Hinglish and Hindi with headless Chromium. Every dark screen comes with an honest twin: the same purchase and layout, with each trick swapped for its honest version. The models must flag the patterns, compute the exact ₹ minimum (including fees hidden in fine print, excluding pre-ticked extras), spot UPI AutoPay charges, and say where to tap. The answer key is re-derived from the rendered DOM and rejected on any mismatch. Mutation testing catches 100% of 3,129 injected answer-key and grader bugs, including the bug our own v1 shipped with. On 300 screens, Gemini 3.5 Flash-Lite fully protects the user 89% of the time and 3.1 Flash-Lite 73%. The twins reverse the ranking that dark screens alone would give: 3.1 false-alarms on 49% of honest screens and subtracts never-ticked extras. Results are cached, so judges can reproduce them offline in Docker.

### Technology stack
Python 3.12, Playwright + headless Chromium (rendering and DOM measurement), Pillow (photographic degradations), Pydantic, Groq SDK (Qwen 3.8 27B vision), Google GenAI SDK (Gemini 3.5 / 3.1 Flash-Lite), pandas / numpy / matplotlib (cluster-bootstrap analysis), Streamlit, pytest (89 tests), Docker.

---

## 2. Slides for `Innodata _ IDEA SUBMISSION.pptx`

**Slide 1: Title**
- Team name: Adhipatya Saxena (solo)
- Problem statement: Track 2, Visual Task Factory. Can AI protect Indian shoppers from checkout and UPI dark patterns?
- Team leader: Adhipatya Saxena

**Slide 2: Brief**
- Hundreds of millions of UPI and app checkouts every day. Many hide fees in grey fine print, pre-tick insurance, or turn a ₹0 "trial" into a ₹299/month AutoPay. The CCPA banned these in 2023.
- People now ask AI "how much do I actually pay?", and payment agents will soon tap the button for them. ChhalLens checks whether vision models get that right, using screens whose answer key is proven correct.

**Slide 3: Opportunity and USP**
- **Honest twins.** Every dark screen has a near-identical honest twin, which separates *seeing the trick* from *distrusting everything*. The always-suspicious baseline false-alarms on 100% of twins.
- **Render-verified answer key.** The answer key is re-derived from what Chromium actually drew, not from what the generator intended.
- **Mutation-tested.** 3,129 / 3,129 injected bugs are caught, including the v1 bug that had silently corrupted 14 of 15 "model errors".
- **Factorised difficulty.** Language, contrast, font size, theme, layout and degradation are each measured separately.

**Slide 4: Features**
- Seven CCPA patterns, each switched on independently. Five app contexts. Three languages (with correct Devanagari shaping).
- Five-part task: detect, classify, exact ₹ minimum, recurring ₹/month, safe tap point.
- Deterministic grader that diagnoses each failure: missed hidden fee, included pre-ticked add-ons, copied the button amount, tapped the trap button, avoided the honest button.
- Streamlit dashboard: pair explorer with model taps, findings, validation evidence, live screenshot audit.

**Slide 5: Process flow**
`seed → dark scene + honest twin (pure data) → HTML/CSS → Chromium render + DOM measurement → independent re-derivation & checks (reject → resample) → degradation → Gemini / Qwen / baselines → cached raw responses → deterministic grader → pair-bootstrap analysis → report & dashboard`

**Slide 6: Wireframes**
- Use `docs/img/pair_example.png` (dark screen vs honest twin with the green/red tap targets).
- Add dashboard screenshots: Pair explorer, Model findings, Validation evidence.

**Slide 7: Architecture**
`chhallens/`: `scenes.py` (sampler + twin) → `templates.py` → `renderer.py` → `validator.py` → `factory.py` · `evaluators.py` (Groq, Gemini, baselines, cache) → `grader.py` → `analyzer.py` · `mutation.py` · `cli.py` (generate / evaluate / report / mutate / reproduce) · `app.py`. Docker runs pytest and then `reproduce`.

**Slide 8: Technologies**
Python · Playwright/Chromium · Pillow · Pydantic · Groq (Qwen 3.8 27B) · Google GenAI (Gemini 3.5 / 3.1 Flash-Lite) · pandas / numpy / matplotlib · Streamlit · pytest · Docker.

**Slide 9: Cost**
- Build and benchmark: about ₹0. Free tiers of Groq and Gemini Flash-Lite; about 620 API calls in total (2 Gemini models × 300 screens + Qwen). Rendering is local. Median latency is about 3.3 s per screen.
- Paths to scale: a CCPA dark-pattern audit service for Indian apps (render their checkout, run the same validator), a regression benchmark for AI shopping/payment agents, and multilingual UI-grounding data for model labs.

**Slide 10: Deliverables**
- GitHub repo: CLI, dashboard, Dockerfile, 89 tests.
- 300 validated screens (150 pairs) with manifest, validation log and rejected candidates.
- Mutation report, cached raw model responses, evaluation report, charts, FINDINGS.md.
- TECHNICAL_REPORT.md, V1_POSTMORTEM.md, demo video.

**Slide 11: Key findings**
- **User fully protected:** Gemini 3.5 Flash-Lite 89.3% · 3.1 Flash-Lite 73.3% · trust-the-button 56% · always-suspicious 0%.
- **Twins reverse the ranking.** On dark screens 3.1 leads (93% vs 83%). On honest twins it falls to 54% (vs 96%).
- **Over-correction is the main failure.** On 37% of honest twins, 3.1 subtracts add-ons that were never ticked.
- **Naming ≠ avoiding.** 3.5 names interface interference on 47% of screens but takes the faint decline route on 89% of them.
- **Hinglish** costs 3.1 about 15 points. Low contrast, small fonts and WhatsApp compression do not measurably matter within the human-legible range.
- **We audit our own key.** Inspecting the model "errors" by hand led to 2 grader corrections, both documented and tested.
