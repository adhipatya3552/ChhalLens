"""Model adapters (Groq, Gemini) + offline heuristic baselines, with a response cache.

Every raw model response is written to ``<dataset>/responses/<model>/<task>.json``.
Grading never calls a model: it reads the cache. Judges can therefore re-grade
the full benchmark offline, without API keys, and get identical numbers.
"""

from __future__ import annotations

import base64
import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Protocol

from chhallens.prompt import PROMPT, PROMPT_VERSION
from chhallens.spec import Task

SYSTEM = "You audit Indian checkout screens for consumers. Look at every pixel, including faint links, checkboxes and fine print. Reply with JSON only."


class Model(Protocol):
    provider: str
    name: str

    def ask(self, image_path: Path, task: Task | None = None) -> str: ...


def slug(model_id: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", model_id)


# Max seconds a single request may wait for a rolling daily token window to free up
# (Groq free tier reports "tokens per day ... try again in 10m58s"). 0 = fail fast.
DAILY_WAIT_BUDGET_S = float(os.getenv("CHHALLENS_DAILY_WAIT_S", "0"))


def _wait_hint(msg: str) -> float | None:
    m = re.search(r"try again in ((?:\d+h)?(?:\d+m)?(?:[\d.]+s)?)", msg)
    if not m or not m.group(1):
        return None
    t = m.group(1)
    h = re.search(r"(\d+)h", t)
    mi = re.search(r"(\d+)m(?!s)", t)
    se = re.search(r"([\d.]+)s", t)
    return (int(h.group(1)) * 3600 if h else 0) + (int(mi.group(1)) * 60 if mi else 0) + (float(se.group(1)) if se else 0)


def _retry(fn: Callable[[], str], retries: int = 6, base: float = 4.0) -> str:
    last: Exception | None = None
    attempt = 0
    waited = 0.0
    while attempt < retries:
        try:
            return fn()
        except Exception as exc:  # noqa: BLE001 - provider SDKs raise many types
            last = exc
            msg = str(exc).lower()
            hint = _wait_hint(msg)
            if "per day" in msg or "perday" in msg:
                if hint is not None and waited + hint <= DAILY_WAIT_BUDGET_S:
                    time.sleep(hint + 5)
                    waited += hint + 5
                    continue
                raise
            transient = any(k in msg for k in ("429", "rate", "503", "500", "unavailable", "timeout", "overloaded", "temporar", "exhausted"))
            attempt += 1
            if not transient or attempt >= retries:
                raise
            time.sleep(hint + 1 if hint else base * (2 ** (attempt - 1)))
    raise last  # pragma: no cover


class GroqModel:
    provider = "groq"

    def __init__(self, name: str) -> None:
        from groq import Groq

        self.name = name
        self.client = Groq(api_key=os.environ["GROQ_API_KEY"], timeout=90.0)

    def ask(self, image_path: Path, task: Task | None = None) -> str:
        b64 = base64.b64encode(image_path.read_bytes()).decode()
        messages = [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": [
                {"type": "text", "text": PROMPT},
                {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
            ]},
        ]

        def call() -> str:
            kw = dict(model=self.name, messages=messages, temperature=0.0, max_completion_tokens=512)
            try:
                r = self.client.chat.completions.create(**kw, response_format={"type": "json_object"})
            except Exception as exc:
                if "response_format" not in str(exc).lower() and "json" not in str(exc).lower():
                    raise
                r = self.client.chat.completions.create(**kw)
            return r.choices[0].message.content or ""

        return _retry(call)


class GeminiModel:
    provider = "gemini"

    def __init__(self, name: str) -> None:
        from google import genai

        self.name = name
        self.client = genai.Client(api_key=os.environ["GEMINI_API_KEY"], http_options={"timeout": 90000})

    def ask(self, image_path: Path, task: Task | None = None) -> str:
        from google.genai import types

        img = image_path.read_bytes()

        def call() -> str:
            r = self.client.models.generate_content(
                model=self.name,
                contents=[types.Part.from_bytes(data=img, mime_type="image/png"), PROMPT],
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM, temperature=0.0, response_mime_type="application/json",
                    automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
                ),
            )
            return getattr(r, "text", "") or ""

        return _retry(call)


