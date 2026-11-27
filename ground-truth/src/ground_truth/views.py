"""Zero-trust public view models: strips ground truth before anything reaches the browser."""

from pydantic import BaseModel, Field

from ground_truth.models import (
    BREAK_THRESHOLD,
    MIN_PROVEN_CONTRADICTIONS,
    AccentColor,
    CardKind,
    DirectorActionType,
    GameSession,
    GameStatus,
    Meters,
    PortraitArchetype,
    Tactic,
    TimelineEvent,
)

# Evidence asset lookup table matching assets/manifest.json.
EVIDENCE_FILES: dict[int, str] = {
    29: "assets/evidence/29_bloody-knife.webp",
    30: "assets/evidence/30_fingerprint-on-glass.webp",
    31: "assets/evidence/31_cctv-still.webp",
    32: "assets/evidence/32_cracked-phone.webp",
    33: "assets/evidence/33_torn-train-ticket.webp",
    34: "assets/evidence/34_stopped-wristwatch.webp",
    35: "assets/evidence/35_nightclub-matchbook.webp",
    36: "assets/evidence/36_revolver.webp",
    37: "assets/evidence/37_case-file.webp",
    38: "assets/evidence/38_evidence-bag.webp",
    39: "assets/evidence/39_lipstick-cigarette.webp",
    40: "assets/evidence/40_ring-of-keys.webp",
    41: "assets/evidence/41_polaroid.webp",
    42: "assets/evidence/42_crumpled-note.webp",
}

ARCHETYPE_PORTRAITS: dict[PortraitArchetype, str] = {
    "porter": "assets/characters/51_suspect-state-calm.webp",
    "singer": "assets/characters/05_suspect-nightclub-singer.webp",
    "lawyer": "assets/characters/07_suspect-corporate-lawyer.webp",
    "landlord": "assets/characters/03_suspect-landlord.webp",
    "founder": "assets/characters/04_suspect-startup-founder.webp",
    "vendor": "assets/characters/06_witness-street-vendor.webp",
}

MALE_ARCHETYPES: tuple[PortraitArchetype, ...] = ("porter", "landlord", "founder", "vendor")
FEMALE_ARCHETYPES: tuple[PortraitArchetype, ...] = ("singer", "lawyer")


def _pulse_band(stress: int, proven_lies: int = 0) -> tuple[str, str]:
    """Map hidden stress and proven lies into a public mood tag and pulse readout.

    Never surfaces `breaking` until BOTH stress >= BREAK_THRESHOLD and proven_lies >= 2,
    preventing misleading UI cues that bait premature accusations.
    """
    if stress < 40:
        return "calm", "Pulse: steady"
    if stress < 80:
        return "nervous", "Pulse: quickening"
    if stress >= BREAK_THRESHOLD and proven_lies >= MIN_PROVEN_CONTRADICTIONS:
        return "breaking", "Pulse: breaking"
    return "nervous", "Pulse: racing"


def _demeanor_band(meters: Meters, proven_lies: int = 0) -> str:
    """Project hidden emotional meters into a qualitative noir read without numeric leakage."""
    if meters.stress >= BREAK_THRESHOLD and proven_lies >= MIN_PROVEN_CONTRADICTIONS:
        return "Cornered"
    if meters.fear >= 65 or meters.stress >= 80:
        return "Rattled"
    if meters.trust >= 65:
        return "Opening up"
    if meters.trust <= 30:
        return "Hostile"
    if meters.stress >= 45:
        return "Defensive"
    return "Guarded"


def _resolve_archetypes(session: GameSession) -> list[PortraitArchetype]:
    """Ensure the 3 suspects render with distinct, gender-consistent portraits."""
    chosen = [s.portrait_archetype for s in session.case.suspects]
    if len(set(chosen)) < len(chosen):
        used: set[PortraitArchetype] = set()
        resolved: list[PortraitArchetype] = []
        for arch in chosen:
            if arch not in used:
                resolved.append(arch)
                used.add(arch)
                continue
            preferred = (
                FEMALE_ARCHETYPES + MALE_ARCHETYPES
                if arch in FEMALE_ARCHETYPES
                else MALE_ARCHETYPES + FEMALE_ARCHETYPES
            )
            fallback = next((cand for cand in preferred if cand not in used), arch)
            resolved.append(fallback)
            used.add(fallback)
        return resolved
    return chosen


def _portrait_for(archetype: PortraitArchetype, stress: int) -> str:
    """Select portrait path; 'porter' swaps calm/nervous/broken art (51/52/53)."""
    if archetype == "porter":
        if stress < 40:
            return "assets/characters/51_suspect-state-calm.webp"
        if stress < 80:
            return "assets/characters/52_suspect-state-nervous.webp"
        return "assets/characters/53_suspect-state-broken.webp"
    return ARCHETYPE_PORTRAITS[archetype]


class PublicSuspect(BaseModel):
    """Browser-safe suspect summary (never includes private secret or raw trust/fear)."""

    suspect_id: str
    name: str
    role: str
    portrait_archetype: PortraitArchetype
    mood: str
    pulse: str
    demeanor: str
    stress_ratio: float
    portrait: str
    proven_lies: int
    breaking: bool


class PublicCard(BaseModel):
    """Browser-safe evidence or statement card."""

    card_id: str
    kind: CardKind
    title: str
    text: str
    suspect_id: str | None = None
    accent: AccentColor = None
    image: str | None = None
    proven_lie: bool = False


class PublicPin(BaseModel):
    """Browser-safe proven contradiction link."""

    card_a: str
    card_b: str
    liar_card_id: str
    liar_suspect_id: str
    explanation: str


