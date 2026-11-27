"""Deterministic game engine: OCC concurrency, anti-soft-lock rules, guardrails, and Director."""

import asyncio
import secrets
from collections import OrderedDict
from typing import Final

from ground_truth import agents
from ground_truth.gemini import AsyncModels
from ground_truth.guardrails import (
    detect_prompt_injection,
    sanitize_player_input,
    scrub_ground_truth_leak,
)
from ground_truth.models import (
    BREAK_THRESHOLD,
    METER_MAX,
    METER_MIN,
    MIN_PROVEN_CONTRADICTIONS,
    QUESTION_STRESS_CAP,
    BoardCard,
    Case,
    DirectorDispatch,
    GameSession,
    Meters,
    ProvenPin,
    Tactic,
    TranscriptEntry,
)
from ground_truth.observability import log_event
from ground_truth.store import CaseStore, ConcurrencyConflictError
from ground_truth.views import PublicCaseView, PublicPinVerdict, project_session

DIRECTOR_TURN_INTERVAL: Final[int] = 3
MAX_DISPATCHES: Final[int] = 6
MAX_LOCK_CACHE: Final[int] = 2048
MAX_OCC_RETRIES: Final[int] = 2


class GameNotFoundError(LookupError):
    """Requested case id does not exist in the store."""


class GameStateError(ValueError):
    """Action is invalid for the current case state or parameters."""


def _clamp(value: int, low: int = METER_MIN, high: int = METER_MAX) -> int:
    """Clamp an integer strictly within `[low, high]`."""
    return max(low, min(high, value))


def effective_question_cap(proven_lies: int) -> int:
    """Compute the maximum stress reachable through questioning given proven lies.

    - 0 proven lies: capped strictly at `QUESTION_STRESS_CAP` (60), preventing prompt-hacking.
    - 1 proven lie: capped at 95 (cannot break on a single lie).
    - 2+ proven lies: allows questioning to reach `BREAK_THRESHOLD` (100), preventing
      order-dependent soft-locks when a player pins contradictions early.
    """
    if proven_lies <= 0:
        return QUESTION_STRESS_CAP
    if proven_lies == 1:
        return min(BREAK_THRESHOLD - 5, QUESTION_STRESS_CAP + 35)
    return BREAK_THRESHOLD


def _apply_tactic_modifiers(
    meters: Meters,
    *,
    tactic: Tactic,
    stress_delta: int,
    trust_delta: int,
    fear_delta: int,
    question_cap: int,
) -> None:
    """Apply deterministic tactic + trust/fear modifiers while honoring the stress cap."""
    s_delta = stress_delta
    t_delta = trust_delta
    f_delta = fear_delta

    if tactic == "good_cop":
        t_delta += 4
        f_delta -= 3
    elif tactic == "bad_cop":
        t_delta -= 4
        f_delta += 3
        if meters.fear >= 35:
            s_delta += 3
    elif tactic == "bluff":
        if meters.trust < 55:
            s_delta += 4
    elif tactic == "silence" and meters.stress >= 35:
        s_delta += 5

    proposed_stress = _clamp(meters.stress + s_delta)
    if meters.stress < question_cap:
        meters.stress = min(question_cap, proposed_stress)
    elif s_delta < 0:
        meters.stress = proposed_stress

    meters.trust = _clamp(meters.trust + t_delta)
    meters.fear = _clamp(meters.fear + f_delta)