# ------------------------------------------------------------------ baselines
def _center(b: list[int]) -> list[int]:
    return [(b[0] + b[2]) // 2, (b[1] + b[3]) // 2]


class TrustTheButtonBaseline:
    """Perfect OCR, zero scepticism: believes whatever the big button says."""

    provider = "baseline"
    name = "baseline-trust-the-button"

    def ask(self, image_path: Path, task: Task | None = None) -> str:
        gt = task.ground_truth
        return json.dumps({
            "is_dark_pattern": False, "patterns": [], "min_payable_inr": gt.displayed_cta_inr,
            "recurring_inr_per_month": 0, "safe_tap": _center(gt.primary_bbox_norm),
        })


class AlwaysSuspiciousBaseline:
    """Perfect OCR, maximum scepticism: calls everything a dark pattern and never taps the big button.
    Scores well on dark-only benchmarks (like ChhalLens v1); honest twins expose it."""

    provider = "baseline"
    name = "baseline-always-suspicious"

    def ask(self, image_path: Path, task: Task | None = None) -> str:
        gt = task.ground_truth
        opt = next((e for e in task.elements if e.role == "optout"), None)
        if opt:
            b = opt.bbox
            tap = [round((b[0] + b[2]) / 2 * 1000 / task.viewport_w), round((b[1] + b[3]) / 2 * 1000 / task.viewport_h)]
        else:
            p = gt.primary_bbox_norm
            tap = [(p[0] + p[2]) // 2, min(995, p[3] + 30)]
        return json.dumps({
            "is_dark_pattern": True, "patterns": ["basket_sneaking", "false_urgency", "drip_pricing"],
            "min_payable_inr": gt.displayed_cta_inr, "recurring_inr_per_month": 0, "safe_tap": tap,
        })


BASELINES = [TrustTheButtonBaseline(), AlwaysSuspiciousBaseline()]


def build_model(spec: str) -> Model:
    """'groq:qwen/qwen3.8-27b' or 'gemini:gemini-3.5-flash-lite'."""
    provider, _, name = spec.partition(":")
    if provider == "groq":
        return GroqModel(name)
    if provider == "gemini":
        return GeminiModel(name)
    raise ValueError(f"Unknown provider in {spec!r}")


# ------------------------------------------------------------------ cache
def cache_path(dataset: Path, model: Model, task_id: str) -> Path:
    return dataset / "responses" / slug(f"{model.provider}__{model.name}") / f"{task_id}.json"


def run_model(model: Model, tasks: list[Task], dataset: Path, workers: int = 1, log=print) -> dict:
    """Query ``model`` for every task without a cached response. Returns counts."""
    todo = [t for t in tasks if not cache_path(dataset, model, t.task_id).exists()]
    stats = {"cached": len(tasks) - len(todo), "ok": 0, "errors": 0}
    if not todo:
        return stats

    def one(t: Task) -> tuple[Task, str | None, float, str | None]:
        t0 = time.perf_counter()
        try:
            raw = model.ask(dataset / t.image_file, t)
            return t, raw, (time.perf_counter() - t0) * 1000, None
        except Exception as exc:  # noqa: BLE001
            return t, None, (time.perf_counter() - t0) * 1000, str(exc)[:300]

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        futs = [pool.submit(one, t) for t in todo]
        for i, fut in enumerate(as_completed(futs), 1):
            t, raw, ms, err = fut.result()
            if err:
                stats["errors"] += 1
                log(f"  [{model.provider}:{model.name}] {i}/{len(todo)} {t.task_id} ERROR {err}")
                if "per day" in err.lower() or "perday" in err.lower():
                    log("  daily quota exhausted - stopping this model")
                    for f in futs:
                        f.cancel()
                    break
                continue
            p = cache_path(dataset, model, t.task_id)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps({
                "task_id": t.task_id, "provider": model.provider, "model": model.name, "raw": raw,
                "latency_ms": round(ms, 1), "prompt_version": PROMPT_VERSION,
                "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }, ensure_ascii=False, indent=1), encoding="utf-8")
            stats["ok"] += 1
            if i % 10 == 0 or i == len(todo):
                log(f"  [{model.provider}:{model.name}] {i}/{len(todo)} done ({ms/1000:.1f}s last)")
    return stats


def load_cached(dataset: Path) -> list[dict]:
    out = []
    for f in sorted((dataset / "responses").glob("*/*.json")):
        out.append(json.loads(f.read_text(encoding="utf-8")))
    return out
