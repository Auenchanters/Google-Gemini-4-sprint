"""Game domain models: hidden case, suspects, meters, structured agent outputs, and session state.

Case and agent reply schemas double as Gemini response schemas, so every field carries a
description that the model reads as an instruction.
"""

from typing import Literal, Self

from pydantic import BaseModel, Field, model_validator

METER_MIN = 0
METER_MAX = 100
SUSPECT_COUNT = 3
QUESTION_STRESS_CAP = 60
BREAK_THRESHOLD = 100
MIN_PROVEN_CONTRADICTIONS = 2
INITIAL_CREDIBILITY = 3

Tactic = Literal["good_cop", "bad_cop", "bluff", "silence"]
AccentColor = Literal["red", "blue"] | None
CardKind = Literal["evidence", "statement"]
GameStatus = Literal["active", "won", "lost"]
PortraitArchetype = Literal[
    "porter",
    "singer",
    "lawyer",
    "landlord",
    "founder",
    "vendor",
]
DirectorActionType = Literal[
    "none",
    "inject_evidence",
    "reveal_witness_tip",
    "crack_alibi",
    "holding_cell_rumor",
]

# Approved noir asset IDs grouped for consistent procedural mapping.
VALID_EVIDENCE_ASSET_IDS = frozenset(range(29, 43))
SUSPECT_PORTRAIT_FILES: tuple[str, str, str] = (
    "assets/characters/51_suspect-state-calm.webp",
    "assets/characters/05_suspect-nightclub-singer.webp",
    "assets/characters/07_suspect-corporate-lawyer.webp",
)


class TimelineEvent(BaseModel):
    """One moment of the crime night. Only the Case Architect and Checker see all of them."""

    minute: int = Field(ge=0, description="Minutes after the timeline starts (chronological).")
    location: str = Field(min_length=1, description="Where it happened.")
    actors: list[str] = Field(
        min_length=1,
        description="People taking part: suspect ids (s1, s2, s3) for suspects; "
        "a plain name only for anyone else, such as the victim.",
    )
    action: str = Field(min_length=1, description="What happened, in one sentence.")
    witnessed_by: list[str] = Field(default_factory=list, description="Suspect ids who saw it.")


class EvidenceItem(BaseModel):
    """A physical clue recovered at the scene and pinned to the evidence board at case start."""

    evidence_id: str = Field(min_length=1, description="Short unique id, e.g. ev1.")
    title: str = Field(min_length=1, description="Short label for the evidence card.")
    description: str = Field(
        min_length=1, description="Factual forensic observation tied to the timeline."
    )
    accent: AccentColor = Field(
        default=None,
        description="Optional neon clue accent: 'red' for blood/lipstick, 'blue' for UV/prints.",
    )
    asset_id: int = Field(
        default=37,
        ge=29,
        le=42,
        description="Evidence art asset id between 29 and 42.",
    )


class Suspect(BaseModel):
    """A person of interest, including the unrelated private secret they hide."""

    suspect_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    role: str = Field(
        min_length=1, description="Relationship to the victim, e.g. night porter or lounge singer."
    )
    personality: str = Field(min_length=1, description="How they talk and react under pressure.")
    speech_register: str = Field(
        default="",
        description="Distinct speech rhythm, idioms, and cadence setting their voice apart.",
    )
    portrait_archetype: PortraitArchetype = Field(
        default="porter",
        description=(
            "Visual archetype matching character gender/appearance: "
            "'porter' (mustachioed man, 3-state reactive art), "
            "'singer' (glamorous woman), 'lawyer' (sharp suited woman), "
            "'landlord' (stern older man), 'founder' (young suited man), "
            "'vendor' (weathered working-class witness)."
        ),
    )
    secret: str = Field(
        min_length=1, description="Something they hide that is unrelated to the murder."
    )
    alibi: str = Field(min_length=1, description="The story they will tell about where they were.")


