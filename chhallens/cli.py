"""ChhalLens command line.

    python -m chhallens.cli generate  --pairs 150            # build + validate the benchmark
    python -m chhallens.cli evaluate  --pairs 80              # query Groq / Gemini (cached)
    python -m chhallens.cli report                            # grade cache -> findings + charts (offline)
    python -m chhallens.cli mutate                            # mutation-testing evidence
    python -m chhallens.cli reproduce                         # judge mode: everything offline, no keys
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from chhallens.spec import PROMPT_VERSION


def _log(msg: str) -> None:
    print(msg, flush=True)


def _env_models() -> list[str]:
    specs = []
    if os.getenv("GROQ_API_KEY"):
        specs += [f"groq:{m.strip()}" for m in os.getenv("CHHALLENS_GROQ_MODELS", "qwen/qwen3.8-27b").split(",") if m.strip()]
    if os.getenv("GEMINI_API_KEY"):
        specs += [f"gemini:{m.strip()}" for m in os.getenv("CHHALLENS_GEMINI_MODELS", "gemini-3.5-flash-lite").split(",") if m.strip()]
    return specs


def cmd_generate(a) -> int:
    from chhallens.factory import build_dataset

    out = Path(a.out)
    if out.exists() and a.fresh:
        for sub in ("images", "responses", "charts"):
            shutil.rmtree(out / sub, ignore_errors=True)
    _log(f"Generating {a.pairs} dark/honest pairs (seed {a.seed}) -> {out}")
    tasks = build_dataset(out, a.pairs, a.seed, log=_log)
    meta = {"base_seed": a.seed, "pairs": a.pairs, "tasks": len(tasks), "prompt_version": PROMPT_VERSION,
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    (out / "dataset_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    log = json.loads((out / "validation_log.json").read_text(encoding="utf-8"))
    _log(f"Accepted {len(tasks)} screens; rejected {log['candidate_screens_rejected']} candidates {log['rejections_by_check']}")
    return 0


def _subset(tasks, pairs: int):
    if pairs <= 0:
        return tasks
    keep = sorted({t.pair_id for t in tasks})[:pairs]
    return [t for t in tasks if t.pair_id in set(keep)]


def cmd_evaluate(a) -> int:
    from chhallens.evaluators import BASELINES, build_model, run_model
    from chhallens.factory import load_tasks

    ds = Path(a.dataset)
    tasks = _subset(load_tasks(ds), a.pairs)
    specs = a.models.split(",") if a.models else _env_models()
    _log(f"Evaluating {len(tasks)} screens with baselines + {specs or 'no API models (no keys found)'}")
    for b in BASELINES:
        run_model(b, tasks, ds, log=_log)

    def job(spec: str):
        try:
            m = build_model(spec)
        except Exception as exc:  # noqa: BLE001
            _log(f"  skip {spec}: {exc}")
            return spec, None
        workers = a.workers or (4 if m.provider == "gemini" else 2)
        return spec, run_model(m, tasks, ds, workers=workers, log=_log)

    with ThreadPoolExecutor(max_workers=max(1, len(specs))) as pool:
        for spec, stats in pool.map(job, specs):
            _log(f"  {spec}: {stats}")
    if not a.no_report:
        return cmd_report(a)
    return 0


def cmd_report(a) -> int:
    from chhallens.analyzer import write_report
    from chhallens.evaluators import BASELINES, load_cached, run_model
    from chhallens.factory import load_tasks

    ds = Path(a.dataset)
    tasks = load_tasks(ds)
    for b in BASELINES:
        run_model(b, tasks, ds, log=_log)
    summary = write_report(tasks, load_cached(ds), ds)
    for m, s in sorted(summary.items(), key=lambda kv: -kv[1]["composite"]):
        _log(f"  {m:40s} composite {s['composite']:.1%}  protected {s['protection_rate']:.1%}  "
             f"false-alarm {s['false_alarm_rate_twin']:.1%}  n={s['tasks']}")
    _log(f"Report -> {ds / 'evaluation_report.md'}")
    return 0


def cmd_mutate(a) -> int:
    from chhallens.factory import load_tasks
    from chhallens.mutation import write_mutation_report

    ds = Path(a.dataset)
    rep = write_mutation_report(load_tasks(ds), ds)
    for k, v in {**rep["answer_key_mutants"], **rep["grader_mutants"]}.items():
        _log(f"  {k:36s} killed {v['killed']}/{v['applicable']}")
    _log(f"Overall kill rate {rep['overall_kill_rate']:.1%} -> {ds / 'mutation_report.md'}")
    return 0 if rep["overall_kill_rate"] == 1.0 else 1


def cmd_reproduce(a) -> int:
    """Judge mode. No API keys needed:
    1) regenerate the dataset from its seed and check the answer keys are identical,
    2) re-run mutation testing, 3) re-grade every cached model response."""
    from chhallens.factory import build_dataset, load_tasks

    ds = Path(a.dataset)
    meta = json.loads((ds / "dataset_meta.json").read_text(encoding="utf-8"))
    shipped = {t.task_id: t for t in load_tasks(ds)}
    n = min(meta["pairs"], a.pairs) if a.pairs > 0 else meta["pairs"]
    _log(f"[1/3] Regenerating {n} pairs from seed {meta['base_seed']} and comparing answer keys...")
    tmp = Path(tempfile.mkdtemp(prefix="chhallens_repro_"))
    fresh = build_dataset(tmp, n, meta["base_seed"], log=_log)
    keys = ("is_dark_pattern", "patterns", "min_payable_inr", "charged_if_primary_inr", "displayed_cta_inr",
            "hidden_fee_inr", "recurring_inr_per_month", "safe_action")
    diffs = []
    for t in fresh:
        s = shipped.get(t.task_id)
        if s is None:
            diffs.append(f"{t.task_id} missing from shipped dataset")
            continue
        for k in keys:
            if getattr(t.ground_truth, k) != getattr(s.ground_truth, k):
                diffs.append(f"{t.task_id}.{k}")
    valid = sum(t.validation.passed for t in fresh)
    _log(f"      {len(fresh)} screens regenerated, {valid} passed validation, {len(diffs)} answer-key differences")
    shutil.rmtree(tmp, ignore_errors=True)
    _log("[2/3] Mutation testing...")
    cmd_mutate(a)
    _log("[3/3] Re-grading cached model responses...")
    cmd_report(a)
    ok = not diffs and valid == len(fresh)
    _log("REPRODUCE: PASS" if ok else f"REPRODUCE: FAIL {diffs[:10]}")
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    try:
        from dotenv import load_dotenv

        load_dotenv(Path.cwd() / ".env")
    except Exception:  # noqa: BLE001
        pass
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    p = argparse.ArgumentParser(prog="chhallens", description="ChhalLens v2 - Indian dark-pattern visual task factory")
    sub = p.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("generate", help="build + validate the benchmark")
    g.add_argument("--out", default="sample_outputs")
    g.add_argument("--pairs", type=int, default=150)
    g.add_argument("--seed", type=int, default=2026)
    g.add_argument("--fresh", action="store_true", help="delete old images/responses first")
    g.set_defaults(fn=cmd_generate)

    e = sub.add_parser("evaluate", help="query models (responses are cached)")
    e.add_argument("--dataset", default="sample_outputs")
    e.add_argument("--models", default="", help="comma list, e.g. groq:qwen/qwen3.8-27b,gemini:gemini-3.5-flash-lite")
    e.add_argument("--pairs", type=int, default=0, help="evaluate only the first N pairs (0 = all)")
    e.add_argument("--workers", type=int, default=0)
    e.add_argument("--no-report", action="store_true")
    e.set_defaults(fn=cmd_evaluate)

    r = sub.add_parser("report", help="grade cached responses -> findings (offline)")
    r.add_argument("--dataset", default="sample_outputs")
    r.set_defaults(fn=cmd_report)

    m = sub.add_parser("mutate", help="mutation testing of answer key + grader")
    m.add_argument("--dataset", default="sample_outputs")
    m.set_defaults(fn=cmd_mutate)

    rp = sub.add_parser("reproduce", help="judge mode: regenerate, mutate, regrade - no API keys")
    rp.add_argument("--dataset", default="sample_outputs")
    rp.add_argument("--pairs", type=int, default=0, help="only regenerate the first N pairs (0 = all)")
    rp.set_defaults(fn=cmd_reproduce)

    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    raise SystemExit(main())
