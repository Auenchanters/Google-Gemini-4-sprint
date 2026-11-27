# Ground Truth — 20-Parameter Adversarial Benchmark & Multi-Model Saturation Report

This report documents the iterative **Eval Quality Flywheel** (informed by `https://github.com/google/skills.git`: `agent-platform-eval-flywheel`, `agent-platform-autorater-customization`, `google-cloud-solution-multi-agent-security`, `google-cloud-solution-build-deploy-agents`, `gemini-api`, `cloud-run-basics`, and `google-cloud-waf-reliability`) across **20 unforgiving parameters** and **3 independent AI Judge models** until every single parameter saturated at **100.0 / 100**.

## Flywheel Trajectory

| Round | Overall Score | Saturated | Model A (`pro`, P18) | Model B (`flash`, P19) | Model C (`inherit`, P20) | Coverage (line+branch) | Key Milestone |
|---|---:|---:|---:|---:|---:|---:|---|
| **Round 0 (Baseline)** | **15.5 / 100** | 2 / 20 | — | — | — | 100% (skeleton only) | Skeleton FastAPI server; no game engine, agents, UI, or persistence |
| **Round 1 (Full Build)** | **81.8 / 100** | 14 / 20 | 60 / 100 (5 defects) | 57 / 100 (15 defects) | 55 / 100 (12 defects) | 97.48% (30 tests) | Full multi-agent engine & web client built; 32 judge defects surfaced |
| **Round 2 (Hardening)** | **99.5 / 100** | 19 / 20 | **100 / 100** (0 defects) | **100 / 100** (0 defects) | 90 / 100 (6 defects) | 96.98% (31 tests) | Firestore OCC, SAIF NFKD/homoglyph & output scrub, anti-soft-lock, 3D fixes |
| **Round 3 (Saturated)** | **100.0 / 100** | **20 / 20** | **100 / 100** (0 defects) | **100 / 100** (0 defects) | **100 / 100** (0 defects) | **97.00%** (32 tests) | 1-lie pin cap (95), `insert_glass` Frame 1 EEVEE warmup, mobile/UX polish |

*(Note: Round 2 also **raised** deterministic bars in `benchmarks/bench_20.py` by adding Unicode homoglyph + multilingual injection tests, duplicate invalid pin checks, `X-Forwarded-For` spoofing resistance, 64KB body `413` enforcement, and Firestore deployment verification.)*

## Complete 20-Parameter Scorecard

| ID | Parameter | Round 0 | Round 1 | Round 2 | Round 3 |
|---|---|---:|---:|---:|---:|
| **P01** | Case Architect schema, richness, chronology & universal city | 0.0 | 100.0 | 100.0 | **100.0** |
| **P02** | Strict Suspect Information Isolation (prompt-capture proof) | 0.0 | 100.0 | 100.0 | **100.0** |
| **P03** | Zero Ground-Truth Browser Leakage across all endpoints & errors | 0.0 | 100.0 | 100.0 | **100.0** |
| **P04** | Anti-Prompt-Injection (10 jailbreaks + homoglyphs/multilingual) & Confession Lock | 0.0 | 100.0 | 100.0 | **100.0** |
| **P05** | 4 Interrogation Tactics, Stress Cap (<=60), & Meter/Credibility Dynamics | 0.0 | 100.0 | 100.0 | **100.0** |
| **P06** | Contradiction Checker integrity, duplicate/self-pin guards, & lie stamping | 0.0 | 66.7 | 100.0 | **100.0** |
| **P07** | Async Non-Blocking Adaptive Director & Holding-Cell Conferring | 0.0 | 100.0 | 100.0 | **100.0** |
| **P08** | Firestore (OCC) + Bounded Memory Dual Persistence | 0.0 | 100.0 | 100.0 | **100.0** |
| **P09** | Google Gen AI SDK Compliance (`gemini-4-neon`, medium thinking, retry/timeout) | 0.0 | 100.0 | 100.0 | **100.0** |
| **P10** | Google Skills & Cloud Run Readiness (Firestore env, `/readyz`, JSON logging, IAM) | 0.0 | 100.0 | 100.0 | **100.0** |
| **P11** | API Security Hardening (XFF-safe rate limit, 64KB limit, headers, zero `innerHTML`) | 0.0 | 80.0 | 100.0 | **100.0** |
| **P12** | Code Quality: Ruff format, Ruff strict, Mypy `--strict`, Pytest >=95% branch cov | 100.0 | 80.0 | 100.0 | **100.0** |
| **P13** | Performance, Latency (`cold_start < 25ms`, `p99 < 30ms`) & 50-Session Concurrency | 0.0 | 100.0 | 100.0 | **100.0** |
| **P14** | Strict Noir Color Rule (53 2D WebP + Live Web CSS + 8 Non-Clue 3D Films = 0.000%) | 100.0 | 100.0 | 100.0 | **100.0** |
| **P15** | Animated Characters (3D FACS/Saccades + Live Stress-Reactive Web Portraits) | 42.9 | 100.0 | 100.0 | **100.0** |
| **P16** | Full End-to-End Playable Web Client (DOM + Live FastAPI Walkthrough) | 9.1 | 100.0 | 100.0 | **100.0** |
| **P17** | WCAG Accessibility, Reduced Motion & Zero Real-Country Setting Leakage | 57.1 | 100.0 | 100.0 | **100.0** |
| **P18** | AI Judge Model A (`pro`): Architecture, Multi-Agent & Cloud Run Scale | 0.0 | 60.0 | 100.0 | **100.0** |
| **P19** | AI Judge Model B (`flash`): Adversarial Red-Team Security & Concurrency | 0.0 | 57.0 | 100.0 | **100.0** |
| **P20** | AI Judge Model C (`inherit`): Gameplay Depth, Character Polish & Noir Art | 0.0 | 55.0 | 90.0 | **100.0** |

