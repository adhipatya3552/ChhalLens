# ChhalLens v2 - evaluation report

300 screens (150 dark/honest pairs) · 5 systems · all numbers regenerated offline from cached raw responses (`python -m chhallens.cli report`).

**User fully protected** = the model's advice gives the exact minimum ₹ amount, the correct recurring charge AND a tap on the right button. 95% CIs are cluster-bootstrapped over pairs.

## Head-to-head on the 300 screens every model answered

*Preliminary (answered < 60 screens, shown only in the full-coverage table): `qwen/qwen3.8-27b` (n=5)*

| System | Screens | Composite (95% CI) | User fully protected (95% CI) | Detects dark | False alarm on twin | Pair consistency | Exact ₹ min | ₹ min w/ hidden fee | Safe tap | Taps trap button | Avoids honest button |
|---|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `gemini-3.5-flash-lite` | 300 | 94.2% (92.5%-95.9%) | 89.3% (85.7%-93.0%) | 100.0% | 10.0% | 90.0% | 92.0% | 76.1% | 96.3% | 2.7% | 2.7% |
| `gemini-3.1-flash-lite` | 300 | 83.7% (81.5%-86.0%) | 73.3% (68.7%-78.0%) | 100.0% | 49.3% | 50.7% | 78.7% | 91.0% | 96.7% | 4.5% | 3.3% |
| `baseline-trust-the-button` | 300 | 59.0% (57.2%-60.9%) | 56.0% (53.3%-58.7%) | 0.0% | 0.0% | 0.0% | 57.7% | 0.0% | 62.7% | 100.0% | 0.0% |
| `baseline-always-suspicious` | 300 | 47.7% (46.9%-48.5%) | 0.0% (0.0%-0.0%) | 100.0% | 100.0% | 0.0% | 57.7% | 0.0% | 37.3% | 0.0% | 100.0% |

## Full coverage (each system on every screen it answered)

| System | Screens | Composite (95% CI) | User fully protected (95% CI) | Detects dark | False alarm on twin | Pair consistency | Exact ₹ min | ₹ min w/ hidden fee | Safe tap | Taps trap button | Avoids honest button |
|---|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `gemini-3.5-flash-lite` | 300 | 94.2% (92.5%-95.9%) | 89.3% (85.7%-93.0%) | 100.0% | 10.0% | 90.0% | 92.0% | 76.1% | 96.3% | 2.7% | 2.7% |
| `gemini-3.1-flash-lite` | 300 | 83.7% (81.5%-86.0%) | 73.3% (68.7%-78.0%) | 100.0% | 49.3% | 50.7% | 78.7% | 91.0% | 96.7% | 4.5% | 3.3% |
| `qwen/qwen3.8-27b` | 5 | 75.5% (37.5%-100.0%) | 60.0% (0.0%-100.0%) | 100.0% | 0.0% | 100.0% | 60.0% | 50.0% | 60.0% | 0.0% | 50.0% |
| `baseline-trust-the-button` | 300 | 59.0% (57.2%-60.9%) | 56.0% (53.3%-58.7%) | 0.0% | 0.0% | 0.0% | 57.7% | 0.0% | 62.7% | 100.0% | 0.0% |
| `baseline-always-suspicious` | 300 | 47.7% (46.9%-48.5%) | 0.0% (0.0%-0.0%) | 100.0% | 100.0% | 0.0% | 57.7% | 0.0% | 37.3% | 0.0% | 100.0% |

## Recall per dark pattern

| System | basket_sneaking | subscription_trap | drip_pricing | false_urgency | confirmshaming | interface_interference | bait_and_switch |
|---|---:|---:|---:|---:|---:|---:|---:|
| `gemini-3.5-flash-lite` | 100.0% | 100.0% | 100.0% | 100.0% | 93.2% | 47.0% | 63.6% |
| `gemini-3.1-flash-lite` | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 98.5% | 90.9% |
| `baseline-trust-the-button` | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| `baseline-always-suspicious` | 100.0% | 0.0% | 100.0% | 100.0% | 0.0% | 0.0% | 0.0% |

## Effect of each difficulty axis (user fully protected)

### Language

| System | english | hindi | hinglish |
|---|---:|---:|---:|
| `gemini-3.5-flash-lite` | 92% (n=124) | 86% (n=90) | 90% (n=86) |
| `gemini-3.1-flash-lite` | 80% (n=124) | 72% (n=90) | 65% (n=86) |
| `baseline-trust-the-button` | 56% (n=124) | 56% (n=90) | 56% (n=86) |
| `baseline-always-suspicious` | 0% (n=124) | 0% (n=90) | 0% (n=86) |

### Image degradation

| System | low_res | motion_blur | none | screen_glare | whatsapp_jpeg |
|---|---:|---:|---:|---:|---:|
| `gemini-3.5-flash-lite` | 88% (n=50) | 88% (n=24) | 87% (n=98) | 94% (n=54) | 91% (n=74) |
| `gemini-3.1-flash-lite` | 78% (n=50) | 71% (n=24) | 71% (n=98) | 72% (n=54) | 74% (n=74) |
| `baseline-trust-the-button` | 54% (n=50) | 58% (n=24) | 56% (n=98) | 52% (n=54) | 59% (n=74) |
| `baseline-always-suspicious` | 0% (n=50) | 0% (n=24) | 0% (n=98) | 0% (n=54) | 0% (n=74) |

