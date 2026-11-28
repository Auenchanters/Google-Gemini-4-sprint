# Kaggle Writeup: Ground Truth

The project's submission to Gemini 4 Sprints, Bangalore Edition (28 Nov 2026), as posted on Kaggle:
https://www.kaggle.com/competitions/gemini-4-sprints-bangalore-edition/writeups/ground-truth-a-noir-interrogation-game-where-ever

---

**Title:** Ground Truth: a noir game where every suspect is a live Gemini agent

**Subtitle:** Three Gemini 4 Neon agents each know only part of a hidden crime. Pin their lies against the evidence and earn a confession that can't be prompt-hacked.

---

## The problem

Mystery games run on dialogue trees. You pick from three scripted lines, and the "interrogation" is a menu. Large language models can make characters talk freely, but a chatbot suspect has the opposite problem: ask it the right way and it confesses, so there's no game left.

Ground Truth is for players who like detective games and want suspects who actually answer what they ask. It also shows game developers one way to build AI characters who stay fair: each knows only what it should, lies like a person would, and can only be beaten by playing well.

## What it does

Every game, Gemini writes a new murder in a rain-soaked, timeless fictional city: a hidden minute-by-minute timeline, three suspects with their own secrets, and the evidence left behind.

1. **Interrogate.** Ask any suspect anything, in your own words, using one of four tactics: good cop, bad cop, bluff or silence. Their stress, trust and fear move with every answer.
2. **Catch the lies.** Every claim a suspect makes lands on an evidence board. Pin a statement against a piece of evidence. A separate Checker agent compares the pin with the hidden timeline and rules whether the lie is proven.
3. **Pressure has rules.** Questions alone can only push a suspect's stress to 60. One proven lie raises the ceiling to 95; two let them reach the breaking point.
4. **The case fights back.** Every third question, a Director agent reviews your progress in the background and drops a new dispatch, a lead or a whisper from the holding cell.
5. **Accuse.** Accuse the suspect you broke and they confess, and the whole hidden timeline is revealed. Accuse the wrong one and the killer walks.

Even the innocent suspects lie, because each has a private secret to protect.

## How I used Gemini

One model, `gemini-4-neon` at medium thinking on Vertex AI, plays four agent roles:

| Agent | What it can see | What it does |
|---|---|---|
| **Case Architect** | Nothing; it creates the case | Writes the timeline (6 to 9 events), three suspects, their secrets and 4 to 5 pieces of evidence |
| **Suspect × 3** | Only the events that suspect took part in or witnessed, plus their own secret | Answers free-form questions in character and decides what to hide |
| **Contradiction Checker** | The full hidden timeline | Rules whether a pinned statement really contradicts it |
| **Director** | The player's progress | Runs in the background and adds twists without making the player wait |

What keeps it fair:

- **Structured output only.** Every Gemini response is validated against a Pydantic JSON schema before the game uses it. Nothing parses free text.
- **Isolated knowledge.** Each suspect's prompt contains only that suspect's slice of the timeline, so a suspect can't leak what they never saw.
- **Rules live in code, not in prompts.** The stress caps and the two-proven-lies rule are enforced by the game engine. That's why a confession can't be talked out of a suspect.
- **The truth stays on the server.** The browser only gets a public view. The culprit and timeline are revealed only when the case ends.
- **Player input is checked.** Prompt-injection attempts are detected, requests are size- and rate-limited, and real-world place names are filtered to keep the city universal.

## Architecture

![Architecture](https://raw.githubusercontent.com/Auenchanters/Google-Gemini-4-sprint/main/docs/media/architecture.webp)

- **Client:** plain HTML, CSS and JavaScript, with no framework and no build step. It has a living UI: the room slowly pushes in, the lamp sways when a subway train rumbles past, portraits breathe, replies type out, and the red string draws itself across the board. All of it respects reduced-motion settings.
- **Server:** FastAPI (Python 3.13) in one container on Google Cloud Run, built by Cloud Build.
- **AI:** Gemini 4 Neon on Vertex AI. There's no API key: Cloud Run authenticates as its service account.
- **State:** Cloud Firestore with optimistic concurrency, so the game works across Cloud Run instances.
- **Cinematics:** five in-game cutscenes and the demo film were rendered in Blender 5.2 (EEVEE). The art follows a strict rule: grayscale everywhere, with neon red or blue only on clues.
- **Quality:** 36 tests at 96.5% coverage, plus Ruff, strict mypy and GitHub Actions CI.

## How to test it

No sign-in is needed.

1. Open the live app, choose to start a new case, and wait about 40 to 50 seconds while Gemini writes the crime.
2. Read the briefing, then question a suspect: pick a tactic and type any question. Each reply takes about 15 to 25 seconds.
3. Open the Evidence board, select one suspect statement and one evidence card that contradicts it, then press Pin Contradiction to get the Checker's ruling.
4. Prove two lies against the same suspect to break them, then accuse them.

Every line a suspect says comes from a live Gemini call, and every case is new.

## Links

- **Live app (Cloud Run):** https://ground-truth-fkxb2bf5qa-el.a.run.app
- **Source code:** https://github.com/Auenchanters/Google-Gemini-4-sprint. The README has setup and run steps; the game itself is in `ground-truth/`.
- **Demo video (2:16):** https://youtu.be/D5oGu568gPk
