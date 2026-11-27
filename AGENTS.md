# Gemini 4 Sprint workspace

The game lives in `ground-truth/`. Its instructions are in `ground-truth/AGENTS.md`; read that file before doing anything, then `ground-truth/docs/BUILD_PLAN.md`.

@ground-truth/AGENTS.md

| Folder | What |
|---|---|
| `ground-truth/` | The game (git repo): code, tests, docs, deploy script, web assets |
| `art/` | Art pipeline and source images (see `art/README.md`) |
| `pitch/` | Application text, slide deck (PPTX and PDF) |
| `resources/` | `clone_resources.ps1` for the external libraries (reference only, not used by the game) |
| `studio/` | Studio in a Folder v1.2: Blender film studio + art-direction method (read `studio/AGENTS.md`). Its skills are installed in `.agents/skills/`. **Paid licence: `studio/` and `.agents/` are git-ignored; never commit, copy or quote its files (code, skills, rule cards, PDFs, models, stems) into this repo.** Renders, screenshots and films you make with it are ours and may be committed; its fonts are OFL (copy with their `OFL-*.txt`). |
