# Demo video: narration script

`ChhalLens_demo.mp4`: 1920×1080, 3:32, Indian-English male neural voice (Microsoft en-IN Prabhat, via edge-tts) with burned-in captions.
To re-record with your own voice, read each block over the matching visual.

## 1. Title slide

Hundreds of millions of Indians pay through UPI and app checkouts every day. Many of those screens hide fees in grey fine print, pre-tick insurance, or turn a ₹0 trial into a monthly AutoPay. India's CCPA banned these dark patterns in 2023. ChhalLens is a visual task factory that tests whether AI vision models can protect shoppers from them.

## 2. Dashboard > Pair explorer, pair p0089 (dark screen vs honest twin, model taps)

Each task is a realistic mobile checkout, rendered by headless Chromium in English, Hinglish or Hindi. Every dark screen has an honest twin: the same purchase and layout, with each trick swapped for its honest version. Here the button says ₹756, a hidden ₹5 fee makes it charge ₹761, and a pre-ticked membership starts a ₹349 monthly AutoPay. The honest twin charges exactly ₹724. The model must flag the patterns, give the true minimum, spot the AutoPay and say where to tap. Green is the safe target, red is the trap, and dots are model taps.

## 3. Process-flow slide

The pipeline samples each scene as pure data and renders it. A separate validator then ignores what the generator intended and re-derives the whole answer key from what Chromium actually drew: visible amounts, real checkbox states, measured contrast. Any mismatch is rejected and resampled. Survivors are degraded like WhatsApp forwards before the models see them.

## 4. Dashboard > Validation evidence (rejected candidates, mutation table)

Our own first version shipped with a bug in its answer key, so version two has to prove its key. Mutation testing injects the bugs a generator or grader could have, including that exact one. All 3,129 injected bugs are caught.

## 5. Terminal: live `generate` + `evaluate` on a fresh seed (real run, sped up)

Here is the whole pipeline running on a fresh seed. Four pairs are sampled, rendered and validated, and one candidate is rejected for failing the legibility floor. The baselines and live Gemini calls are then graded into a report.

## 6. Terminal: `pytest` + `reproduce` (what `docker run` executes; real run, sped up)

Judges don't need API keys. The reproduce command that Docker runs re-runs the 90 tests, regenerates screens from the seed with zero answer-key differences, re-runs mutation testing and re-grades every cached model response.

## 7. Dashboard > Model findings

On 300 screens, Gemini 3.5 Flash-Lite fully protects the user 89% of the time and 3.1 Flash-Lite 73%. Simply trusting the button scores 56%, and distrusting everything scores zero.

## 8. Findings slide (honest twins reverse the ranking)

The honest twins reverse the ranking. On dark screens alone, 3.1 looks better. But it calls half of all honest screens manipulative, and on 37% of them it subtracts add-ons that were never ticked, quoting the wrong amount. Gullibility is rare; over-correction is the main failure. Hinglish costs the weaker model about 15 points.

## 9. Deliverables slide with GitHub link

Everything is open and reproducible: the pipeline, 300 validated screens, raw model responses and the full findings, at github.com/adhipatya3552/ChhalLens. Thank you.
