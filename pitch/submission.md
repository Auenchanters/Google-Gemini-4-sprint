# Gemini 4 Sprint application: Ground Truth

## Idea in brief (max 250 words)

Ground Truth is an AI noir interrogation game where suspects can lie, because they know the truth.

Today's LLM-powered NPCs are improv actors. With no underlying truth, they contradict themselves at random, can be sweet-talked into confessing, and every mystery collapses into guessing. Ground Truth fixes this with a multi-agent design built on the Gemini API.

At the start of each case, a Case Architect agent generates a hidden, minute-by-minute timeline of a crime night: who was where, and who did it. Cases are set in Indian cities, like a Mumbai chawl or a Bengaluru startup. Three Suspect agents each receive only their slice of that timeline, plus a private secret (an affair, a debt) that makes even innocent people lie. Every reply updates hidden stress, trust and fear meters through structured output, so suspects slip, stonewall or break believably.

Players interrogate with tactics (good cop, bad cop, bluff, silence) and pin conflicting statements on an evidence board. A Contradiction Checker agent verifies each claim against the hidden timeline: real catches raise pressure, false ones cost credibility. Confessions cannot be prompt-hacked; they are earned. A Director agent watches the player's progress and adapts the case live, bringing in a new witness when they are stuck or collapsing an alibi when they are cruising.

The result is replayable, procedurally generated mysteries with NPCs that reason, deceive and react, and a reusable pattern for any game that needs consistent, believable characters. Live on Cloud Run.

## Google tech stack

Gemini API through Google AI Studio and the Google Gen AI SDK: Gemini Pro for case generation and the Contradiction Checker, Gemini Flash for low-latency suspect dialogue. Structured output (JSON schema) for each NPC's hidden state, and function calling for evidence and interrogation tactics. Agent Development Kit (ADK) to orchestrate the Case Architect, Suspect, Director and Checker agents. Firestore for case and session state. Antigravity for building, then Cloud Build and Cloud Run for deployment, with the API key in Secret Manager. Stretch goals: the Gemini Live API for a distinct voice per suspect, and Gemini image generation (Nano Banana) for evidence images that match the timeline.

## Explainer deck

3 slides: https://claude.ai/artifact/8XA63rWMFBEoPctPqR85z1 (export as PDF to upload).
