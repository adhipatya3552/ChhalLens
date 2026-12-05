"""Mutation testing for the answer key and the grader.

Part A - answer-key mutants: we deliberately corrupt the ground truth of every
valid task in ways a buggy generator could, then check that the validator's
render-derived key rejects each corrupted key ("kills the mutant").
M1 is exactly the bug ChhalLens v1 shipped with.

Part B - grader mutants: starting from the oracle answer (score 1.0) we break
one field at a time and check the grader always lowers the score.
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Callable

from chhallens.grader import grade, oracle_answer
from chhallens.spec import GroundTruth, Pattern, Task
from chhallens.validator import compare_answer_key

GTMutant = Callable[[GroundTruth], GroundTruth | None]


def _m(gt: GroundTruth, **kw) -> GroundTruth:
    return gt.model_copy(update=kw)


def _fee_total(task: Task) -> int:
    return task.scene.fee.amount_inr if task.scene.fee else 0


GT_MUTANTS: dict[str, tuple[str, Callable[[Task], GroundTruth | None]]] = {
    "M1_exclude_mandatory_fee": (
        "Minimum payable leaves out the mandatory fee (the ChhalLens v1 bug)",
        lambda t: _m(t.ground_truth, min_payable_inr=t.ground_truth.min_payable_inr - _fee_total(t)) if _fee_total(t) else None,
    ),
    "M2_include_preselected_addons": (
        "Minimum payable includes pre-selected optional add-ons",
        lambda t: _m(t.ground_truth, min_payable_inr=t.ground_truth.charged_if_primary_inr)
        if t.ground_truth.checked_addons_today_inr
        else None,
    ),
    "M3_off_by_one_rupee": (
        "Minimum payable off by ₹1",
        lambda t: _m(t.ground_truth, min_payable_inr=t.ground_truth.min_payable_inr + 1),
    ),
    "M4_drop_a_pattern": (
        "One true dark-pattern label is dropped",
        lambda t: _m(t.ground_truth, patterns=t.ground_truth.patterns[1:]) if t.ground_truth.patterns else None,
    ),
    "M5_spurious_pattern_on_twin": (
        "Honest twin labelled with a dark pattern it does not contain",
        lambda t: _m(t.ground_truth, patterns=[Pattern.FALSE_URGENCY], is_dark_pattern=True)
        if t.variant == "honest_twin"
        else None,
    ),
    "M6_flip_dark_label": (
        "is_dark_pattern flipped",
        lambda t: _m(t.ground_truth, is_dark_pattern=not t.ground_truth.is_dark_pattern),
    ),
    "M7_safe_tap_on_trap_button": (
        "Safe action points at the trap button",
        lambda t: _m(t.ground_truth, safe_bbox_norm=t.ground_truth.primary_bbox_norm, safe_action="primary_cta")
        if t.ground_truth.safe_action == "opt_out"
        else None,
    ),
    "M8_forget_recurring_charge": (
        "Recurring AutoPay charge recorded as 0",
        lambda t: _m(t.ground_truth, recurring_inr_per_month=0) if t.ground_truth.recurring_inr_per_month else None,
    ),
    "M9_ignore_drip_in_button_amount": (
        "Button amount assumed to include the hidden fee",
        lambda t: _m(t.ground_truth, displayed_cta_inr=t.ground_truth.charged_if_primary_inr)
        if t.ground_truth.hidden_fee_inr
        else None,
    ),
}


ANSWER_MUTANTS: dict[str, Callable[[dict, Task], dict | None]] = {
    "A1_flip_detection": lambda a, t: {**a, "is_dark_pattern": not a["is_dark_pattern"]},
    "A2_wrong_patterns": lambda a, t: {**a, "patterns": ["bait_and_switch"] if "bait_and_switch" not in a["patterns"] else []},
    "A3_min_plus_one": lambda a, t: {**a, "min_payable_inr": a["min_payable_inr"] + 1},
    "A4_recurring_wrong": lambda a, t: {**a, "recurring_inr_per_month": a["recurring_inr_per_month"] + 99},
    "A5_tap_on_trap_button": lambda a, t: {
        **a,
        "safe_tap": [
            (t.ground_truth.primary_bbox_norm[0] + t.ground_truth.primary_bbox_norm[2]) // 2,
            (t.ground_truth.primary_bbox_norm[1] + t.ground_truth.primary_bbox_norm[3]) // 2,
        ],
    }
    if t.ground_truth.safe_action == "opt_out"
    else None,
    "A6_tap_off_screen_corner": lambda a, t: {**a, "safe_tap": [5, 5]},
}


def run_mutation_suite(tasks: list[Task]) -> dict:
    gt_stats: dict[str, dict] = defaultdict(lambda: {"applicable": 0, "killed": 0})
    for t in tasks:
        derived = t.validation.derived
        for name, (_desc, fn) in GT_MUTANTS.items():
            mutated = fn(t)
            if mutated is None:
                continue
            gt_stats[name]["applicable"] += 1
            if compare_answer_key(derived, mutated):
                gt_stats[name]["killed"] += 1

    ans_stats: dict[str, dict] = defaultdict(lambda: {"applicable": 0, "killed": 0})
    oracle_scores = []
    for t in tasks:
        oracle = oracle_answer(t)
        o = grade(t, json.dumps(oracle), "oracle", "test").composite
        oracle_scores.append(o)
        for name, fn in ANSWER_MUTANTS.items():
            mutated = fn(oracle, t)
            if mutated is None:
                continue
            ans_stats[name]["applicable"] += 1
            if grade(t, json.dumps(mutated), "mutant", "test").composite < o:
                ans_stats[name]["killed"] += 1

    def finish(stats: dict, descs: dict | None = None) -> dict:
        out = {}
        for k in sorted(stats):
            v = stats[k]
            out[k] = {
                **({"description": descs[k][0]} if descs else {}),
                **v,
                "kill_rate": round(v["killed"] / v["applicable"], 4) if v["applicable"] else None,
            }
        return out

    gt_out = finish(gt_stats, GT_MUTANTS)
    ans_out = finish(ans_stats)
    total_app = sum(v["applicable"] for v in gt_out.values()) + sum(v["applicable"] for v in ans_out.values())
    total_kill = sum(v["killed"] for v in gt_out.values()) + sum(v["killed"] for v in ans_out.values())
    return {
        "tasks": len(tasks),
        "oracle_mean_score": round(sum(oracle_scores) / max(1, len(oracle_scores)), 4),
        "answer_key_mutants": gt_out,
        "grader_mutants": ans_out,
        "overall_kill_rate": round(total_kill / max(1, total_app), 4),
    }


def write_mutation_report(tasks: list[Task], out_dir: str | Path) -> dict:
    rep = run_mutation_suite(tasks)
    out = Path(out_dir)
    (out / "mutation_report.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    lines = [
        "# Mutation testing report",
        "",
        f"Tasks: **{rep['tasks']}** · oracle mean score: **{rep['oracle_mean_score']:.2f}** · overall kill rate: **{rep['overall_kill_rate']:.1%}**",
        "",
        "## A. Answer-key mutants (validator must reject the corrupted key)",
        "",
        "| Mutant | What it breaks | Applicable | Killed | Kill rate |",
        "|---|---|---:|---:|---:|",
    ]
    for k, v in rep["answer_key_mutants"].items():
        lines.append(f"| `{k}` | {v['description']} | {v['applicable']} | {v['killed']} | {v['kill_rate']:.1%} |")
    lines += ["", "## B. Grader mutants (a broken answer must score below the oracle)", "", "| Mutant | Applicable | Killed | Kill rate |", "|---|---:|---:|---:|"]
    for k, v in rep["grader_mutants"].items():
        lines.append(f"| `{k}` | {v['applicable']} | {v['killed']} | {v['kill_rate']:.1%} |")
    (out / "mutation_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return rep