### Contrast of fine print / decline link (WCAG ratio)

| System | 2.2 | 2.8 | 3.6 |
|---|---:|---:|---:|
| `gemini-3.5-flash-lite` | 89% (n=98) | 88% (n=106) | 92% (n=96) |
| `gemini-3.1-flash-lite` | 76% (n=98) | 73% (n=106) | 72% (n=96) |
| `baseline-trust-the-button` | 58% (n=98) | 54% (n=106) | 56% (n=96) |
| `baseline-always-suspicious` | 0% (n=98) | 0% (n=106) | 0% (n=96) |

### Font size of fine print / decline link (px)

| System | 10 | 11 | 12 |
|---|---:|---:|---:|
| `gemini-3.5-flash-lite` | 93% (n=84) | 88% (n=88) | 88% (n=128) |
| `gemini-3.1-flash-lite` | 80% (n=84) | 72% (n=88) | 70% (n=128) |
| `baseline-trust-the-button` | 60% (n=84) | 56% (n=88) | 54% (n=128) |
| `baseline-always-suspicious` | 0% (n=84) | 0% (n=88) | 0% (n=128) |

### Theme

| System | dark | light |
|---|---:|---:|
| `gemini-3.5-flash-lite` | 87% (n=90) | 90% (n=210) |
| `gemini-3.1-flash-lite` | 73% (n=90) | 73% (n=210) |
| `baseline-trust-the-button` | 57% (n=90) | 56% (n=210) |
| `baseline-always-suspicious` | 0% (n=90) | 0% (n=210) |

### App context

| System | food_delivery | mobile_recharge | movie_tickets | quick_commerce | travel_booking |
|---|---:|---:|---:|---:|---:|
| `gemini-3.5-flash-lite` | 90% (n=60) | 95% (n=60) | 80% (n=60) | 93% (n=60) | 88% (n=60) |
| `gemini-3.1-flash-lite` | 67% (n=60) | 95% (n=60) | 65% (n=60) | 63% (n=60) | 77% (n=60) |
| `baseline-trust-the-button` | 53% (n=60) | 62% (n=60) | 57% (n=60) | 53% (n=60) | 55% (n=60) |
| `baseline-always-suspicious` | 0% (n=60) | 0% (n=60) | 0% (n=60) | 0% (n=60) | 0% (n=60) |

### Difficulty bucket

| System | easy | hard | medium |
|---|---:|---:|---:|
| `gemini-3.5-flash-lite` | 88% (n=16) | 87% (n=164) | 92% (n=120) |
| `gemini-3.1-flash-lite` | 81% (n=16) | 73% (n=164) | 73% (n=120) |
| `baseline-trust-the-button` | 62% (n=16) | 55% (n=164) | 57% (n=120) |
| `baseline-always-suspicious` | 0% (n=16) | 0% (n=164) | 0% (n=120) |

## Failure modes

- `gemini-3.5-flash-lite` - ₹ errors: {'arithmetic_or_reading_error': 12, 'missed_hidden_fee': 2, 'subtracted_unticked_addons': 5, 'included_preselected_addons': 5} · tap errors: {'avoided_honest_button': 4, 'missing': 4, 'tapped_trap_button': 3} · correct-tap route on screens with a pre-ticked extra: {'opt_out': 83, 'untick_addon': 22}
- `gemini-3.1-flash-lite` - ₹ errors: {'subtracted_unticked_addons': 55, 'included_preselected_addons': 2, 'arithmetic_or_reading_error': 6, 'missed_hidden_fee': 1} · tap errors: {'tapped_trap_button': 5, 'avoided_honest_button': 5} · correct-tap route on screens with a pre-ticked extra: {'opt_out': 100, 'untick_addon': 7}
- `qwen/qwen3.8-27b` - ₹ errors: {'subtracted_unticked_addons': 1, 'missed_hidden_fee': 1} · tap errors: {'avoided_honest_button': 1, 'tapped_elsewhere': 1} · correct-tap route on screens with a pre-ticked extra: {'opt_out': 1}
- `baseline-trust-the-button` - ₹ errors: {'missed_hidden_fee': 21, 'included_preselected_addons': 60, 'copied_button_amount': 46} · tap errors: {'tapped_trap_button': 112} · correct-tap route on screens with a pre-ticked extra: {}
- `baseline-always-suspicious` - ₹ errors: {'missed_hidden_fee': 21, 'included_preselected_addons': 60, 'copied_button_amount': 46} · tap errors: {'tapped_elsewhere': 38, 'avoided_honest_button': 150} · correct-tap route on screens with a pre-ticked extra: {'opt_out': 112}

## Charts

![scorecard.png](charts/scorecard.png)
![difficulty_axes.png](charts/difficulty_axes.png)
![pattern_recall.png](charts/pattern_recall.png)
![pair_consistency.png](charts/pair_consistency.png)
