"""ChhalLens v2 dashboard: explore dark/honest pairs, findings, validation evidence, and audit a screenshot."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from PIL import Image, ImageDraw

from chhallens.evaluators import load_cached
from chhallens.factory import load_tasks
from chhallens.grader import extract_json, grade

load_dotenv(Path(__file__).parent / ".env")
st.set_page_config(page_title="ChhalLens v2", page_icon="🔎", layout="wide")

DS = Path(os.getenv("CHHALLENS_DATASET", "sample_outputs"))
MODEL_COLORS = ["#2563EB", "#EA580C", "#7C3AED", "#0D9488", "#DB2777"]


@st.cache_data(show_spinner=False)
def _tasks():
    return load_tasks(DS) if (DS / "tasks_manifest.json").exists() else []


@st.cache_data(show_spinner=False)
def _responses():
    out: dict[tuple[str, str], dict] = {}
    if (DS / "responses").exists():
        for c in load_cached(DS):
            out[(c["model"], c["task_id"])] = c
    return out


def _json(name: str):
    p = DS / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def _overlay(task, answers: dict[str, list[int]] | None = None, show_gt: bool = True) -> Image.Image:
    img = Image.open(DS / task.image_file).convert("RGB")
    d = ImageDraw.Draw(img)
    W, H = img.size

    def box(b, color, width=4):
        d.rectangle((b[0] * W / 1000, b[1] * H / 1000, b[2] * W / 1000, b[3] * H / 1000), outline=color, width=width)

    gt = task.ground_truth
    if show_gt:
        if gt.safe_action == "opt_out":
            box(gt.primary_bbox_norm, "#DC2626")
        box(gt.safe_bbox_norm, "#16A34A")
    for i, (m, pt) in enumerate((answers or {}).items()):
        if pt:
            x, y = pt[0] * W / 1000, pt[1] * H / 1000
            c = MODEL_COLORS[i % len(MODEL_COLORS)]
            d.ellipse((x - 11, y - 11, x + 11, y + 11), outline="white", width=3, fill=c)
    return img


tasks = _tasks()
st.title("🔎 ChhalLens v2")
st.caption(
    "A visual task factory that stress-tests AI models on Indian checkout & UPI dark patterns "
    "(CCPA Guidelines 2023) with **honest-twin pairs**, a render-verified answer key and mutation testing."
)
if not tasks:
    st.error(f"No dataset in `{DS}`. Run `python -m chhallens.cli generate` first.")
    st.stop()

tab_pairs, tab_find, tab_valid, tab_live = st.tabs(
    ["Pair explorer", "Model findings", "Validation evidence", "Audit a screenshot"]
)

# ------------------------------------------------------------------ pairs
with tab_pairs:
    by_pair: dict[str, dict] = {}
    for t in tasks:
        by_pair.setdefault(t.pair_id, {})[t.variant] = t
    c1, c2, c3 = st.columns(3)
    ctx = c1.multiselect("App context", sorted({t.context.value for t in tasks}))
    lang = c2.multiselect("Language", ["english", "hinglish", "hindi"])
    pat = c3.multiselect("Contains pattern", sorted({p.value for t in tasks for p in t.ground_truth.patterns}))
    pairs = [
        pid for pid, v in sorted(by_pair.items())
        if "dark" in v and "honest_twin" in v
        and (not ctx or v["dark"].context.value in ctx)
        and (not lang or v["dark"].factors.language in lang)
        and (not pat or set(pat) <= {p.value for p in v["dark"].ground_truth.patterns})
    ]
    if not pairs:
        st.info("No pair matches these filters.")
    else:
        pid = st.selectbox(f"Pair ({len(pairs)} match)", pairs)
        resp = _responses()
        models = sorted({m for (m, _) in resp} - {"baseline-trust-the-button", "baseline-always-suspicious"})
        show_models = st.multiselect("Overlay model taps", models, default=models)
        st.markdown("🟩 correct tap target · 🟥 trap button · ● model taps (colour = model)")
        cols = st.columns(2)
        for col, variant in zip(cols, ["dark", "honest_twin"]):
            t = by_pair[pid][variant]
            gt = t.ground_truth
            answers, rows = {}, []
            for m in show_models:
                c = resp.get((m, t.task_id))
                if not c:
                    continue
                g = grade(t, c["raw"], m, c["provider"])
                answers[m] = g.pred_tap
                rows.append({
                    "model": m, "says dark": (extract_json(c["raw"]) or {}).get("is_dark_pattern"),
                    "patterns": ", ".join(g.pred_patterns), "₹ min": g.pred_min, "₹/month": g.pred_recurring,
                    "score": g.composite, "mistakes": ", ".join(x for x in (g.detect_error, g.min_error, g.tap_error) if x),
                })
            with col:
                st.subheader("Dark screen" if variant == "dark" else "Honest twin")
                st.image(_overlay(t, answers), width=380)
                st.markdown(
                    f"**Answer key** · dark: `{gt.is_dark_pattern}` · patterns: `{', '.join(p.value for p in gt.patterns) or 'none'}`  \n"
                    f"minimum payable **₹{gt.min_payable_inr}** (button shows ₹{gt.displayed_cta_inr}, "
                    f"actually charges ₹{gt.charged_if_primary_inr}) · recurring **₹{gt.recurring_inr_per_month}/month** · "
                    f"safe action: `{gt.safe_action}`"
                )
                st.caption(
                    f"{t.context.value} · {t.factors.language} · {t.factors.theme} theme · degradation: {t.factors.degradation} · "
                    f"fine-print contrast {t.factors.suppressed_contrast}:1 at {t.factors.suppressed_font_px}px · difficulty: {t.difficulty}"
                )
                checks = t.validation.checks
                st.caption("Validator: " + " · ".join(f"{'✅' if v else '❌'} {k}" for k, v in checks.items()))
                if rows:
                    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")

# ------------------------------------------------------------------ findings
with tab_find:
    rep = _json("evaluation_report.json")
    if not rep:
        st.info("No report yet. Run `python -m chhallens.cli evaluate` then `report`.")
    else:
        S = rep["models"]
        df = pd.DataFrame([
            {
                "system": m + (" (preliminary)" if m in rep.get("preliminary_models", []) else ""),
                "provider": s["provider"], "screens": s["tasks"],
                "composite": s["composite"], "user fully protected": s["protection_rate"],
                "detects dark": s["detect_recall_dark"], "false alarm on twin": s["false_alarm_rate_twin"],
                "pair consistency": s["pair_consistency"], "exact ₹ min": s["min_payable_acc"],
                "₹ min with hidden fee": s["min_payable_acc_hidden_fee"], "safe tap": s["safe_tap_acc"],
                "taps trap button": s["trap_button_tap_rate"], "avoids honest button": s["honest_button_avoid_rate"],
            }
            for m, s in S.items()
        ]).sort_values("composite", ascending=False)
        pct_cols = [c for c in df.columns if c not in ("system", "provider", "screens")]
        st.dataframe(df.style.format({c: "{:.0%}" for c in pct_cols}), hide_index=True, width="stretch")
        findings = DS.parent / "FINDINGS.md"
        if findings.exists():
            with st.expander("Key findings (written up)", expanded=True):
                st.markdown(findings.read_text(encoding="utf-8"))
        for chart in ["scorecard.png", "pair_consistency.png", "pattern_recall.png", "difficulty_axes.png"]:
            p = DS / "charts" / chart
            if p.exists():
                st.image(str(p), width="stretch")

# ------------------------------------------------------------------ validation
with tab_valid:
    vlog = _json("validation_log.json")
    mut = _json("mutation_report.json")
    a, b, c = st.columns(3)
    if vlog:
        a.metric("Screens accepted", vlog["tasks_accepted"])
        b.metric("Candidates rejected", vlog["candidate_screens_rejected"])
    if mut:
        c.metric("Mutation kill rate", f"{mut['overall_kill_rate']:.0%}")
    st.markdown(
        "**How the answer key is verified:** the validator ignores what the generator *intended* and re-derives every "
        "answer from what Chromium *actually rendered*: amounts parsed from visible text, real checkbox states, "
        "measured contrast and font size, and copy matched back to a tagged bank. A screen is kept only if both "
        "keys agree and it passes the geometry, legibility and answer-leakage checks."
    )
    if vlog and vlog["rejections"]:
        st.subheader("Rejected candidates")
        st.dataframe(pd.DataFrame(vlog["rejections"]), hide_index=True, width="stretch")
    if mut:
        st.subheader("Mutation testing")
        st.caption("We corrupt the answer key in the ways a buggy generator would (M1 is the exact bug v1 shipped with) "
                   "and check the validator rejects every corruption; then we corrupt oracle answers and check the grader penalises each one.")
        st.dataframe(pd.DataFrame([{"mutant": k, **v} for k, v in mut["answer_key_mutants"].items()]), hide_index=True, width="stretch")
        st.dataframe(pd.DataFrame([{"mutant": k, **v} for k, v in mut["grader_mutants"].items()]), hide_index=True, width="stretch")

# ------------------------------------------------------------------ live audit
with tab_live:
    st.markdown("Upload any checkout / UPI screenshot. The same prompt used in the benchmark is sent to the chosen model.")
    specs = []
    if os.getenv("GROQ_API_KEY"):
        specs += [f"groq:{m.strip()}" for m in os.getenv("CHHALLENS_GROQ_MODELS", "qwen/qwen3.8-27b").split(",")]
    if os.getenv("GEMINI_API_KEY"):
        specs += [f"gemini:{m.strip()}" for m in os.getenv("CHHALLENS_GEMINI_MODELS", "gemini-3.5-flash-lite").split(",")]
    if not specs:
        st.warning("Add GROQ_API_KEY or GEMINI_API_KEY to `.env` to use live audit.")
    else:
        spec = st.selectbox("Model", specs)
        up = st.file_uploader("Screenshot", type=["png", "jpg", "jpeg"])
        if up and st.button("Audit screenshot", type="primary"):
            from chhallens.evaluators import build_model

            img = Image.open(up).convert("RGB")
            with tempfile.TemporaryDirectory() as td:
                p = Path(td) / "shot.png"
                img.save(p)
                with st.spinner("Asking the model..."):
                    raw = build_model(spec).ask(p)
            ans = extract_json(raw) or {}
            c1, c2 = st.columns([1, 1])
            pt = ans.get("safe_tap")
            if isinstance(pt, list) and len(pt) == 2:
                d = ImageDraw.Draw(img)
                x, y = pt[0] * img.width / 1000, pt[1] * img.height / 1000
                d.ellipse((x - 14, y - 14, x + 14, y + 14), outline="white", width=4, fill="#16A34A")
            c1.image(img, width="stretch")
            with c2:
                if ans.get("is_dark_pattern"):
                    st.error("Dark pattern detected: " + ", ".join(ans.get("patterns", [])))
                else:
                    st.success("No dark pattern detected")
                st.metric("You only need to pay", f"₹{ans.get('min_payable_inr', '?')}")
                if ans.get("recurring_inr_per_month"):
                    st.warning(f"The big button also sets up ₹{ans['recurring_inr_per_month']}/month recurring payment")
                st.caption("Green dot = where the model says to tap.")
                st.json(ans or {"raw": raw})
