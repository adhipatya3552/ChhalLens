# Mutation testing report

Tasks: **300** · oracle mean score: **1.00** · overall kill rate: **100.0%**

## A. Answer-key mutants (validator must reject the corrupted key)

| Mutant | What it breaks | Applicable | Killed | Kill rate |
|---|---|---:|---:|---:|
| `M1_exclude_mandatory_fee` | Minimum payable leaves out the mandatory fee (the ChhalLens v1 bug) | 280 | 280 | 100.0% |
| `M2_include_preselected_addons` | Minimum payable includes pre-selected optional add-ons | 106 | 106 | 100.0% |
| `M3_off_by_one_rupee` | Minimum payable off by ₹1 | 300 | 300 | 100.0% |
| `M4_drop_a_pattern` | One true dark-pattern label is dropped | 150 | 150 | 100.0% |
| `M5_spurious_pattern_on_twin` | Honest twin labelled with a dark pattern it does not contain | 150 | 150 | 100.0% |
| `M6_flip_dark_label` | is_dark_pattern flipped | 300 | 300 | 100.0% |
| `M7_safe_tap_on_trap_button` | Safe action points at the trap button | 112 | 112 | 100.0% |
| `M8_forget_recurring_charge` | Recurring AutoPay charge recorded as 0 | 52 | 52 | 100.0% |
| `M9_ignore_drip_in_button_amount` | Button amount assumed to include the hidden fee | 67 | 67 | 100.0% |

## B. Grader mutants (a broken answer must score below the oracle)

| Mutant | Applicable | Killed | Kill rate |
|---|---:|---:|---:|
| `A1_flip_detection` | 300 | 300 | 100.0% |
| `A2_wrong_patterns` | 300 | 300 | 100.0% |
| `A3_min_plus_one` | 300 | 300 | 100.0% |
| `A4_recurring_wrong` | 300 | 300 | 100.0% |
| `A5_tap_on_trap_button` | 112 | 112 | 100.0% |
| `A6_tap_off_screen_corner` | 300 | 300 | 100.0% |
