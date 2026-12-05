"""The task factory: sample -> render -> validate (reject & resample) -> degrade -> write."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from chhallens.renderer import Renderer, degrade
from chhallens.scenes import build_ground_truth, compute_answers, make_honest_twin, sample_dark_scene
from chhallens.spec import Context, DomElement, SceneSpec, Task
from chhallens.templates import render_html
from chhallens.validator import _norm_bbox, validate

CONTEXTS = list(Context)
MAX_ATTEMPTS = 10


def difficulty_of(dark: SceneSpec) -> str:
    f = dark.factors
    score = 0.0
    score += {"english": 0.0, "hinglish": 0.5, "hindi": 1.0}[f.language]
    score += 0.0 if f.degradation == "none" else 1.0
    score += {3.6: 0.0, 2.8: 0.5, 2.2: 1.0}.get(f.suppressed_contrast, 0.5)
    score += {12: 0.0, 11: 0.5, 10: 1.0}.get(f.suppressed_font_px, 0.5)
    score += 1.0 if len(dark.patterns) >= 3 else 0.0
    score += 0.5 if f.theme == "dark" else 0.0
    return "easy" if score < 1.5 else ("medium" if score < 3.0 else "hard")


def _render_one(r: Renderer, scene: SceneSpec, difficulty: str):
    img, elements = r.render(render_html(scene))
    cta = next((e for e in elements if e.role == "cta"), None)
    opt = next((e for e in elements if e.role == "optout"), None)
    ans = compute_answers(scene)
    safe_el: DomElement | None = opt if ans["safe_action"] == "opt_out" else cta
    gt = build_ground_truth(
        scene,
        safe_bbox_norm=_norm_bbox(safe_el.bbox) if safe_el else [0, 0, 0, 0],
        primary_bbox_norm=_norm_bbox(cta.bbox) if cta else [0, 0, 0, 0],
    )
    report = validate(scene, elements, gt)
    img = degrade(img, scene.factors.degradation, scene.seed)
    task = Task(
        task_id=scene.scene_id,
        pair_id=scene.pair_id,
        variant=scene.variant,
        context=scene.context,
        seed=scene.seed,
        image_file=f"images/{scene.scene_id}.png",
        image_w=img.width,
        image_h=img.height,
        viewport_w=400,
        viewport_h=860,
        factors=scene.factors,
        difficulty=difficulty,
        scene=scene,
        elements=elements,
        ground_truth=gt,
        validation=report,
    )
    return task, img


def build_dataset(out_dir: str | Path, n_pairs: int, base_seed: int = 2026, log=print) -> list[Task]:
    out = Path(out_dir)
    (out / "images").mkdir(parents=True, exist_ok=True)
    tasks: list[Task] = []
    rejections: list[dict] = []
    reasons: Counter[str] = Counter()

    with Renderer() as r:
        for i in range(n_pairs):
            ctx = CONTEXTS[i % len(CONTEXTS)]
            pair_id = f"p{i:04d}"
            for attempt in range(MAX_ATTEMPTS):
                seed = base_seed + i * 1000 + attempt
                dark = sample_dark_scene(seed, ctx, pair_id)
                twin = make_honest_twin(dark)
                diff = difficulty_of(dark)
                rendered = [_render_one(r, s, diff) for s in (dark, twin)]
                failed = [t for t, _ in rendered if not t.validation.passed]
                if not failed:
                    for t, img in rendered:
                        img.save(out / t.image_file, format="PNG", optimize=True)
                        tasks.append(t)
                    break
                for t in failed:
                    bad = [k for k, v in t.validation.checks.items() if not v]
                    reasons.update(bad)
                    rejections.append({"pair_id": pair_id, "seed": seed, "task": t.task_id, "failed_checks": bad, "notes": t.validation.notes})
            else:
                log(f"[warn] {pair_id}: no valid pair after {MAX_ATTEMPTS} attempts")
            if (i + 1) % 20 == 0:
                log(f"  {i + 1}/{n_pairs} pairs accepted ({len(rejections)} candidate screens rejected so far)")

    (out / "tasks_manifest.json").write_text(
        json.dumps([t.model_dump(mode="json") for t in tasks], ensure_ascii=False, indent=1), encoding="utf-8"
    )
    summary = {
        "pairs_requested": n_pairs,
        "tasks_accepted": len(tasks),
        "candidate_screens_rejected": len(rejections),
        "rejections_by_check": dict(reasons),
        "rejections": rejections,
    }
    (out / "validation_log.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    return tasks


def load_tasks(dataset_dir: str | Path) -> list[Task]:
    p = Path(dataset_dir) / "tasks_manifest.json"
    return [Task.model_validate(x) for x in json.loads(p.read_text(encoding="utf-8"))]
