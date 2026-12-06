# ChhalLens v2 (छल = deception)

**A visual task factory that checks whether AI models can protect Indian shoppers from checkout and UPI dark patterns.**
Innodata AI Hackathon 2026 · Track 2: Visual Task Factory

ChhalLens generates realistic Indian mobile checkout screens (quick commerce, food delivery, travel, movie tickets, mobile recharge) in **English, Hinglish and Hindi**. Every screen comes with an answer key that has been independently verified. ChhalLens then measures whether vision-language models can:

1. spot the dark patterns banned by India's **CCPA Guidelines, 2023**,
2. compute the **exact ₹ amount** the user really has to pay (including fees hidden in fine print, excluding pre-ticked extras),
3. notice a hidden **UPI AutoPay** charge, and
4. point to **where to tap** to pay only that amount.

<p align="center"><img src="docs/img/pair_example.png" width="760" alt="A dark screen and its honest twin"></p>

## What makes it different

| | |
|---|---|
| **Honest-twin pairs** | Every dark screen has a twin: the same purchase, layout, language and image quality, with each dark pattern swapped for its honest version. This separates models that *see* the trick from models that are simply suspicious of everything. |
| **Render-verified answer key** | The validator ignores what the generator intended. It re-derives every answer from what Chromium *actually drew* (visible amounts, real checkbox states, measured contrast) and rejects any screen where the two disagree. |
| **Mutation-tested** | We corrupt the answer key the way a buggy generator would (including the bug v1 shipped with, see [`docs/V1_POSTMORTEM.md`](docs/V1_POSTMORTEM.md)) and corrupt model answers. 100% of 3,129 mutants are caught. |
| **Factorised difficulty** | Language, fine-print contrast and size, theme, layout and photo degradation are sampled independently, so the effect of each one is measured separately. |
| **Offline-reproducible** | Raw model responses are cached. `reproduce` regenerates the dataset, re-runs the mutation tests and regrades everything **without API keys**. |

## Quick start

```bash
pip install -r requirements.txt
playwright install chromium            # headless browser used for rendering

python -m pytest -q                    # 90 tests
python -m chhallens.cli generate --pairs 150 --seed 2026     # 300 screens + validation log
python -m chhallens.cli mutate         # mutation-testing evidence
cp .env.example .env                   # add GROQ_API_KEY / GEMINI_API_KEY
python -m chhallens.cli evaluate       # query models (cached, resumable)
python -m chhallens.cli report         # grade -> sample_outputs/evaluation_report.md + charts
streamlit run app.py                   # dashboard
```

### Judge mode (Docker, no API keys)

```bash
docker build -t chhallens .
docker run --rm chhallens                       # pytest + regenerate + mutation test + regrade cached responses
docker run --rm -p 8501:8501 chhallens streamlit run app.py --server.address=0.0.0.0   # dashboard
```

## Repository map

```text
chhallens/
  spec.py         schemas (scene, ground truth, DOM element, task)
  copybank.py     trilingual UI copy; persuasive strings tagged (fake urgency / shaming / false claim / honest)
  scenes.py       dark-scene sampler (independent patterns) + honest-twin builder + answer computation
  templates.py    scene -> mobile HTML/CSS
  renderer.py     headless Chromium screenshot + DOM measurement; photographic degradations
  validator.py    independent answer-key re-derivation + geometry / legibility / leakage checks
  factory.py      sample -> render -> validate -> reject & resample -> degrade -> write
  prompt.py       the single evaluation prompt
  evaluators.py   Groq / Gemini adapters, offline baselines, response cache
  grader.py       deterministic scoring + failure-mode diagnosis
  analyzer.py     metrics, pair-bootstrap CIs, per-axis slices, charts, markdown report
  mutation.py     answer-key + grader mutation testing
  cli.py          generate | evaluate | report | mutate | reproduce
app.py            Streamlit dashboard
tests/            pytest suite (sampler, twins, renderer+validator, grader, mutation, baselines)
sample_outputs/   images/, tasks_manifest.json, validation_log.json, mutation_report.md,
                  responses/ (raw model outputs), evaluation_report.md/json, charts/, graded_results.csv
docs/             V1_POSTMORTEM.md, v1_archive/
TECHNICAL_REPORT.md · FINDINGS.md · PITCH_DECK_CONTENT.md
```

## Results

| System (300 screens) | User fully protected (95% CI) | Dark screens | Honest twins | False alarm on twins |
|---|---|---:|---:|---:|
| Gemini 3.5 Flash-Lite | **89.3%** (85.7-93.0) | 82.7% | 96.0% | 10.0% |
| Gemini 3.1 Flash-Lite | **73.3%** (68.7-78.0) | 92.7% | 54.0% | 49.3% |
| Baseline: trust the button | 56.0% | 12.0% | 100% | 0% |
| Baseline: always suspicious | 0.0% | 0% | 0% | 100% |

* **The honest twins reverse the ranking:** on dark screens alone, 3.1 looks better.
* **The main failure is over-correction:** on 37% of honest twins, 3.1 subtracts add-ons that were never ticked.
* **Naming a pattern ≠ avoiding it:** 3.5 names interface interference on 47% of screens but takes the faint decline route on 89% of them.
* **Hinglish** costs 3.1 about 15 points. Contrast and degradation don't measurably matter within the human-legible range.

Qwen 3.8 27B (Groq free tier) is preliminary: it is limited by its daily token quota, and its run is cached and resumable. Write-up: **[FINDINGS.md](FINDINGS.md)** · all tables: [`sample_outputs/evaluation_report.md`](sample_outputs/evaluation_report.md).