class Case(BaseModel):
    """The ground truth for one game. Never sent directly to the browser."""

    title: str = Field(min_length=1)
    city: str = Field(
        min_length=1,
        description="A fictional rain-soaked noir city, not tied to any real country.",
    )
    setting: str = Field(
        min_length=1,
        description="The specific place, e.g. a tenement block or a late-night office.",
    )
    victim: str = Field(min_length=1)
    culprit_id: str = Field(min_length=1, description="suspect_id of the person who did it.")
    suspects: list[Suspect] = Field(min_length=SUSPECT_COUNT, max_length=SUSPECT_COUNT)
    timeline: list[TimelineEvent] = Field(min_length=1)
    evidence: list[EvidenceItem] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_suspect_references(self) -> Self:
        """Ensure suspect ids are unique, culprit_id is valid, and timeline is chronological."""
        ids = [s.suspect_id for s in self.suspects]
        if len(set(ids)) != len(ids):
            raise ValueError("suspect_id values must be unique")
        if self.culprit_id not in ids:
            raise ValueError(f"culprit_id {self.culprit_id!r} must match one of the suspects")
        minutes = [e.minute for e in self.timeline]
        if minutes != sorted(minutes):
            raise ValueError("timeline events must be in non-decreasing chronological order")
        ev_ids = [e.evidence_id for e in self.evidence]
        if len(set(ev_ids)) != len(ev_ids):
            raise ValueError("evidence_id values must be unique")
        return self


class Meters(BaseModel):
    """A suspect's hidden emotional state; it shapes every reply."""

    stress: int = Field(default=20, ge=METER_MIN, le=METER_MAX)
    trust: int = Field(default=50, ge=METER_MIN, le=METER_MAX)
    fear: int = Field(default=20, ge=METER_MIN, le=METER_MAX)


class SuspectReply(BaseModel):
    """Structured output returned by a Suspect agent for one interrogation turn."""

    dialogue: str = Field(
        min_length=1, description="In-character spoken response (1-3 noir sentences)."
    )
    mannerism: str = Field(
        default="",
        description="Brief stage direction in parentheses, e.g. '(He adjusts his collar.)'.",
    )
    statement_card: str = Field(
        default="",
        description=(
            "Concise 1-sentence verifiable factual claim from the reply to pin on the evidence "
            "board, or empty string if the suspect only deflected without making a factual claim."
        ),
    )
    stress_delta: int = Field(
        default=4, ge=-15, le=20, description="Change to suspect stress (-15 to +20)."
    )
    trust_delta: int = Field(
        default=0, ge=-20, le=20, description="Change to suspect trust (-20 to +20)."
    )
    fear_delta: int = Field(
        default=2, ge=-15, le=20, description="Change to suspect fear (-15 to +20)."
    )
    reveals_secret: bool = Field(
        default=False, description="True only if the suspect just confessed their private secret."
    )
    willing_to_confess: bool = Field(
        default=False,
        description="Model hint only; server code strictly enforces confession eligibility.",
    )


class ContradictionVerdict(BaseModel):
    """Structured verdict returned by the Contradiction Checker agent."""

    valid: bool = Field(
        description="True only if the two pinned cards genuinely contradict each other."
    )
    liar_suspect_id: str | None = Field(
        default=None,
        description="suspect_id whose statement is proven false by the hidden timeline, if valid.",
    )
    contradicted_card_id: str | None = Field(
        default=None, description="card_id of the false statement card, if valid."
    )
    explanation: str = Field(
        min_length=1, description="Concise forensic rationale for the detective (no secret leaks)."
    )
    stress_impact: int = Field(
        default=0, ge=0, le=45, description="Stress added to the caught liar (35-45 when valid)."
    )


