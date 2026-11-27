"""Compare baseline and post-fix evaluation reports and generate a Markdown summary.

Usage:
    python benchmarks/compare_eval.py benchmarks/baseline.json benchmarks/post_fix.json --out benchmarks/REPORT.md
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def fmt_delta(before: float, after: float) -> str:
    d = round(after - before, 1)
    if d > 0:
        return f"+{d:.1f}"
    return f"{d:.1f}"


def build_report(base: dict[str, Any], post: dict[str, Any], live: dict[str, Any] | None = None) -> str:
    lines: list[str] = [
        "# Ground Truth — Complete Evaluation & Benchmark Report",
        "",
        f"- **Baseline timestamp:** `{base['timestamp']}`",
        f"- **Post-fix timestamp:** `{post['timestamp']}`",
        f"- **Overall Score:** `{base['overall_score']:.1f}` → **`{post['overall_score']:.1f}`** ({fmt_delta(base['overall_score'], post['overall_score'])})",
        "",
        "## 1. Pillar Summary",
        "",
        "| Evaluation Pillar | Baseline | Post-Fix | Delta |",
        "|---|---:|---:|---:|",
    ]
    for key in base["pillars"]:
        b = base["pillars"][key]["score"]
        p = post["pillars"][key]["score"]
        lines.append(f"| `{key}` | {b:.1f} | **{p:.1f}** | {fmt_delta(b, p)} |")

    # Backend runtime & invariants
    b_rt = base["pillars"]["backend_runtime_invariants"]
    p_rt = post["pillars"]["backend_runtime_invariants"]
    p_q = post["pillars"]["backend_quality"]["checks"]
    lines += [
        "",
        "## 2. Backend Quality, Performance & Invariants (`ground-truth/`)",
        "",
        f"- **Ruff format / Ruff lint / Mypy `--strict` / Pytest:** "
        f"{'ALL PASS' if all(c['passed'] for c in p_q.values()) else 'FAIL'} "
        f"({p_q['pytest_cov']['tests_passed']} tests, {p_q['pytest_cov']['coverage_pct']:.1f}% line+branch coverage)",
        f"- **Cold-start app creation:** `{p_rt['cold_start_ms']} ms`",
        f"- **`/healthz` latency (200 reqs):** p50 `{p_rt['healthz_latency_ms']['p50']} ms`, "
        f"p95 `{p_rt['healthz_latency_ms']['p95']} ms`, p99 `{p_rt['healthz_latency_ms']['p99']} ms`, "
        f"throughput `{p_rt['healthz_latency_ms']['throughput_rps']} req/s`",
        f"- **Path-traversal safety:** `{p_rt['traversal_safe']}` ({p_rt['traversal_codes']})",
        "",
        "| Invariant Check | Baseline | Post-Fix |",
        "|---|---|---|",
    ]
    for k, bv in b_rt["invariants"].items():
        pv = p_rt["invariants"][k]
        lines.append(f"| `{k}` | {'PASS' if bv else 'FAIL'} | **{'PASS' if pv else 'FAIL'}** |")

    # Prototype E2E
    b_pr = base["pillars"]["prototype_logic_and_refs"]["behavioral_eval"]
    p_pr = post["pillars"]["prototype_logic_and_refs"]["behavioral_eval"]
    lines += [
        "",
        "## 3. Prototype Game Logic & Cutscene Player (`prototype/`)",
        "",
        "| Behavioral / Bug Check | Baseline | Post-Fix |",
        "|---|---|---|",
    ]
    for k, bv in b_pr.items():
        if not isinstance(bv, bool):
            continue
        pv = p_pr.get(k)
        lines.append(f"| `{k}` | {'PASS' if bv else 'FAIL'} | **{'PASS' if pv else 'FAIL'}** |")

    # 3D animated characters
    b_ch = base["pillars"]["characters_3d"]
    p_ch = post["pillars"]["characters_3d"]
    lines += [
        "",
        "## 4. 3D Animated Character Quality (`prototype/film/`)",
        "",
        f"- **Average Composite Score:** `{b_ch['score']:.1f}` → **`{p_ch['score']:.1f}`** ({fmt_delta(b_ch['score'], p_ch['score'])})",
        f"- **Average Grayscale Compliance:** `{b_ch['avg_grayscale_score']:.1f}` → **`{p_ch['avg_grayscale_score']:.1f}`** ({fmt_delta(b_ch['avg_grayscale_score'], p_ch['avg_grayscale_score'])})",
        f"- **Average Liveliness / Motion:** `{b_ch['avg_liveliness_score']:.1f}` → **`{p_ch['avg_liveliness_score']:.1f}`** ({fmt_delta(b_ch['avg_liveliness_score'], p_ch['avg_liveliness_score'])})",
        "",
        "| Shot | Baseline Score | Post-Fix Score | Baseline Color Viol % | Post-Fix Color Viol % | Face Contrast (Post) |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for shot in b_ch["shots"]:
        bs = b_ch["shots"][shot]
        ps = p_ch["shots"][shot]
        lines.append(
            f"| `{shot}` | {bs['composite_score']:.1f} | **{ps['composite_score']:.1f}** "
            f"| {bs['color_violation_pct']:.3f}% | **{ps['color_violation_pct']:.3f}%** "
            f"| {ps['face_contrast_std']:.1f} |"
        )

    # 2D assets
    p_art = post["pillars"]["art_2d_assets"]
    lines += [
        "",
        "## 5. 2D Game Art Asset Audit (`ground-truth/src/ground_truth/web/assets/`)",
        "",
        f"- **Verified Assets:** `{p_art['asset_count']}/53` (`{p_art['total_mb']} MB`), missing: `{len(p_art['missing'])}`, "
        f"dimension mismatches: `{len(p_art['dim_mismatches'])}`, color-rule violations: `{len(p_art['color_violations'])}`",
    ]

    if live:
        lines += [
            "",
            "## 6. Live Vertex AI (`gemini-4-neon`) Benchmark",
            "",
            f"- **Project:** `{live.get('project')}` | **Location:** `{live.get('location')}` | **Model:** `{live.get('model')}`",
            f"- **Score:** `{live.get('score')}` | **Median Case Latency:** `{live.get('median_case_latency_ms')} ms`",
        ]

    lines.append("")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("baseline", type=Path)
    ap.add_argument("postfix", type=Path)
    ap.add_argument("--live", type=Path, default=None)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()

    base = json.loads(args.baseline.read_text(encoding="utf-8"))
    post = json.loads(args.postfix.read_text(encoding="utf-8"))
    live = json.loads(args.live.read_text(encoding="utf-8")) if args.live and args.live.is_file() else None
    md = build_report(base, post, live)
    args.out.write_text(md, encoding="utf-8")
    print(f"Wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
