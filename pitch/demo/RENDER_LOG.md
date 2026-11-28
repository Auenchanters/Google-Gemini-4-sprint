# Ground Truth — Render Timing & GPU Budget Log (DLV-12)

**Hardware:** NVIDIA RTX 3050 6 GB Laptop GPU · Blender 5.2.2 LTS headless · ffmpeg libx264 · ~44.6 GB free disk at start.  
**Hard Overnight Budget:** Keep total GPU render time comfortably under 5 hours (`300 min`).  
**Renderer Policy:** Blender 5.2 `BLENDER_EEVEE` (`12 spp`, volumetric tile `8 px`, raytraced specular, Raw linear EXR -> `sif.render.develop`) for all animation sequences; Cycles only for Gate 3 direction probes.

---

## Measured Benchmarks & Pre-Render Estimates (DLV-12)

| Stage | Engine & Settings | Measured Sample (Warm) | Planned Frames | Pre-Render Estimate | Actual Time | Notes |
|---|---|---|---:|---:|---:|---|
| Gate 3 Direction Probes (`D04`, `D11`, `D24`) | Cycles preview (960×540, 64–192 spp) | D04 26.7 s · D11 6.1 s · D24 12.5 s | 3 | 2.5 min | 2.1 min | Confirmed Cycles exceeds overnight budget for full sequences; EEVEE selected. |
| Gate 5 Hero v1 (`hero_bench`) | EEVEE 1080p, 20 spp, vol tile 2px | 8.91–9.40 s/f | 3 | — | 0.7 min | Diagnosed SSS skin warmth, backwards chair, oversized lamp, and heavy 2px volumetrics. |
| Gate 5 Hero v2/v3 (`hero_v2`, `hero_v3`) | EEVEE 1080p, 12 spp, vol tile 8px | **5.85 s/f** | 4 | — | 1.7 min | **APPROVED Gate 5 Hero (`look_v001`)** -> `pitch/demo/hero_frame.png`. Pure monochrome, hanging steel lamp, concrete enclosure, desk reflection. |
| World Stills (`crime_v2/v3`, `twist_v2`) | EEVEE 1080p, 12 spp, vol tile 8px | **3.28–3.45 s/f** | 5 | — | 0.5 min | Crisp UV fingerprint whorl, flat knife + crimson spatter, neon-blue glass dispatch slab. |
| Demo Bench (`s08_checker_xray`, `s13_architecture`) | EEVEE 1080p, 12 spp, vol tile 8px | **2.06–3.08 s/f** | 5 | — | 0.6 min | Confirmed fast desk rendering (~2.3 s/f avg across live UI + architecture + end card). |
| **Batch A: 5 In-Game Videos + Shared Act 1/3 3D** | EEVEE 1080p, 10 spp, vol tile 8px | `room_loop` 2.4s · `crime` 3.1s · `twist` 3.0s · `wrong_room` 2.4s · `intro_room` 5.5s · `confession` 5.0s · `street` ~9s | 1,530 | **~118 min** | *running* | Produces `room_loop`, `intro`, `twist`, `confession`, `wrong_suspect` AND reuses Act 1 (`s01`–`s03`) + 3D Confession (`s11`) + Rest (`s12`) for the Demo Film! |
| **Batch B: Gate 6 Proof + Full Demo Desk (`s04`–`s14`)** | EEVEE 1080p, 10 spp, vol tile 8px | **~2.1 s/f** (twin frames ~4.5 s/f × 48 f) | 2,835 | **~102 min** | *pending* | Includes Gate 6 12s proof (`s08_checker_xray` + margins), live Cloud Run UI slabs, 3D Architecture, End Card. |
| **Total Overnight Render Plan** | Full 1920×1080 30 fps | — | **4,365** | **~220 min (3.7 h)** | — | Comfortably under the 5-hour (300 min) hardware ceiling with ~80 min margin for QA/fixes. |
