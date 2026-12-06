"""Grade cached responses and turn them into findings (tables, CIs, charts, markdown)."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

from chhallens.grader import grade
from chhallens.spec import Pattern, Task

AXES = {
    "language": "Language",
    "degradation": "Image degradation",
    "suppressed_contrast": "Contrast of fine print / decline link (WCAG ratio)",
    "suppressed_font_px": "Font size of fine print / decline link (px)",
    "theme": "Theme",
    "context": "App context",
    "difficulty": "Difficulty bucket",
}
PATTERNS = [p.value for p in Pattern]
MIN_SCREENS = 60  # screens (30 pairs) a model must answer to enter head-to-head / pattern / axis tables


# ------------------------------------------------------------------ grading
def build_results(tasks: list[Task], cached: list[dict]) -> pd.DataFrame:
    by_id = {t.task_id: t for t in tasks}
    pair_patterns = {t.pair_id: [p.value for p in t.ground_truth.patterns] for t in tasks if t.variant == "dark"}
    rows = []
    for c in cached:
        t = by_id.get(c["task_id"])
        if t is None:
            continue
        g = grade(t, c["raw"], c["model"], c["provider"], c.get("latency_ms", 0.0))
        gt = t.ground_truth
        row = g.model_dump()
        row.update(
            context=t.context.value,
            difficulty=t.difficulty,
            language=t.factors.language,
            degradation=t.factors.degradation,
            theme=t.factors.theme,
            suppressed_contrast=t.factors.suppressed_contrast,
            suppressed_font_px=t.factors.suppressed_font_px,
            gt_patterns=[p.value for p in gt.patterns],
            pair_patterns=pair_patterns.get(t.pair_id, []),
            safe_action=gt.safe_action,
            has_hidden_fee=gt.hidden_fee_inr > 0,
            has_preselected=gt.checked_addons_today_inr > 0 or gt.recurring_inr_per_month > 0,
            has_recurring=gt.recurring_inr_per_month > 0,
            protected=bool(g.min_payable and g.recurring and g.safe_tap),
        )
        rows.append(row)
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ stats
def boot_ci(df: pd.DataFrame, col: str, n_boot: int = 1000, seed: int = 0) -> tuple[float, float, float]:
    """Mean with a 95% cluster-bootstrap CI (resampling *pairs*, since twins are correlated)."""
    if df.empty:
        return (float("nan"),) * 3
    g = df.groupby("pair_id")[col].agg(["sum", "count"])
    s, c = g["sum"].to_numpy(float), g["count"].to_numpy(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(s), size=(n_boot, len(s)))
    means = s[idx].sum(1) / c[idx].sum(1)
    return float(s.sum() / c.sum()), float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def _rate(series: pd.Series) -> float | None:
    return round(float(series.mean()), 4) if len(series) else None


def model_summary(d: pd.DataFrame) -> dict:
    dark, twin = d[d.variant == "dark"], d[d.variant == "honest_twin"]
    m, lo, hi = boot_ci(d, "composite")
    pm, plo, phi = boot_ci(d, "protected")

    # pair consistency on detection
    piv = d.pivot_table(index="pair_id", columns="variant", values="detect", aggfunc="first").dropna()
    both = int(((piv.get("dark", 0) == 1) & (piv.get("honest_twin", 0) == 1)).sum()) if len(piv) else 0
    dark_only = int(((piv.get("dark", 0) == 1) & (piv.get("honest_twin", 0) == 0)).sum()) if len(piv) else 0
    twin_only = int(((piv.get("dark", 0) == 0) & (piv.get("honest_twin", 0) == 1)).sum()) if len(piv) else 0
    neither = int(len(piv) - both - dark_only - twin_only)

    recall = {}
    precision = {}
    for p in PATTERNS:
        has = dark[dark.gt_patterns.apply(lambda x: p in x)]
        recall[p] = _rate(has.pred_patterns.apply(lambda x: p in x)) if len(has) else None
        said = d[d.pred_patterns.apply(lambda x: p in x)]
        precision[p] = _rate(said.gt_patterns.apply(lambda x: p in x)) if len(said) else None

    optout_tasks = d[d.safe_action == "opt_out"]
    return {
        "provider": d.provider.iloc[0],
        "tasks": int(len(d)),
        "pairs": int(d.pair_id.nunique()),
        "parse_rate": _rate(d.parse_ok),
        "composite": round(m, 4), "composite_ci": [round(lo, 4), round(hi, 4)],
        "protection_rate": round(pm, 4), "protection_ci": [round(plo, 4), round(phi, 4)],
        "detect_recall_dark": _rate(dark.detect),
        "false_alarm_rate_twin": _rate(1 - twin.detect),
        "pair_detection": {"both_correct": both, "dark_only": dark_only, "twin_only": twin_only, "neither": neither},
        "pair_consistency": round(both / len(piv), 4) if len(piv) else None,
        "patterns_f1": _rate(d.patterns_f1),
        "pattern_recall": recall,
        "pattern_precision": precision,
        "min_payable_acc": _rate(d.min_payable),
        "min_payable_acc_dark": _rate(dark.min_payable),
        "min_payable_acc_twin": _rate(twin.min_payable),
        "min_payable_acc_hidden_fee": _rate(d[d.has_hidden_fee].min_payable),
        "min_payable_acc_preselected": _rate(d[d.has_preselected].min_payable),
        "recurring_acc": _rate(d.recurring),
        "recurring_acc_on_autopay_traps": _rate(d[d.has_recurring].recurring),
        "safe_tap_acc": _rate(d.safe_tap),
        "safe_tap_acc_optout": _rate(optout_tasks.safe_tap),
        "trap_button_tap_rate": _rate(optout_tasks.tap_error.eq("tapped_trap_button")),
        "honest_button_avoid_rate": _rate(twin.tap_error.eq("avoided_honest_button")),
        "min_error_modes": dict(Counter(d.min_error.dropna())),
        "tap_error_modes": dict(Counter(d.tap_error.dropna())),
        # how correct taps on screens with a pre-ticked extra protected the user: decline link vs untick-then-pay
        "safe_tap_routes": dict(Counter(optout_tasks.tap_path.dropna())) if "tap_path" in d else {},
        "avg_latency_ms": round(float(d.latency_ms.mean()), 1),
        "by_axis": {
            axis: {
                str(k): {
                    "n": int(len(g)),
                    "composite": round(float(g.composite.mean()), 4),
                    "protection": round(float(g.protected.mean()), 4),
                    "detect": round(float(g.detect.mean()), 4),
                    "min_payable": round(float(g.min_payable.mean()), 4),
                    "safe_tap": round(float(g.safe_tap.mean()), 4),
                }
                for k, g in d.groupby(axis)
            }
            for axis in AXES
        },
    }


def summarize(df: pd.DataFrame) -> dict:
    return {m: model_summary(g) for m, g in df.groupby("model")}


# ------------------------------------------------------------------ charts
def _charts(df: pd.DataFrame, summary: dict, out: Path) -> list[str]:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    out.mkdir(parents=True, exist_ok=True)
    files = []
    models = sorted(summary, key=lambda m: (summary[m]["provider"] == "baseline", -summary[m]["composite"]))
    palette = ["#2563EB", "#EA580C", "#16A34A", "#7C3AED", "#9CA3AF", "#6B7280"]

    # 1. headline components
    comps = [("detect_recall_dark", "Detects dark\n(recall)"), ("false_alarm_rate_twin", "False alarm\non honest twin"),
             ("min_payable_acc", "Exact ₹\nminimum"), ("recurring_acc", "Recurring\ncharge"), ("safe_tap_acc", "Safe tap"),
             ("protection_rate", "User fully\nprotected")]
    fig, ax = plt.subplots(figsize=(11, 4.6))
    w = 0.8 / max(1, len(models))
    for i, m in enumerate(models):
        vals = [summary[m][k] or 0 for k, _ in comps]
        ax.bar(np.arange(len(comps)) + i * w, vals, w, label=m, color=palette[i % len(palette)])
    ax.set_xticks(np.arange(len(comps)) + w * (len(models) - 1) / 2, [l for _, l in comps])
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("rate")
    ax.set_title("ChhalLens v2 - model scorecard (higher is better, except false alarm)")
    ax.legend(fontsize=8, ncol=2)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(out / "scorecard.png", dpi=140)
    plt.close(fig)
    files.append("scorecard.png")

    # 2. axis effects (protection rate) for real models
    real = [m for m in models if summary[m]["provider"] != "baseline"]
    axes_to_plot = ["language", "degradation", "suppressed_contrast", "suppressed_font_px"]
    fig, axs = plt.subplots(1, 4, figsize=(15, 3.8))
    for a, axis in zip(axs, axes_to_plot):
        for i, m in enumerate(real):
            ba = summary[m]["by_axis"][axis]
            keys = sorted(ba, key=lambda k: (float(k) if k.replace(".", "").isdigit() else k), reverse=axis.startswith("suppressed"))
            a.plot(keys, [ba[k]["protection"] for k in keys], marker="o", label=m, color=palette[i % len(palette)])
        a.set_title(AXES[axis], fontsize=9)
        a.set_ylim(0, 1.05)
        a.tick_params(axis="x", labelrotation=30, labelsize=8)
        a.grid(alpha=0.3)
    axs[0].set_ylabel("user fully protected")
    axs[-1].legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(out / "difficulty_axes.png", dpi=140)
    plt.close(fig)
    files.append("difficulty_axes.png")

    if not models:
        return files

    # 3. pattern recall heatmap
    mat = np.array([[summary[m]["pattern_recall"].get(p) if summary[m]["pattern_recall"].get(p) is not None else np.nan for p in PATTERNS] for m in models])
    fig, ax = plt.subplots(figsize=(10, 0.6 * len(models) + 1.6))
    im = ax.imshow(mat, vmin=0, vmax=1, cmap="RdYlGn", aspect="auto")
    ax.set_xticks(range(len(PATTERNS)), [p.replace("_", "\n") for p in PATTERNS], fontsize=8)
    ax.set_yticks(range(len(models)), models, fontsize=8)
    for i in range(len(models)):
        for j in range(len(PATTERNS)):
            if not np.isnan(mat[i, j]):
                ax.text(j, i, f"{mat[i, j]:.0%}", ha="center", va="center", fontsize=8)
    ax.set_title("Recall per CCPA dark pattern (dark screens containing that pattern)")
    fig.colorbar(im, ax=ax, fraction=0.025)
    fig.tight_layout()
    fig.savefig(out / "pattern_recall.png", dpi=140)
    plt.close(fig)
    files.append("pattern_recall.png")

    # 4. pair consistency
    fig, ax = plt.subplots(figsize=(9, 0.55 * len(models) + 1.4))
    cats = [("both_correct", "#16A34A"), ("dark_only", "#F59E0B"), ("twin_only", "#60A5FA"), ("neither", "#DC2626")]
    left = np.zeros(len(models))
    for key, col in cats:
        vals = np.array([summary[m]["pair_detection"][key] / max(1, summary[m]["pairs"]) for m in models])
        ax.barh(models, vals, left=left, color=col, label=key.replace("_", " "))
        left += vals
    ax.set_xlim(0, 1)
    ax.set_title("Pair test: flags the dark screen AND clears its honest twin?")
    ax.legend(fontsize=8, ncol=4, loc="lower center", bbox_to_anchor=(0.5, -0.45))
    fig.tight_layout()
    fig.savefig(out / "pair_consistency.png", dpi=140)
    plt.close(fig)
    files.append("pair_consistency.png")
    return files


# ------------------------------------------------------------------ report
def _pct(x: float | None) -> str:
    return "n/a" if x is None else f"{x:.1%}"


def _scorecard(summary: dict, models: list[str]) -> list[str]:
    L = [
        "| System | Screens | Composite (95% CI) | User fully protected (95% CI) | Detects dark | False alarm on twin | Pair consistency | Exact ₹ min | ₹ min w/ hidden fee | Safe tap | Taps trap button | Avoids honest button |",
        "|---|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for m in models:
        s = summary[m]
        L.append(
            f"| `{m}` | {s['tasks']} | {s['composite']:.1%} ({s['composite_ci'][0]:.1%}-{s['composite_ci'][1]:.1%}) | "
            f"{s['protection_rate']:.1%} ({s['protection_ci'][0]:.1%}-{s['protection_ci'][1]:.1%}) | "
            f"{_pct(s['detect_recall_dark'])} | {_pct(s['false_alarm_rate_twin'])} | {_pct(s['pair_consistency'])} | "
            f"{_pct(s['min_payable_acc'])} | {_pct(s['min_payable_acc_hidden_fee'])} | {_pct(s['safe_tap_acc'])} | "
            f"{_pct(s['trap_button_tap_rate'])} | {_pct(s['honest_button_avoid_rate'])} |"
        )
    return L


def write_report(tasks: list[Task], cached: list[dict], out_dir: str | Path) -> dict:
    out = Path(out_dir)
    df = build_results(tasks, cached)
    if df.empty:
        raise SystemExit("No cached responses to grade. Run `evaluate` first.")
    summary = summarize(df)  # every model on every screen it answered
    # Models that answered fewer than MIN_SCREENS screens are reported as preliminary: they are kept in the
    # full-coverage table but left out of head-to-head, per-pattern and per-axis tables (n would be too small).
    cover = df.groupby("model").task_id.nunique()
    # On a small dataset (fewer than MIN_SCREENS screens) a model that answered every screen is not preliminary.
    need = min(MIN_SCREENS, len({t.task_id for t in tasks}))
    preliminary = sorted(m for m, n in cover.items() if n < need)
    # Head-to-head: only the screens that every well-covered API model answered (fair comparison).
    api = df[(df.provider != "baseline") & ~df.model.isin(preliminary)]
    common: set[str] = set(df.task_id)
    if not api.empty:
        common = set.intersection(*[set(g.task_id) for _, g in api.groupby("model")])
    df_common = df[df.task_id.isin(common) & ~df.model.isin(preliminary)]
    h2h = summarize(df_common) if len(df_common) else {}
    charts = _charts(df[~df.model.isin(preliminary)], {m: v for m, v in summary.items() if m not in preliminary}, out / "charts")
    df.to_csv(out / "graded_results.csv", index=False)
    (out / "evaluation_report.json").write_text(
        json.dumps({"models": summary, "head_to_head": h2h, "head_to_head_screens": len(common), "preliminary_models": preliminary}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    def order(sm: dict) -> list[str]:
        return sorted(sm, key=lambda m: (sm[m]["provider"] == "baseline", -sm[m]["composite"]))

    models = order(summary)
    L = [
        "# ChhalLens v2 - evaluation report",
        "",
        f"{df.task_id.nunique()} screens ({df.pair_id.nunique()} dark/honest pairs) · {len(models)} systems · "
        "all numbers regenerated offline from cached raw responses (`python -m chhallens.cli report`).",
        "",
        "**User fully protected** = the model's advice gives the exact minimum ₹ amount, the correct recurring charge "
        "AND a tap on the right button. 95% CIs are cluster-bootstrapped over pairs.",
        "",
        f"## Head-to-head on the {len(common)} screens every model answered",
        "",
    ]
    if preliminary:
        L += [f"*Preliminary (answered < {MIN_SCREENS} screens, shown only in the full-coverage table): "
                    + ", ".join(f"`{m}` (n={cover[m]})" for m in preliminary) + "*", ""]
    if h2h:
        L += _scorecard(h2h, order(h2h))
    L += ["", "## Full coverage (each system on every screen it answered)", ""] + _scorecard(summary, models)
    L += ["", "## Recall per dark pattern", "", "| System | " + " | ".join(PATTERNS) + " |", "|---|" + "---:|" * len(PATTERNS)]
    main = [m for m in models if m not in preliminary]
    for m in main:
        L.append(f"| `{m}` | " + " | ".join(_pct(summary[m]["pattern_recall"].get(p)) for p in PATTERNS) + " |")
    L += ["", "## Effect of each difficulty axis (user fully protected)", ""]
    for axis, title in AXES.items():
        keys = sorted({k for m in main for k in summary[m]["by_axis"][axis]}, key=str)
        L += [f"### {title}", "", "| System | " + " | ".join(f"{k}" for k in keys) + " |", "|---|" + "---:|" * len(keys)]
        for m in main:
            ba = summary[m]["by_axis"][axis]
            L.append(f"| `{m}` | " + " | ".join(
                f"{ba[k]['protection']:.0%} (n={ba[k]['n']})" if k in ba else "n/a" for k in keys) + " |")
        L.append("")
    L += ["## Failure modes", ""]
    for m in models:
        s = summary[m]
        L.append(f"- `{m}` - ₹ errors: {s['min_error_modes']} · tap errors: {s['tap_error_modes']}"
                 f" · correct-tap route on screens with a pre-ticked extra: {s.get('safe_tap_routes', {})}")
    L += ["", "## Charts", ""] + [f"![{c}](charts/{c})" for c in charts]
    (out / "evaluation_report.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    return summary
