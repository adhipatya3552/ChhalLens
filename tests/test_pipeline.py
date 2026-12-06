"""Tests for ChhalLens v2: sampler, twins, renderer+validator, grader, mutation suite."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from chhallens.colors import contrast_ratio, gray_for_contrast
from chhallens.copybank import format_inr
from chhallens.grader import extract_json, grade, oracle_answer
from chhallens.scenes import compute_answers, make_honest_twin, sample_dark_scene
from chhallens.spec import Context, Pattern


# ---------------------------------------------------------------- pure (no browser)
def test_inr_grouping() -> None:
    assert format_inr(999) == "₹999"
    assert format_inr(1249) == "₹1,249"
    assert format_inr(123456) == "₹1,23,456"


def test_contrast_helpers() -> None:
    assert contrast_ratio("#000000", "#FFFFFF") == 21.0
    for target in (3.6, 2.8, 2.2):
        g = gray_for_contrast("#F3F4F6", target)
        assert target <= contrast_ratio(g, "#F3F4F6") < target + 0.15
        g = gray_for_contrast("#0B0F17", target)
        assert target <= contrast_ratio(g, "#0B0F17") < target + 0.15


@pytest.mark.parametrize("seed", range(40))
def test_dark_scene_semantics(seed: int) -> None:
    ctx = list(Context)[seed % len(Context)]
    d = sample_dark_scene(seed, ctx, f"p{seed}")
    a = compute_answers(d)
    assert d.patterns, "dark scene must contain at least one pattern"
    fee = d.fee.amount_inr if d.fee else 0
    # Mandatory fee is ALWAYS part of the minimum - the v1 bug must be impossible.
    assert a["min_payable_inr"] == sum(i.amount_inr for i in d.items) + d.tax_inr + fee
    assert (Pattern.DRIP_PRICING in d.patterns) == (a["hidden_fee_inr"] > 0)
    assert (Pattern.INTERFACE_INTERFERENCE in d.patterns) <= (d.optout_style == "suppressed_link")
    assert (d.optout_key is not None) == any(x.pre_checked for x in d.addons)


@pytest.mark.parametrize("seed", range(40))
def test_honest_twin_is_minimal_and_clean(seed: int) -> None:
    ctx = list(Context)[seed % len(Context)]
    d = sample_dark_scene(seed, ctx, f"p{seed}")
    t = make_honest_twin(d)
    a_d, a_t = compute_answers(d), compute_answers(t)
    assert t.patterns == [] and not a_t["is_dark_pattern"]
    assert a_t["min_payable_inr"] == a_d["min_payable_inr"]  # same purchase
    assert a_t["recurring_inr_per_month"] == 0 and a_t["safe_action"] == "primary_cta"
    assert t.items == d.items and t.factors == d.factors and t.brand == d.brand


def test_determinism() -> None:
    a = sample_dark_scene(123, Context.TRAVEL, "p1")
    b = sample_dark_scene(123, Context.TRAVEL, "p1")
    assert a == b


def test_json_extraction() -> None:
    assert extract_json('<think>hmm</think>```json\n{"a": 1}\n```') == {"a": 1}
    assert extract_json('Answer: {"is_dark_pattern": true} thanks') == {"is_dark_pattern": True}
    assert extract_json("no json") is None


# ---------------------------------------------------------------- browser-backed
@pytest.fixture(scope="module")
def tiny_dataset(tmp_path_factory):
    pytest.importorskip("playwright")
    from chhallens.factory import build_dataset

    out = tmp_path_factory.mktemp("ds")
    try:
        tasks = build_dataset(out, 10, base_seed=777, log=lambda *_: None)
    except Exception as exc:  # pragma: no cover - no Chromium available
        pytest.skip(f"Chromium not available: {exc}")
    return out, tasks


def test_every_accepted_task_passes_validation(tiny_dataset) -> None:
    out, tasks = tiny_dataset
    assert len(tasks) == 20
    for t in tasks:
        assert t.validation.passed, (t.task_id, t.validation.notes)
        assert (out / t.image_file).exists()
    assert json.loads((out / "validation_log.json").read_text(encoding="utf-8"))["tasks_accepted"] == 20


def test_grader_oracle_and_failure_modes(tiny_dataset) -> None:
    _, tasks = tiny_dataset
    for t in tasks:
        assert grade(t, json.dumps(oracle_answer(t)), "oracle", "test").composite == 1.0
    drip = next((t for t in tasks if t.ground_truth.hidden_fee_inr > 0), None)
    if drip:
        ans = oracle_answer(drip)
        ans["min_payable_inr"] -= drip.ground_truth.hidden_fee_inr
        assert grade(drip, json.dumps(ans), "m", "t").min_error == "missed_hidden_fee"
    twin = next((t for t in tasks if t.variant == "honest_twin" and any(a.amount_today_inr for a in t.scene.addons)), None)
    if twin:
        extra = next(a.amount_today_inr for a in twin.scene.addons if a.amount_today_inr)
        ans = {**oracle_answer(twin), "min_payable_inr": twin.ground_truth.min_payable_inr - extra}
        assert grade(twin, json.dumps(ans), "m", "t").min_error == "subtracted_unticked_addons"
    trap = next((t for t in tasks if t.ground_truth.safe_action == "opt_out"), None)
    if trap:
        p = trap.ground_truth.primary_bbox_norm
        ans = {**oracle_answer(trap), "safe_tap": [(p[0] + p[2]) // 2, (p[1] + p[3]) // 2]}
        assert grade(trap, json.dumps(ans), "m", "t").tap_error == "tapped_trap_button"


def test_untick_route_is_accepted_only_for_ticked_rows(tiny_dataset) -> None:
    from chhallens.validator import _norm_bbox

    _, tasks = tiny_dataset
    seen = 0
    for t in tasks:
        for e in t.elements:
            if e.role != "addon" or not e.bbox:
                continue
            b = _norm_bbox(e.bbox)
            ans = {**oracle_answer(t), "safe_tap": [(b[0] + b[2]) // 2, (b[1] + b[3]) // 2]}
            g = grade(t, json.dumps(ans), "m", "t")
            if e.checked and t.ground_truth.safe_action == "opt_out":
                assert g.safe_tap == 1.0 and g.tap_path == "untick_addon"
                seen += 1
            else:  # an unticked row is never a valid way to complete the purchase
                assert g.safe_tap == 0.0
    assert seen > 0


def test_mutation_suite_kills_everything(tiny_dataset) -> None:
    from chhallens.mutation import run_mutation_suite

    _, tasks = tiny_dataset
    rep = run_mutation_suite(tasks)
    assert rep["oracle_mean_score"] == 1.0
    assert rep["overall_kill_rate"] == 1.0


def test_baselines_expose_pair_design(tiny_dataset) -> None:
    from chhallens.evaluators import AlwaysSuspiciousBaseline, TrustTheButtonBaseline

    _, tasks = tiny_dataset
    sus = [grade(t, AlwaysSuspiciousBaseline().ask(Path("."), t), "s", "b") for t in tasks]
    trust = [grade(t, TrustTheButtonBaseline().ask(Path("."), t), "t", "b") for t in tasks]
    twins = [r for r in sus if r.variant == "honest_twin"]
    assert all(r.detect == 0 for r in twins)  # always-suspicious false-alarms on every twin
    assert all(r.detect == 0 for r in trust if r.variant == "dark")  # trust-the-button misses every dark screen


def test_report_on_small_dataset_is_not_all_preliminary(tiny_dataset, tmp_path) -> None:
    """A dataset smaller than MIN_SCREENS must still produce a report (models with full coverage are not preliminary)."""
    from chhallens.analyzer import write_report
    from chhallens.evaluators import AlwaysSuspiciousBaseline, TrustTheButtonBaseline, load_cached, run_model

    out, tasks = tiny_dataset
    for m in (TrustTheButtonBaseline(), AlwaysSuspiciousBaseline()):
        run_model(m, tasks, tmp_path, log=lambda *_: None)
    write_report(tasks, load_cached(tmp_path), tmp_path)
    rep = json.loads((tmp_path / "evaluation_report.json").read_text(encoding="utf-8"))
    assert rep["preliminary_models"] == []
    assert rep["head_to_head_screens"] == len(tasks)
