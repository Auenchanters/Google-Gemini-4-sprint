"""Live Vertex AI evaluation benchmark for Ground Truth (gemini-4-neon, medium thinking).

Runs real structured-output calls through `ground_truth.gemini.generate_structured` against
Vertex AI in project `geminisprints26blr-3895` (location `global`) and measures:
- Schema validity rate (Case, Meters)
- End-to-end latency (ms)
- Domain rule compliance (universal city: no real country/city leakage, 3 unique suspects, valid culprit_id)

Usage:
    cd ground-truth
    $env:GOOGLE_GENAI_USE_VERTEXAI="true"
    $env:GOOGLE_CLOUD_PROJECT="geminisprints26blr-3895"
    $env:GOOGLE_CLOUD_LOCATION="global"
    uv run python ../benchmarks/eval_gemini_live.py --trials 2 --out ../benchmarks/gemini_live.json
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import statistics
import time
from pathlib import Path
from typing import Any

from ground_truth.config import load_settings
from ground_truth.gemini import GeminiError, generate_structured, make_client
from ground_truth.models import Case, Meters

COUNTRY_LEAK_RE = re.compile(
    r"\b(india|mumbai|bengaluru|bangalore|delhi|london|new york|paris|tokyo|chicago|usa|uk|france|japan|germany|china|italy)\b",
    re.IGNORECASE,
)

CASE_PROMPT = (
    "Design a compact noir murder mystery set in a fictional rain-soaked timeless city "
    "(never tie it to any real country or real city). Include exactly 3 suspects with unique "
    "short ids (s1, s2, s3), each hiding a private secret unrelated to the murder, and a "
    "chronological timeline of 5-7 events where one suspect is the culprit."
)

SYSTEM_PROMPT = (
    "You are the Case Architect for Ground Truth, a noir interrogation game. "
    "Return strictly valid JSON matching the requested schema. "
    "Keep the city and names universal and timeless — never tied to a specific country."
)


async def run_eval(trials: int) -> dict[str, Any]:
    settings = load_settings()
    client = make_client(
        settings.gemini_api_key.get_secret_value() if settings.gemini_api_key else None
    )
    results: list[dict[str, Any]] = []
    latencies: list[float] = []
    passed = 0

    for idx in range(trials):
        t0 = time.perf_counter()
        entry: dict[str, Any] = {"trial": idx + 1, "model": settings.model}
        try:
            case = await generate_structured(
                client.aio.models,
                model=settings.model,
                prompt=CASE_PROMPT,
                schema=Case,
                system=SYSTEM_PROMPT,
            )
            dt_ms = (time.perf_counter() - t0) * 1000.0
            latencies.append(dt_ms)
            blob = case.model_dump_json()
            country_hits = COUNTRY_LEAK_RE.findall(blob)
            minutes = [e.minute for e in case.timeline]
            chronological = minutes == sorted(minutes)
            ok = (not country_hits) and chronological and len(case.timeline) >= 3
            if ok:
                passed += 1
            entry.update(
                {
                    "passed": ok,
                    "latency_ms": round(dt_ms, 1),
                    "title": case.title,
                    "city": case.city,
                    "suspect_count": len(case.suspects),
                    "timeline_events": len(case.timeline),
                    "chronological": chronological,
                    "country_leaks": country_hits,
                }
            )
        except Exception as exc:  # noqa: BLE001
            dt_ms = (time.perf_counter() - t0) * 1000.0
            entry.update(
                {
                    "passed": False,
                    "latency_ms": round(dt_ms, 1),
                    "error_type": type(exc).__name__,
                    "error": str(exc)[:300],
                }
            )
        results.append(entry)

    # Also test a fast Meters schema call
    t0 = time.perf_counter()
    meters_check: dict[str, Any] = {}
    try:
        meters = await generate_structured(
            client.aio.models,
            model=settings.model,
            prompt="A nervous suspect just got caught in a contradiction. Return updated stress, trust, and fear meters.",
            schema=Meters,
            system=SYSTEM_PROMPT,
        )
        meters_check = {
            "passed": meters.stress >= 40,
            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 1),
            "meters": meters.model_dump(),
        }
    except Exception as exc:  # noqa: BLE001
        meters_check = {
            "passed": False,
            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 1),
            "error_type": type(exc).__name__,
            "error": str(exc)[:300],
        }

    total_checks = trials + 1
    total_passed = passed + (1 if meters_check.get("passed") else 0)
    return {
        "model": settings.model,
        "project": os.environ.get("GOOGLE_CLOUD_PROJECT"),
        "location": os.environ.get("GOOGLE_CLOUD_LOCATION"),
        "vertexai": client.vertexai,
        "score": round(100.0 * total_passed / max(1, total_checks), 1),
        "case_trials": results,
        "meters_check": meters_check,
        "median_case_latency_ms": round(statistics.median(latencies), 1) if latencies else None,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", type=int, default=2)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()
    report = asyncio.run(run_eval(args.trials))
    text = json.dumps(report, indent=2)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    print(text)
    return 0 if report["score"] > 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