class DirectorAction(BaseModel):
    """Structured adaptive move returned by the background Director agent."""

    action_type: DirectorActionType = Field(
        default="none", description="Type of adaptive intervention to keep pacing sharp."
    )
    headline: str = Field(default="", description="Short noir dispatch title.")
    detail: str = Field(
        default="", description="One-sentence dispatch note shown to the detective."
    )
    new_evidence_title: str | None = Field(
        default=None, description="Title of a new forensic or witness card if adding a lead."
    )
    new_evidence_description: str | None = Field(
        default=None, description="Factual description of the new card if adding a lead."
    )
    accent: AccentColor = Field(default="blue", description="Neon accent for injected evidence.")
    asset_id: int = Field(default=38, ge=29, le=42, description="Art asset id (29..42).")
    holding_cell_whisper: str = Field(
        default="",
        description="Optional overheard exchange between waiting suspects in the holding cell.",
    )
    target_suspect_id: str | None = Field(
        default=None, description="Optional suspect_id affected by a subtle stress nudge."
    )
    stress_nudge: int = Field(default=0, ge=-10, le=10)


class ConfessionSpeech(BaseModel):
    """Structured final confession generated only after the culprit is broken."""

    confession: str = Field(
        min_length=1, description="Full noir confession consistent with the hidden timeline."
    )
    final_reaction: str = Field(
        min_length=1, description="Closing stage direction under the interrogation lamp."
    )


class BoardCard(BaseModel):
    """A single card (recovered evidence or suspect statement) pinned on the evidence board."""

    card_id: str = Field(min_length=1)
    kind: CardKind
    title: str = Field(min_length=1)
    text: str = Field(min_length=1)
    suspect_id: str | None = None
    accent: AccentColor = None
    asset_id: int | None = None
    proven_lie: bool = False


class ProvenPin(BaseModel):
    """A verified contradiction linking two cards on the evidence board."""

    card_a: str
    card_b: str
    liar_card_id: str
    liar_suspect_id: str
    explanation: str


class TranscriptEntry(BaseModel):
    """One turn in the interrogation log."""

    speaker: str
    suspect_id: str | None = None
    tactic: Tactic | None = None
    text: str
    mannerism: str = ""
    card_id: str | None = None


class DirectorDispatch(BaseModel):
    """An adaptive event emitted by the background Director."""

    turn: int
    action_type: DirectorActionType
    headline: str
    detail: str
    holding_cell_whisper: str = ""
    card_id: str | None = None
    accent: AccentColor = None


class GameSession(BaseModel):
    """Complete server-side session state (stored in Firestore or memory; never sent raw)."""

    case_id: str = Field(min_length=1)
    case: Case
    version: int = Field(default=0, ge=0)
    status: GameStatus = "active"
    credibility: int = Field(default=INITIAL_CREDIBILITY, ge=0, le=INITIAL_CREDIBILITY)
    turn_count: int = Field(default=0, ge=0)
    turns_since_pin: int = Field(default=0, ge=0)
    active_suspect_id: str | None = None
    meters: dict[str, Meters] = Field(default_factory=dict)
    cards: list[BoardCard] = Field(default_factory=list)
    proven_pins: list[ProvenPin] = Field(default_factory=list)
    pinned_pairs: list[str] = Field(default_factory=list)
    pinned_pair_outcomes: dict[str, bool] = Field(default_factory=dict)
    transcript: list[TranscriptEntry] = Field(default_factory=list)
    dispatches: list[DirectorDispatch] = Field(default_factory=list)
    ending_title: str = ""
    ending_body: str = ""
    final_reaction: str = ""
    confession: str = ""
    last_director_turn: int = 0

    @classmethod
    def create(cls, *, case_id: str, case: Case) -> Self:
        """Initialize a fresh active session with starting meters and evidence cards."""
        meters = {s.suspect_id: Meters(stress=15, trust=50, fear=15) for s in case.suspects}
        cards = [
            BoardCard(
                card_id=ev.evidence_id,
                kind="evidence",
                title=ev.title,
                text=ev.description,
                accent=ev.accent,
                asset_id=ev.asset_id,
            )
            for ev in case.evidence
        ]
        return cls(
            case_id=case_id,
            case=case,
            active_suspect_id=case.suspects[0].suspect_id,
            meters=meters,
            cards=cards,
        )