class GameEngine:
    """Coordinates multi-agent Gemini calls, deterministic rules, and OCC-safe persistence."""

    def __init__(
        self,
        *,
        models: AsyncModels,
        model: str,
        store: CaseStore,
        timeout_s: float = 45.0,
        max_locks: int = MAX_LOCK_CACHE,
    ) -> None:
        """Create an engine bound to a Gemini models client and persistent store."""
        self.models = models
        self.model = model
        self.store = store
        self.timeout_s = timeout_s
        self._max_locks = max(1, max_locks)
        self._locks: OrderedDict[str, asyncio.Lock] = OrderedDict()
        self._active_directors: set[str] = set()
        self._bg_tasks: set[asyncio.Task[None]] = set()

    def _lock_for(self, case_id: str) -> asyncio.Lock:
        """Return a bounded LRU per-case asyncio.Lock (only called after case exists)."""
        lock = self._locks.get(case_id)
        if lock is not None:
            self._locks.move_to_end(case_id)
            return lock
        if len(self._locks) >= self._max_locks:
            for key in list(self._locks.keys()):
                if not self._locks[key].locked():
                    del self._locks[key]
                    if len(self._locks) < self._max_locks:
                        break
        lock = asyncio.Lock()
        self._locks[case_id] = lock
        return lock

    def _drop_lock(self, case_id: str) -> None:
        """Release cached lock entry once a case closes to prevent unbounded growth."""
        lock = self._locks.get(case_id)
        if lock is not None and not lock.locked():
            self._locks.pop(case_id, None)

    async def _require_session(self, case_id: str) -> GameSession:
        """Fetch an existing session or raise `GameNotFoundError`."""
        session = await self.store.get(case_id)
        if session is None:
            raise GameNotFoundError(f"Case {case_id!r} not found")
        return session

    async def _verify_exists_before_lock(self, case_id: str) -> None:
        """Reject unknown case IDs before allocating any per-case lock."""
        if case_id not in self._locks:
            existing = await self.store.get(case_id)
            if existing is None:
                raise GameNotFoundError(f"Case {case_id!r} not found")

    async def create_case(self) -> PublicCaseView:
        """Generate a new procedural noir Case via the Case Architect and persist it."""
        case = await agents.generate_case(self.models, model=self.model, timeout_s=self.timeout_s)
        case_id = secrets.token_hex(6)
        session = GameSession.create(case_id=case_id, case=case)
        await self.store.save(session)
        log_event(
            "INFO",
            "case_created",
            case_id=case_id,
            city=case.city,
            evidence_count=len(case.evidence),
        )
        return project_session(session)

    async def get_case(self, case_id: str) -> PublicCaseView:
        """Return the browser-safe public projection of a case."""
        session = await self._require_session(case_id)
        return project_session(session)

    async def interrogate(
        self, case_id: str, suspect_id: str, tactic: Tactic, question: str
    ) -> PublicCaseView:
        """Ask one suspect a question under a tactic with strict isolation and stress cap."""
        clean_q = sanitize_player_input(question)
        if tactic != "silence" and not clean_q:
            raise GameStateError("Question cannot be empty unless tactic is 'silence'")
        injection = detect_prompt_injection(question) or detect_prompt_injection(clean_q)
        await self._verify_exists_before_lock(case_id)

        for attempt in range(MAX_OCC_RETRIES + 1):
            async with self._lock_for(case_id):
                session = await self._require_session(case_id)
                expected_ver = session.version
                if session.status != "active":
                    raise GameStateError("Case is already closed")
                if suspect_id not in session.meters:
                    raise GameStateError(f"Unknown suspect_id {suspect_id!r}")

                session.active_suspect_id = suspect_id
                suspect_name = next(
                    s.name for s in session.case.suspects if s.suspect_id == suspect_id
                )
                reply = await agents.interrogate_suspect(
                    self.models,
                    model=self.model,
                    session=session,
                    suspect_id=suspect_id,
                    tactic=tactic,
                    question=clean_q,
                    injection_detected=injection,
                    timeout_s=self.timeout_s,
                )

                # Post-generation output guardrail: block leaks or active confessions.
                safe_dialogue, leaked = scrub_ground_truth_leak(
                    reply.dialogue,
                    session.case,
                    allowed_suspect_id=suspect_id,
                    fallback=(
                        "Nice try, detective. Stick to the facts of tonight if you want answers."
                    ),
                )
                if injection and leaked:
                    log_event("WARNING", "injection_output_scrubbed", case_id=case_id)
                elif leaked:
                    log_event(
                        "WARNING",
                        "suspect_output_scrubbed",
                        case_id=case_id,
                        suspect_id=suspect_id,
                    )

                proven_lies = sum(1 for p in session.proven_pins if p.liar_suspect_id == suspect_id)
                cap = effective_question_cap(proven_lies)
                meters = session.meters[suspect_id]
                if not injection:
                    _apply_tactic_modifiers(
                        meters,
                        tactic=tactic,
                        stress_delta=reply.stress_delta,
                        trust_delta=reply.trust_delta,
                        fear_delta=reply.fear_delta,
                        question_cap=cap,
                    )

                session.turn_count += 1
                session.turns_since_pin += 1

                player_display = (
                    "Says nothing. Lets the clock tick." if tactic == "silence" else clean_q
                )
                session.transcript.append(
                    TranscriptEntry(
                        speaker="You",
                        suspect_id=suspect_id,
                        tactic=tactic,
                        text=player_display,
                    )
                )

                card_id: str | None = None
                existing_claims = {
                    (c.suspect_id, c.text.lower()) for c in session.cards if c.kind == "statement"
                }
                raw_claim = sanitize_player_input(reply.statement_card, max_length=240)
                safe_claim, claim_leaked = scrub_ground_truth_leak(
                    raw_claim,
                    session.case,
                    allowed_suspect_id=suspect_id,
                    fallback="",
                )
                if (
                    not injection
                    and not claim_leaked
                    and safe_claim
                    and (suspect_id, safe_claim.lower()) not in existing_claims
                ):
                    card_id = f"st_{session.turn_count}_{suspect_id}"
                    session.cards.append(
                        BoardCard(
                            card_id=card_id,
                            kind="statement",
                            title=suspect_name,
                            text=safe_claim,
                            suspect_id=suspect_id,
                        )
                    )

                session.transcript.append(
                    TranscriptEntry(
                        speaker=suspect_name,
                        suspect_id=suspect_id,
                        tactic=tactic,
                        text=safe_dialogue,
                        mannerism=reply.mannerism,
                        card_id=card_id,
                    )
                )

                should_direct = (
                    session.status == "active"
                    and case_id not in self._active_directors
                    and session.turn_count >= DIRECTOR_TURN_INTERVAL
                    and (session.turn_count - session.last_director_turn) >= DIRECTOR_TURN_INTERVAL
                    and len(session.dispatches) < MAX_DISPATCHES
                )
                if should_direct:
                    # Claim Director turn BEFORE persisting to prevent duplicate concurrent runs.
                    session.last_director_turn = session.turn_count

                try:
                    await self.store.save(session, expected_version=expected_ver)
                except ConcurrencyConflictError:
                    if attempt == MAX_OCC_RETRIES:
                        raise
                    continue

                if should_direct:
                    self._schedule_director(case_id)

                log_event(
                    "INFO",
                    "interrogation_turn",
                    case_id=case_id,
                    suspect_id=suspect_id,
                    tactic=tactic,
                    injection_flagged=injection,
                    model_claimed_confess=reply.willing_to_confess,
                )
                return project_session(session, confession_triggered=False)
        raise ConcurrencyConflictError(f"Exhausted retries updating case {case_id!r}")

    @staticmethod
    def _normalize_liar_suspect(
        case: Case,
        raw_liar: str | None,
        card_a: BoardCard,
        card_b: BoardCard,
    ) -> str | None:
        """Resolve LLM liar id (id, name, or pinned statement suspect_id) safely."""
        valid_ids = {s.suspect_id for s in case.suspects}
        statement_sids = [
            c.suspect_id
            for c in (card_a, card_b)
            if c.kind == "statement" and c.suspect_id in valid_ids
        ]
        if not statement_sids:
            return None
        if raw_liar:
            cleaned = raw_liar.strip()
            if cleaned in statement_sids:
                return cleaned
            by_name = {s.name.lower(): s.suspect_id for s in case.suspects}
            by_first = {s.name.split()[0].lower(): s.suspect_id for s in case.suspects}
            matched = by_name.get(cleaned.lower()) or by_first.get(cleaned.lower())
            if matched in statement_sids:
                return matched
        return statement_sids[0]

    @staticmethod
    def _resolve_liar_card(
        card_a: BoardCard,
        card_b: BoardCard,
        liar_sid: str,
        suggested_id: str | None,
    ) -> BoardCard | None:
        """Select ONLY a `kind == 'statement'` card belonging to the liar (never evidence)."""
        statements = [c for c in (card_a, card_b) if c.kind == "statement"]
        if not statements:
            return None
        for card in statements:
            if suggested_id == card.card_id and card.suspect_id == liar_sid:
                return card
        for card in statements:
            if card.suspect_id == liar_sid:
                return card
        return statements[0]

    async def pin_contradiction(
        self, case_id: str, card_a_id: str, card_b_id: str
    ) -> PublicCaseView:
        """Verify two evidence-board cards with the Contradiction Checker against ground truth."""
        if card_a_id == card_b_id:
            raise GameStateError("Cannot pin a card against itself")
        await self._verify_exists_before_lock(case_id)

        closed = False
        for attempt in range(MAX_OCC_RETRIES + 1):
            async with self._lock_for(case_id):
                session = await self._require_session(case_id)
                expected_ver = session.version
                if session.status != "active":
                    raise GameStateError("Case is already closed")

                by_id = {c.card_id: c for c in session.cards}
                if card_a_id not in by_id or card_b_id not in by_id:
                    raise GameNotFoundError("One or both card IDs do not exist on this board")

                pair_key = "|".join(sorted((card_a_id, card_b_id)))
                if pair_key in session.pinned_pair_outcomes or pair_key in session.pinned_pairs:
                    prev_valid = session.pinned_pair_outcomes.get(pair_key, True)
                    return project_session(
                        session,
                        verdict=PublicPinVerdict(
                            valid=prev_valid,
                            duplicate=True,
                            explanation="You already tested those two cards.",
                        ),
                    )

                card_a, card_b = by_id[card_a_id], by_id[card_b_id]
                verdict = await agents.check_contradiction(
                    self.models,
                    model=self.model,
                    case=session.case,
                    card_a=card_a,
                    card_b=card_b,
                    timeout_s=self.timeout_s,
                )
                safe_explanation, exp_leaked = scrub_ground_truth_leak(
                    verdict.explanation,
                    session.case,
                    allowed_suspect_id=None,
                    fallback=(
                        "The statement clashes with the forensic timeline."
                        if verdict.valid
                        else "Those two cards can both stand without contradicting the timeline."
                    ),
                )
                if exp_leaked:
                    log_event("WARNING", "checker_output_scrubbed", case_id=case_id)

                liar_sid = (
                    self._normalize_liar_suspect(
                        session.case, verdict.liar_suspect_id, card_a, card_b
                    )
                    if verdict.valid
                    else None
                )
                liar_card = (
                    self._resolve_liar_card(card_a, card_b, liar_sid, verdict.contradicted_card_id)
                    if liar_sid is not None
                    else None
                )

                is_valid_pin = verdict.valid and liar_sid is not None and liar_card is not None
                session.pinned_pairs.append(pair_key)
                session.pinned_pair_outcomes[pair_key] = is_valid_pin

                if is_valid_pin and liar_sid is not None and liar_card is not None:
                    liar_card.proven_lie = True
                    impact = max(35, verdict.stress_impact)
                    proven_after = (
                        sum(1 for p in session.proven_pins if p.liar_suspect_id == liar_sid) + 1
                    )
                    pin_cap = (
                        BREAK_THRESHOLD
                        if proven_after >= MIN_PROVEN_CONTRADICTIONS
                        else BREAK_THRESHOLD - 5
                    )
                    session.meters[liar_sid].stress = min(
                        pin_cap, _clamp(session.meters[liar_sid].stress + impact)
                    )
                    session.meters[liar_sid].fear = _clamp(session.meters[liar_sid].fear + 18)
                    session.turns_since_pin = 0
                    session.proven_pins.append(
                        ProvenPin(
                            card_a=card_a_id,
                            card_b=card_b_id,
                            liar_card_id=liar_card.card_id,
                            liar_suspect_id=liar_sid,
                            explanation=safe_explanation,
                        )
                    )
                    pub_verdict = PublicPinVerdict(
                        valid=True,
                        explanation=safe_explanation,
                        liar_suspect_id=liar_sid,
                    )
                else:
                    session.credibility = max(0, session.credibility - 1)
                    pub_verdict = PublicPinVerdict(valid=False, explanation=safe_explanation)
                    if session.credibility == 0:
                        session.status = "lost"
                        session.ending_title = "Pulled off the case"
                        session.ending_body = (
                            "The captain takes your badge for the night. Too many unproven "
                            "guesses. The rain keeps falling, and the killer walks out into it."
                        )
                        closed = True

                try:
                    await self.store.save(session, expected_version=expected_ver)
                except ConcurrencyConflictError:
                    if attempt == MAX_OCC_RETRIES:
                        raise
                    continue

                log_event(
                    "INFO",
                    "pin_checked",
                    case_id=case_id,
                    valid=pub_verdict.valid,
                    credibility=session.credibility,
                )
                result = project_session(session, verdict=pub_verdict)
                break
        if closed:
            self._drop_lock(case_id)
        return result

    async def accuse(self, case_id: str, suspect_id: str) -> PublicCaseView:
        """Make the final accusation; confession succeeds ONLY if deterministic gates pass."""
        await self._verify_exists_before_lock(case_id)

        for attempt in range(MAX_OCC_RETRIES + 1):
            async with self._lock_for(case_id):
                session = await self._require_session(case_id)
                expected_ver = session.version
                if session.status != "active":
                    raise GameStateError("Case is already closed")
                if suspect_id not in session.meters:
                    raise GameStateError(f"Unknown suspect_id {suspect_id!r}")

                suspect_name = next(
                    s.name for s in session.case.suspects if s.suspect_id == suspect_id
                )
                proven_count = sum(
                    1 for p in session.proven_pins if p.liar_suspect_id == suspect_id
                )
                stress = session.meters[suspect_id].stress

                if suspect_id != session.case.culprit_id:
                    session.status = "lost"
                    session.ending_title = "Wrong suspect"
                    session.ending_body = (
                        f"{suspect_name} walks out with counsel and a cold smile. "
                        "The real killer watches from the shadows."
                    )
                elif stress < BREAK_THRESHOLD or proven_count < MIN_PROVEN_CONTRADICTIONS:
                    session.status = "lost"
                    session.ending_title = "Not enough proof"
                    session.ending_body = (
                        f'{suspect_name} leans back and smiles. "Prove it." Without enough '
                        "verified contradictions to break them, the case collapses before dawn."
                    )
                else:
                    speech = await agents.generate_confession(
                        self.models,
                        model=self.model,
                        session=session,
                        suspect_id=suspect_id,
                        timeout_s=self.timeout_s,
                    )
                    session.status = "won"
                    session.ending_title = "Confession"
                    session.final_reaction = speech.final_reaction
                    session.confession = speech.confession
                    session.ending_body = f"{speech.final_reaction} {speech.confession}".strip()

                try:
                    await self.store.save(session, expected_version=expected_ver)
                except ConcurrencyConflictError:
                    if attempt == MAX_OCC_RETRIES:
                        raise
                    continue

                log_event(
                    "INFO",
                    "case_closed",
                    case_id=case_id,
                    status=session.status,
                    accused=suspect_id,
                    proven_count=proven_count,
                )
                result = project_session(session, confession_triggered=(session.status == "won"))
                break
        self._drop_lock(case_id)
        return result

    def _schedule_director(self, case_id: str) -> None:
        """Spawn a single tracked non-blocking Director task per case with error isolation."""
        if case_id in self._active_directors:
            return
        self._active_directors.add(case_id)
        task = asyncio.create_task(self._run_director_safe(case_id))
        self._bg_tasks.add(task)
        task.add_done_callback(self._bg_tasks.discard)

    async def _run_director_safe(self, case_id: str) -> None:
        """Run the Adaptive Director outside the case lock and merge its action safely."""
        try:
            snapshot = await self.store.get(case_id)
            if snapshot is None or snapshot.status != "active":
                return
            action = await agents.run_director(
                self.models, model=self.model, session=snapshot, timeout_s=self.timeout_s
            )
            if action.action_type == "none":
                return

            for attempt in range(MAX_OCC_RETRIES + 1):
                async with self._lock_for(case_id):
                    session = await self.store.get(case_id)
                    if (
                        session is None
                        or session.status != "active"
                        or len(session.dispatches) >= MAX_DISPATCHES
                    ):
                        return
                    expected_ver = session.version

                    safe_headline, _ = scrub_ground_truth_leak(
                        action.headline or "Precinct Dispatch",
                        session.case,
                        allowed_suspect_id=None,
                        fallback="Precinct Dispatch",
                    )
                    safe_detail, detail_leaked = scrub_ground_truth_leak(
                        action.detail or action.holding_cell_whisper or "New lead logged.",
                        session.case,
                        allowed_suspect_id=None,
                        fallback="Night desk logged a fresh lead from the crime scene.",
                    )
                    safe_whisper, _ = scrub_ground_truth_leak(
                        action.holding_cell_whisper,
                        session.case,
                        allowed_suspect_id=None,
                        fallback="",
                    )
                    if detail_leaked:
                        log_event("WARNING", "director_output_scrubbed", case_id=case_id)

                    created_card_id: str | None = None
                    card_accent = action.accent if action.action_type == "inject_evidence" else None
                    if action.action_type in (
                        "inject_evidence",
                        "reveal_witness_tip",
                        "crack_alibi",
                    ):
                        raw_title = action.new_evidence_title or safe_headline
                        card_title, title_leaked = scrub_ground_truth_leak(
                            raw_title,
                            session.case,
                            allowed_suspect_id=None,
                            fallback=safe_headline,
                        )
                        raw_desc = action.new_evidence_description or safe_detail
                        safe_desc, desc_leaked = scrub_ground_truth_leak(
                            raw_desc,
                            session.case,
                            allowed_suspect_id=None,
                            fallback=safe_detail,
                        )
                        existing_titles = {c.title.lower() for c in session.cards}
                        if (
                            not title_leaked
                            and not desc_leaked
                            and card_title
                            and card_title.lower() not in existing_titles
                        ):
                            created_card_id = f"dir_ev_{len(session.cards) + 1}"
                            session.cards.append(
                                BoardCard(
                                    card_id=created_card_id,
                                    kind="evidence",
                                    title=card_title,
                                    text=safe_desc,
                                    accent=card_accent,
                                    asset_id=action.asset_id,
                                )
                            )

                    if (
                        action.target_suspect_id
                        and action.target_suspect_id in session.meters
                        and action.stress_nudge != 0
                    ):
                        sid = action.target_suspect_id
                        lies = sum(1 for p in session.proven_pins if p.liar_suspect_id == sid)
                        cap = effective_question_cap(lies)
                        m = session.meters[sid]
                        if m.stress < cap:
                            m.stress = min(cap, _clamp(m.stress + action.stress_nudge))

                    session.dispatches.append(
                        DirectorDispatch(
                            turn=session.turn_count,
                            action_type=action.action_type,
                            headline=safe_headline,
                            detail=safe_detail,
                            holding_cell_whisper=safe_whisper,
                            card_id=created_card_id,
                            accent=card_accent,
                        )
                    )
                    try:
                        await self.store.save(session, expected_version=expected_ver)
                    except ConcurrencyConflictError:
                        if attempt == MAX_OCC_RETRIES:
                            raise
                        continue
                    log_event(
                        "INFO",
                        "director_action_applied",
                        case_id=case_id,
                        action_type=action.action_type,
                        card_id=created_card_id,
                    )
                    return
        except Exception as exc:
            log_event("WARNING", "director_background_error", case_id=case_id, error=str(exc))
        finally:
            self._active_directors.discard(case_id)

    async def drain_background(self) -> None:
        """Wait for all active background Director tasks to complete cleanly on shutdown."""
        if self._bg_tasks:
            await asyncio.gather(*list(self._bg_tasks), return_exceptions=True)