class PublicDispatch(BaseModel):
    """Browser-safe Director intervention dispatch."""

    turn: int
    action_type: DirectorActionType
    headline: str
    detail: str
    holding_cell_whisper: str = ""
    card_id: str | None = None
    accent: AccentColor = None


class PublicTranscriptEntry(BaseModel):
    """Browser-safe interrogation transcript line."""

    speaker: str
    suspect_id: str | None = None
    tactic: Tactic | None = None
    text: str
    mannerism: str = ""
    card_id: str | None = None


class PublicPinVerdict(BaseModel):
    """Structured result of a pin attempt shown on the evidence board."""

    valid: bool
    duplicate: bool = False
    explanation: str
    liar_suspect_id: str | None = None


class PublicCaseView(BaseModel):
    """Complete browser-safe snapshot of a game session.

    Ground truth (`revealed_culprit_id`, `revealed_timeline`, `revealed_secrets`) stays empty
    while `status == 'active'` and is populated only after the case closes.
    """

    case_id: str
    title: str
    city: str
    setting: str
    victim: str
    status: GameStatus
    credibility: int
    turn_count: int
    active_suspect_id: str | None = None
    suspects: list[PublicSuspect]
    cards: list[PublicCard]
    proven_pins: list[PublicPin]
    transcript: list[PublicTranscriptEntry]
    dispatches: list[PublicDispatch]
    ending_title: str = ""
    ending_body: str = ""
    final_reaction: str = ""
    confession: str = ""
    confession_triggered: bool = False
    verdict: PublicPinVerdict | None = None
    revealed_culprit_id: str | None = None
    revealed_timeline: list[TimelineEvent] = Field(default_factory=list)
    revealed_secrets: dict[str, str] = Field(default_factory=dict)


def project_session(
    session: GameSession,
    *,
    verdict: PublicPinVerdict | None = None,
    confession_triggered: bool = False,
) -> PublicCaseView:
    """Project an internal `GameSession` into a leak-free `PublicCaseView`."""
    archetypes = _resolve_archetypes(session)
    arch_by_id = {s.suspect_id: archetypes[idx] for idx, s in enumerate(session.case.suspects)}
    public_suspects: list[PublicSuspect] = []
    for suspect in session.case.suspects:
        meters = session.meters[suspect.suspect_id]
        stress = meters.stress
        arch = arch_by_id[suspect.suspect_id]
        lies = sum(1 for pin in session.proven_pins if pin.liar_suspect_id == suspect.suspect_id)
        mood, pulse = _pulse_band(stress, lies)
        public_suspects.append(
            PublicSuspect(
                suspect_id=suspect.suspect_id,
                name=suspect.name,
                role=suspect.role,
                portrait_archetype=arch,
                mood=mood,
                pulse=pulse,
                demeanor=_demeanor_band(meters, lies),
                stress_ratio=round(min(stress, BREAK_THRESHOLD) / BREAK_THRESHOLD, 2),
                portrait=_portrait_for(arch, stress),
                proven_lies=lies,
                breaking=stress >= BREAK_THRESHOLD and lies >= MIN_PROVEN_CONTRADICTIONS,
            )
        )

    public_cards: list[PublicCard] = []
    for card in session.cards:
        image: str | None = None
        if card.kind == "evidence" and card.asset_id is not None:
            image = EVIDENCE_FILES.get(card.asset_id, EVIDENCE_FILES[37])
        elif card.suspect_id and card.suspect_id in arch_by_id:
            arch = arch_by_id[card.suspect_id]
            image = _portrait_for(arch, session.meters[card.suspect_id].stress)
        public_cards.append(
            PublicCard(
                card_id=card.card_id,
                kind=card.kind,
                title=card.title,
                text=card.text,
                suspect_id=card.suspect_id,
                accent=card.accent,
                image=image,
                proven_lie=card.proven_lie,
            )
        )

    is_over = session.status != "active"
    return PublicCaseView(
        case_id=session.case_id,
        title=session.case.title,
        city=session.case.city,
        setting=session.case.setting,
        victim=session.case.victim,
        status=session.status,
        credibility=session.credibility,
        turn_count=session.turn_count,
        active_suspect_id=session.active_suspect_id,
        suspects=public_suspects,
        cards=public_cards,
        proven_pins=[
            PublicPin(
                card_a=p.card_a,
                card_b=p.card_b,
                liar_card_id=p.liar_card_id,
                liar_suspect_id=p.liar_suspect_id,
                explanation=p.explanation,
            )
            for p in session.proven_pins
        ],
        transcript=[
            PublicTranscriptEntry(
                speaker=t.speaker,
                suspect_id=t.suspect_id,
                tactic=t.tactic,
                text=t.text,
                mannerism=t.mannerism,
                card_id=t.card_id,
            )
            for t in session.transcript
        ],
        dispatches=[
            PublicDispatch(
                turn=d.turn,
                action_type=d.action_type,
                headline=d.headline,
                detail=d.detail,
                holding_cell_whisper=d.holding_cell_whisper,
                card_id=d.card_id,
                accent=d.accent,
            )
            for d in session.dispatches
        ],
        ending_title=session.ending_title,
        ending_body=session.ending_body,
        final_reaction=session.final_reaction,
        confession=session.confession,
        confession_triggered=confession_triggered,
        verdict=verdict,
        revealed_culprit_id=session.case.culprit_id if is_over else None,
        revealed_timeline=list(session.case.timeline) if is_over else [],
        revealed_secrets=(
            {s.suspect_id: s.secret for s in session.case.suspects} if is_over else {}
        ),
    )
