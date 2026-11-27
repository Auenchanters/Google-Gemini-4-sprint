# Ground Truth — Complete Evaluation & Benchmark Report

- **Baseline timestamp:** `2026-11-27T12:02:06`
- **Post-fix timestamp:** `2026-11-27T15:41:00`
- **Overall Score:** `72.0` → **`99.1`** (+27.1)

## 1. Pillar Summary

| Evaluation Pillar | Baseline | Post-Fix | Delta |
|---|---:|---:|---:|
| `backend_quality` | 100.0 | **100.0** | 0.0 |
| `backend_runtime_invariants` | 41.7 | **100.0** | +58.3 |
| `art_2d_assets` | 100.0 | **100.0** | 0.0 |
| `prototype_logic_and_refs` | 38.7 | **100.0** | +61.3 |
| `characters_3d` | 79.4 | **95.7** | +16.3 |

## 2. Backend Quality, Performance & Invariants (`ground-truth/`)

- **Ruff format / Ruff lint / Mypy `--strict` / Pytest:** ALL PASS (18 tests, 100.0% line+branch coverage)
- **Cold-start app creation:** `1.46 ms`
- **`/healthz` latency (200 reqs):** p50 `7.23 ms`, p95 `11.589 ms`, p99 `26.59 ms`, throughput `125.0 req/s`
- **Path-traversal safety:** `True` ({'/../pyproject.toml': 404, '/..%2fpyproject.toml': 404, '/assets/../../config.py': 404, '/.env': 404})

| Invariant Check | Baseline | Post-Fix |
|---|---|---|
| `empty_gt_model_fallback` | FAIL | **PASS** |
| `whitespace_api_key_none` | FAIL | **PASS** |
| `culprit_id_must_match_suspect` | FAIL | **PASS** |
| `unique_suspect_ids` | FAIL | **PASS** |
| `non_empty_case_fields` | FAIL | **PASS** |
| `meter_bounds_enforced` | PASS | **PASS** |

## 3. Prototype Game Logic & Cutscene Player (`prototype/`)

| Behavioral / Bug Check | Baseline | Post-Fix |
|---|---|---|
| `win_path_works` | PASS | **PASS** |
| `gibberish_does_not_farm_stress` | FAIL | **PASS** |
| `mid_cutscene_guarded_after_gameover` | FAIL | **PASS** |
| `ask_blocked_after_gameover` | FAIL | **PASS** |
| `cutscene_escape_on_document` | FAIL | **PASS** |
| `cutscene_autoplay_muted_fallback` | FAIL | **PASS** |
| `cutscene_video_buffer_cleanup` | FAIL | **PASS** |
| `title_video_pauses_offscreen` | FAIL | **PASS** |

## 4. 3D Animated Character Quality (`prototype/film/`)

- **Average Composite Score:** `79.4` → **`95.7`** (+16.3)
- **Average Grayscale Compliance:** `59.3` → **`98.8`** (+39.5)
- **Average Liveliness / Motion:** `91.1` → **`95.6`** (+4.5)

| Shot | Baseline Score | Post-Fix Score | Baseline Color Viol % | Post-Fix Color Viol % | Face Contrast (Post) |
|---|---:|---:|---:|---:|---:|
| `room_leon` | 68.2 | **100.0** | 2.599% | **0.000%** | 54.4 |
| `room_vera` | 65.0 | **100.0** | 8.108% | **0.000%** | 50.2 |
| `room_ada` | 48.7 | **100.0** | 3.302% | **0.000%** | 73.2 |
| `room_leon_broken` | 83.8 | **100.0** | 1.322% | **0.000%** | 56.8 |
| `room_title` | 73.4 | **77.2** | 0.000% | **0.000%** | 18.9 |
| `lobby` | 98.4 | **100.0** | 0.129% | **0.000%** | 43.3 |
| `lobby_leon` | 84.9 | **90.6** | 0.278% | **0.000%** | 22.3 |
| `street_detective` | 99.1 | **100.0** | 0.077% | **0.000%** | 63.2 |
| `apt9b` | 93.3 | **93.8** | 0.355% | **0.320%** | 37.1 |

## 5. 2D Game Art Asset Audit (`ground-truth/src/ground_truth/web/assets/`)

- **Verified Assets:** `53/53` (`9.99 MB`), missing: `0`, dimension mismatches: `0`, color-rule violations: `0`