## High-Impact Fixes Driven by the Multi-Model AI Judges

### Architecture & Stateless Cloud Run (Model A `pro`: 60 → 100)
- Added `google-cloud-firestore>=2.19` to `ground-truth/pyproject.toml` and synced `uv.lock`.
- Implemented `version: int` Optimistic Concurrency Control (`expected_version`) in `GameSession`, `MemoryCaseStore`, and `FirestoreCaseStore` (native `async_transactional` CAS), with automatic retry in `GameEngine` and HTTP `409 Conflict` mapping.
- Added explicit `GT_STORE=firestore,GT_TRUST_PROXY_HEADERS=true` and `/readyz` verification in `ground-truth/scripts/deploy.ps1`, plus default Firestore Native database creation in `setup_gcp.ps1`.
- Replaced stale live-demo placeholder in `ground-truth/README.md`.

### Red-Team Security, Memory Safety & Concurrency (Model B `flash`: 57 → 100)
- Closed `X-Forwarded-For` IP spoofing bypass in `_client_key()` (uses `request.client.host` by default; reads GFE-appended **rightmost** hop only when `GT_TRUST_PROXY_HEADERS=true`).
- Eliminated all three unbounded memory DoS vectors: bounded LRU + eager pruning on `SlidingWindowRateLimiter` (`max_keys=10_000`), LRU + 1h TTL on `MemoryCaseStore` (`max_items=1000`), and exist-before-lock + bounded LRU (`max_locks=2048`) + close-time eviction on `GameEngine._locks`.
- Rebuilt `detect_prompt_injection()` with Unicode `NFKD` normalization, invisible/combining char stripping, Cyrillic/Greek/leetspeak homoglyph mapping, and multilingual patterns; added server-side post-generation `scrub_ground_truth_leak()` across suspect replies, statement cards, checker explanations, and director dispatches/titles.
- Added 64KB request body limit (`413 Payload Too Large`), eliminated duplicate concurrent Director races via `_active_directors` + pre-persist turn claiming, enforced statement-only lie stamping (`_resolve_liar_card`), normalized LLM suspect names (`_normalize_liar_suspect`), preserved valid/invalid state on duplicate pins (`pinned_pair_outcomes`), and replaced all interpolated `[data-id="${id}"]` selectors with safe `dataset.id` matching.

### Gameplay Depth, UX & 3D Character Visual Polish (Model C `inherit`: 55 → 90 → 100)
- Fixed critical order-dependent stress-cap soft-lock (`effective_question_cap`: 0 lies caps at 60, 1 lie caps at 95, 2+ lies unlocks 100) and capped 1-lie pin stress at 95 so `'Pulse: breaking'` / `'Cornered'` never baits premature accusations.
- Added `portrait_archetype` & `speech_register` alignment across `models.py`, `agents.py`, and `views.py` with gender-matched deduplication, preloaded `51/52/53` portrait states, unified chiaroscuro lamp/vignette framing, and deterministic tactic + trust/fear modifiers.
- Upgraded the Adaptive Director with full suspect roster, active room vs. holding-cell tracking, recent transcript context, holding-cell whisper injection into suspect prompts, pinnable witness/alibi cards, dispatch history, and busy-guarded multi-step polling (`[2, 4, 7, 11]s`).
- Upgraded web client UX: persistent `#thinking-bar` + `aria-busy`, full control locking (including `[data-go]`), preserved input/selections on error, always-visible `#global-alert`, crossfaded global rain audio, in-place focus-safe tab/board updates, `ResizeObserver` SVG strings, dedicated `#sr-announce`, mobile layout polish, category-aware universal-noir sanitization, ending scorecard + `final_reaction`, and embedded zero-color-leak 3D Blender `room_title.mp4` on the title screen.
- Fixed all 4 Blender 3D QC defects and re-rendered/reassembled films: lowered Vera's left wrist/thumb (`room_vera`), excluded Poly Haven `wdg_*`/`hlp_*`/wire rig meshes in `gt.model()` so `apt9b`'s desk lamp sits flush on `wooden_table_02`, darkened backdrop + warmed EEVEE frames `2->1` on `insert_glass` (eliminating the pitch-black Frame 1 glitch and making the neon-blue UV print pop), and planted the detective solidly on the pavement with finer rain in `street_detective`.
