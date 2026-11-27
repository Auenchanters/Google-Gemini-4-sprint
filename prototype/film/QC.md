# Film QC loop

Run after every render: `sh qc.sh` builds one contact sheet per shot (a frame every second) in `out/qc/`, then look at
each sheet and at full-size frames of anything suspicious. A shot ships only when every box below is ticked for it.

## Checklist (every shot)
- Nothing pokes through a floor, table, wall or body. Props rest on their surface.
- Chairs face the way people sit in them; bodies sit on seats, not beside or inside them.
- People move: breathing and head motion at least; no frozen mannequins.
- No flat placeholder shapes: blood, prints, glass and paper are real shapes and materials.
- Rain: short thin streaks that catch light, no even white lines and no glowing dots.
- No pattern over the whole frame (volumetric aliasing, moiré), no blown white areas larger than a highlight.
- Clocks and watches show the story time: pocket watch 10:50, lobby clock 10:45.
- Colour only on clues (blood red, print blue); everything else grey.
- No overlay graphics that do not line up with the picture.

## Defects found on 26 Nov (v2 films) and the fix
| Shot | Defect | Fix |
|---|---|---|
| all interiors | woven ripple pattern over every surface | volumetric tile 4 px -> 2 px, 128 samples (`gt.reset`) |
| street_crane, street_detective, room windows | rain = long even white lines, glowing splash dots | 0.19 m streaks, 1.8 mm, clear water (no emission), per-drop size jitter, 140k drops, lens DOF (`gt.rain`) |
| street_crane | windows = identical striped rectangles | room glow, blinds at random heights, curtains, per-window brightness (`gt.window`) |
| street_crane | hard triangular uplight cones | soft-edged wider uplights |
| apt9b | dead body in a stiff pose, arm in the air | body under a cloth-simulated sheet, shoes showing |
| apt9b | blood = flat red rectangle | procedural pool: irregular rim, satellite drops, wet coat (`blood_pool`) |
| apt9b, insert_watch | watch half sunk into the floor, knife standing in the floor, lamp clamp through the table, rocking chair floating | `gt.model(ground=True)` rests every prop on its surface; watch lies face up; knife lies flat |
| insert_watch | hands not set | `set_hands` reads each hand's angle from its tip and turns it to 10:50 |
| insert_glass | glass = a frosted box, print = blue rectangle | lathed tumbler with refraction and whisky; whorled fingerprint (`tumbler`, `fingerprint`) |
| room_* | suspect sits behind a chair turned backwards; table and chairs blown to white | chairs turned to face -Y; key 900 -> 350 W; chair albedo x0.35 |
| room_*, lobby, street | characters frozen | `chars.idle`: breathing, head and neck motion; Leon broken sobs |
| lobby | Vera buried inside the stairs (only a hand visible); wall clock lying flat in mid-air | Vera at the foot of the stairs, lit; clock flat on the wall at 10:45 |
| lobby_desk | lamp head out of frame, lamp through the table | wider lens, lamp grounded and scaled 0.7 |
| lobby_leon | Leon beside a backwards chair, legs through the table | chair and Leon turned and moved back |
| room_* (user review) | a chair between the camera and every suspect | foreground chair only in the title shot |
| room_* (user review) | faces small, soft and flat grey | 65 mm head-and-shoulders, focus on the face (`chars.face`), hard FaceKey from the lamp side |
| room_ada (user review) | crossed arms: one hand sunk into the other sleeve | pose standing at ease, hands behind her back |
| room_leon_broken (user review) | hands-over-face pose pushed fingers into the face | sitting pose, head and back bowed 28 deg (`idle(bow=)`), sobbing breath |
| room_title (user review) | detective's back looked stiff and mannequin-like | backlit silhouette: rim light, fill nearly off |
| room_* | metal desk top clipped to white | desk albedo x0.4 |
| street_crane | lit windows read as white tiles | window glow strengths halved |

## Character & shader upgrades on 27 Nov (v5 films)
| Shot | Defect | Fix |
|---|---|---|
| all character shots & apt9b | Skin rendered in peach/flesh colour (violating strict grayscale rule) because `gt.desaturate` skipped MPFB `ENHANCED_SSS` node groups and chromatic SSS radii | Recursive `_desaturate_tree` in `gt.py` traversing all node groups + neutralizing `Subsurface Radius` to `(0.35, 0.35, 0.35)` |
| room_leon, room_leon_broken, lobby_leon | Striped pajama shirt and smooth clay-cap hair; flat front light | `male_casualsuit01` (loosened collar shirt) + `short04` receding hairline matching concept art 51–53; raking Rembrandt `FaceKey` + `SuspectRim` |
| room_vera | Turned 60° away from camera, bob hair hiding eye, frozen raised hand | Angled toward camera with `long01` flowing hair, relaxed left arm, poised head turn toward lens |
| room_ada | `FaceKey` aimed at `(0, 1.15)` while Ada stood at `x=0.9`, leaving her dark and flat | Aimed side-raked `FaceKey` + `SuspectRim` directly at Ada; added deliberate head turn and icy gaze |
| street_detective | White shirt/collar geometry clipping through both suit shoulders; coloured hands | Switched to `toigo_male_double-breasted_suit` + `short04` under `elvs_male_trilby_hat`; zero clipping, pure monochrome |
| all character shots | Frozen faces, zero eye blinks, dead gaze, static arms | Added MPFB FACS shape keys (natural asymmetric blinks, mood-driven brow/mouth micro-acting), crisp `eye.L/R` micro-saccades, jaw tension, and shoulder/arm/wrist secondary motion in `chars.py` |
| lobby_leon | Flat grey dawn lighting | Added raking `DawnShaft` spot for noir chiaroscuro contrast |

Note: the films only change in the game after `python assemble.py` (and a cache-bust of `film_<name>.mp4?v=` in cutscene.js).
