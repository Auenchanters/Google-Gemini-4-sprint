# External resources

Libraries collected on 25 November 2026. All links checked on GitHub that day (active, open source).

## Verdict for this build

Ground Truth is a **browser game served from Cloud Run**: FastAPI plus plain HTML/CSS/JS, with the depth coming from Gemini agents. The libraries below are C++ or Godot libraries for **native 3D games**. None of them plugs into this stack, and a one-day sprint has no time to switch engines. **Do not add them to this repo.** They are kept here as a reference for a possible 3D version later.

The one that could matter for the web build is **EffekseerForWebGL** (particle effects in the browser, for example for the confession moment). Even that is optional: CSS animation covers the same need with no dependency.

## The list

| Library | What it does | Repository | Licence | Fits this build? |
|---|---|---|---|---|
| Jolt Physics | Rigid-body physics and collision (used in Horizon Forbidden West, Death Stranding 2) | https://github.com/jrouwe/JoltPhysics | MIT | No: no physics in an interrogation game |
| Godot Jolt | Jolt as a Godot extension (Godot 4.4+ also ships Jolt built in) | https://github.com/godot-jolt/godot-jolt | MIT | No |
| Terrain3D | Large editable terrain for Godot 4 (sculpt, paint, foliage) | https://github.com/TokisanGames/Terrain3D | MIT | No: no open world |
| Effekseer | Particle effects editor and runtime | https://github.com/effekseer/Effekseer | MIT | No (native) |
| Effekseer for Godot 4 | Effekseer runtime inside Godot | https://github.com/effekseer/EffekseerForGodot4 | MIT | No |
| Effekseer for WebGL | Effekseer runtime in the browser | https://github.com/effekseer/EffekseerForWebGL | MIT | Optional, stretch only |
| Voxel Tools for Godot | Diggable, destructible voxel worlds with streaming | https://github.com/Zylann/godot_voxel | MIT | No |
| Recast Navigation | Navmeshes and crowd simulation for NPC pathfinding | https://github.com/recastnavigation/recastnavigation | Zlib | No: NPCs do not move around a level |
| Material Maker | Procedural texture authoring tool (based on Godot) | https://github.com/RodZill4/material-maker | MIT | No: art is already generated |
| ozz-animation | C++ skeletal animation runtime | https://github.com/guillaumeblanc/ozz-animation | Custom (MIT-style) | No: 2D still images |
| meshoptimizer | Makes 3D meshes smaller and faster to render | https://github.com/zeux/meshoptimizer | MIT | No: no 3D meshes |
| FastNoise2 | SIMD noise for procedural terrain | https://github.com/Auburn/FastNoise2 | MIT | No |
| The Forge | Cross-platform rendering framework for a custom engine (2.4 GB) | https://github.com/ConfettiFX/The-Forge | Apache-2.0 | No |

## Getting the source, if you want it

From the project root (the folder above `ground-truth`), run `resources/clone_resources.ps1`. It shallow-clones each repository into `resources/vendor/`, outside the game repo, so the game stays small. Material Maker (0.8 GB) and The Forge (2.4 GB) are skipped unless you pass `-IncludeHeavy`.
