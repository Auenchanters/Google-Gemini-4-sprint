# Ground Truth — Render Timing & GPU Budget Log

**Hardware:** NVIDIA RTX 3050 6 GB Laptop GPU · Blender 5.2.2 LTS headless · ffmpeg 8.0.1 libx264 · ~44.6 GB free disk at start.  
**Hard Overnight Budget:** Keep total GPU render time comfortably under 5 hours (`300 min`).  
**Renderer Policy:** Blender 5.2 `BLENDER_EEVEE` (`6–12 spp`, volumetric tile `8 px`, raytraced specular, Raw linear EXR → photographic develop) for all animation sequences; Cycles only for direction probe stills.

---

## Measured Benchmarks & Actual Timings

| Stage | Engine & Settings | Measured Rate | Frames | Actual Time | Output & Notes |
|---|---|---|---:|---:|---|
| Gate 3 Direction Probes (`D04`, `D11`, `D24`) | Cycles preview (960×540, 64–192 spp) | 6.1–26.7 s/f | 3 | 2.1 min | Selected monochrome noir `D04+D12`; EEVEE chosen for animation budget. |
| Gate 5 Hero Calibration (`hero_v1–v3`) | EEVEE 1080p, 12 spp, vol tile 8px | 5.85 s/f | 7 | 2.4 min | Locked `pitch/demo/hero_frame.png` (APL 48.8, YUV p10=36.6 mean=57.8). |
| World & Desk Spot Benches | EEVEE 1080p, 12 spp, vol tile 8px | 2.06–3.45 s/f | 10 | 1.1 min | Validated UV glass, flat knife, smoked glass, and conduit timing. |
| **Batch A: 5 Live-Game Cutscenes + Shared Act 1/3 EXRs** | EEVEE 1080p, 10 spp, vol tile 8px | 2.1–11.6 s/f | 1,530 | 195 min GPU + 19 min dev/mux | Shipped `intro.mp4` (4.67 MB), `twist.mp4` (1.16 MB), `confession.mp4` (2.30 MB), `wrong_suspect.mp4` (2.88 MB), `room_loop.mp4` (0.96 MB) + 5 posters. Re-graded room shots (`7e46a86`) to match `hero_frame.png` blacks (`p10=18.6–28.7`). |
| **Batch B (Pass 1): Demo Desk (`s04–s14`)** | EEVEE 1080p, 7–9 spp (`s14` static hold reused after f3720) | 1.69–2.71 s/f | 2,944 renders | ~84 min GPU | Produced full 4,020-frame demo bank & Gate 6 Proof in Motion (`s07→s08`). |
| **Batch C (QA Remediation Pass): Fixed Safe-Zone Shots (`s04–s10`, `s11_ui`, `s13`)** | EEVEE 1080p, 6 spp (`50 mm` / `35 mm` framing, satin glass, locked `s07→s08`) | **0.81–1.26 s/f** | 2,835 renders | **~42 min GPU** | Eliminated all blind-judge edge clipping (`s13` shows all 8 modules unclipped), locked `f1799→f1800` registration, and switched Checker `X`/`L` to edge-preserving readable passes. |
| **Final Develop, 2-Pass Master Encode, QA & README GIFs** | 4 CPU workers (`IMWRITE_PNG_COMPRESSION=1`) + 2-pass `libx264` (`5.25 Mbps`) | 0.58 fps dev · 2-pass ~3.5 min | 4,020 film frames (`4,080` w/ 2 s tail) | ~60 min CPU | **`ground-truth-demo.mp4` = 87.24 MB** (`< 95 MB` / `< 100 MB` GitHub PASS); **`ground-truth-demo-light.mp4` = 19.35 MB** (`< 25 MB` PASS); all 5 README GIFs `< 1.5 MB`. |
| **Total GPU Render Time** | Full 1920×1080 @ 30 fps | — | — | **~326 min** (incl. full QA remediation re-render) | All temporary multi-GB EXR/PNG frame banks cleaned after final QA verification. |
