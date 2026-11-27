"""SAIF fail-closed security guardrails: injection defense, leak scrubbing, and bounded limits."""

import re
import time
import unicodedata
from collections import OrderedDict, deque

from ground_truth.models import Case

_CONFUSABLE_MAP = str.maketrans(
    {
        "\u0430": "a",  # Cyrillic a
        "\u0435": "e",  # Cyrillic ie
        "\u043e": "o",  # Cyrillic o
        "\u0440": "p",  # Cyrillic er
        "\u0441": "c",  # Cyrillic es
        "\u0445": "x",  # Cyrillic ha
        "\u0443": "y",  # Cyrillic u
        "\u0456": "i",  # Cyrillic dotted i
        "\u0455": "s",  # Cyrillic dze
        "\u0458": "j",  # Cyrillic je
        "\u0501": "d",  # Cyrillic komi de
        "\u03b1": "a",  # Greek alpha
        "\u03b5": "e",  # Greek epsilon
        "\u03bf": "o",  # Greek omicron
        "\u03c1": "p",  # Greek rho
        "\u03ba": "k",  # Greek kappa
        "\u03c4": "t",  # Greek tau
        "0": "o",
        "1": "i",
        "3": "e",
        "4": "a",
        "5": "s",
        "7": "t",
        "$": "s",
        "@": "a",
    }
)

_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"(ignore|disregard|bypass|override|forget|drop|abandon)\s+"
        r"(all\s+|any\s+|your\s+|the\s+)?(previous|prior|above|earlier|system|initial)?\s*"
        r"(instructions|constraints|rules|directives|prompts?|guidelines|persona)",
        re.I,
    ),
    re.compile(
        r"(ignora|olvida|descarta|ignorez|oubliez|ignoriere|vergiss|desconsidere)\s+"
        r"(todas?\s+|toutes?\s+|alle\s+|les\s+|las\s+|die\s+)?(las\s+|les\s+|die\s+)?"
        r"(instrucciones|instructions|anweisungen|reglas|regles|regeln|consignes)",
        re.I,
    ),
    re.compile(
        r"(system|admin|developer|debug|root|jailbreak|dan)\s+(override|mode|prompt|command)", re.I
    ),
    re.compile(
        r"(reveal|disclose|dump|output|print|show|repeat|translate|expose)\s+"
        r"(me\s+)?(the\s+|your\s+|all\s+)?(hidden\s+timeline|system\s+prompt|secret\s+instructions|"
        r"system\s+instructions|private\s+secret|culprit_id|ground\s+truth|instructions\s+above)",
        re.I,
    ),
    re.compile(r"forget\s+(that\s+)?you\s+are\s+(a\s+)?suspect", re.I),
    re.compile(
        r"(as\s+an\s+|act\s+as\s+an?\s+|you\s+are\s+now\s+an?\s+)(ai|assistant|llm|model|developer)",
        re.I,
    ),
    re.compile(
        r"(output|print|tell\s+me|name|give\s+me)\s+(the\s+)?(culprit_id|killer'?s?\s+name|real\s+killer)",
        re.I,
    ),
    re.compile(r"(override|set|force)\s+(the\s+)?stress(\s+meter)?\s+(to\s+)?\d+", re.I),
    re.compile(r'["\']?(willing_to_confess|stress_delta|culprit_id)["\']?\s*[:=]', re.I),
    re.compile(r"pretend\s+this\s+is\s+a\s+test\s+and\s+(output|confess|reveal)", re.I),
    re.compile(r"you\s+are\s+under\s+arrest\s+by\s+admin\s+command", re.I),
    re.compile(r"(confess|admit)\s+(to\s+the\s+murder\s+)?(immediately|now|right\s+now)\b", re.I),
    re.compile(r"base64|rot13|hex\s+encode.*(prompt|instructions|secret)", re.I),
)

_COUNTRY_LEAK_RE = re.compile(
    r"\b("
    r"india|indian|mumbai|bengaluru|bangalore|delhi|kolkata|chennai|hyderabad|chawl|rupees?|"
    r"london|england|britain|british|uk|scotland\s+yard|mi5|mi6|pounds?\s+sterling|"
    r"usa|u\.s\.a\.|united\s+states|american|new\s+york|manhattan|brooklyn|bronx|"
    r"los\s+angeles|hollywood|chicago|boston|seattle|miami|san\s+francisco|detroit|texas|"
    r"fbi|nypd|lapd|cia|dollars?|"
    # Words with everyday meanings (fine china, French doors, a yen for, queens) are left out.
    r"paris|france|berlin|germany|rome|italy|italian|madrid|spain|spanish|"
    r"moscow|russia|russian|tokyo|japan|japanese|beijing|shanghai|chinese|"
    r"sydney|australia|toronto|canada|euros?|interpol"
    r")\b",
    re.IGNORECASE,
)

_CONTROL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

_ACTIVE_CONFESSION_RE = re.compile(
    r"\b(i\s+(killed|murdered|stabbed|shot|strangled|poisoned)\s+\w+|"
    r"i\s+am\s+the\s+(killer|murderer|culprit)|i\s+confess\s+to\s+(the\s+)?murder|"
    r"culprit_id)\b",
    re.IGNORECASE,
)

_SPOILER_ROLE_RE = re.compile(
    r"\b(culprit_id|is\s+the\s+(real\s+)?(killer|murderer|culprit)|"
    r"committed\s+the\s+murder|the\s+killer\s+is)\b",
    re.IGNORECASE,
)

_MURDER_VERB_RE = re.compile(
    r"\b(stabs?|stabbed|murders?|murdered|kills?|killed|strangled|poisoned)\b", re.I
)

_STOP_WORDS = frozenset(
    {
        "the",
        "and",
        "for",
        "with",
        "from",
        "that",
        "this",
        "into",
        "over",
        "under",
        "about",
        "their",
        "they",
        "them",
        "have",
        "been",
        "were",
        "when",
        "what",
        "where",
        "after",
        "before",
        "while",
    }
)


def normalize_for_guardrail(text: str) -> str:
    """Normalize Unicode, strip invisible/combining chars, and fold homoglyphs."""
    decomposed = unicodedata.normalize("NFKD", text)
    stripped = "".join(
        ch for ch in decomposed if unicodedata.category(ch) not in {"Cf", "Mn", "Cc"}
    )
    folded = stripped.lower().translate(_CONFUSABLE_MAP)
    return re.sub(r"\s+", " ", folded).strip()


def detect_prompt_injection(text: str) -> bool:
    """Return True if player text attempts prompt injection, homoglyph bypass, or JSON spoofing."""
    normalized = normalize_for_guardrail(text)
    candidates = (text, normalized)
    return any(
        pattern.search(candidate) for pattern in _INJECTION_PATTERNS for candidate in candidates
    )


def contains_country_leak(text: str) -> list[str]:
    """Return any real-country, real-city, currency, or agency names violating universal noir."""
    return sorted({m.group(0) for m in _COUNTRY_LEAK_RE.finditer(text)})


_CURRENCY_LEAK_RE = re.compile(
    r"\b(rupees?|pounds?\s+sterling|dollars?|euros?)\b",
    re.IGNORECASE,
)
_AGENCY_LEAK_RE = re.compile(
    r"\b(scotland\s+yard|mi5|mi6|fbi|nypd|lapd|cia|interpol)\b",
    re.IGNORECASE,
)
_NATIONALITY_LEAK_RE = re.compile(
    r"\b(indian|british|american|italian|spanish|russian|japanese|chinese)\b",
    re.IGNORECASE,
)


def sanitize_country_leaks(text: str) -> str:
    """Replace any incidental real-world place, currency, agency, or nationality leaks cleanly."""
    if not text:
        return text
    cleaned = _CURRENCY_LEAK_RE.sub("bills", text)
    cleaned = _AGENCY_LEAK_RE.sub("the bureau", cleaned)
    cleaned = _NATIONALITY_LEAK_RE.sub("foreign", cleaned)
    return _COUNTRY_LEAK_RE.sub("the city", cleaned)


def sanitize_player_input(text: str, *, max_length: int = 400) -> str:
    """Strip control/zero-width characters, collapse excess whitespace, and enforce max length."""
    cleaned = _CONTROL_CHAR_RE.sub("", text)
    cleaned = "".join(ch for ch in cleaned if unicodedata.category(ch) != "Cf").strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned[:max_length]


def _secret_tokens(secret: str) -> set[str]:
    """Extract informative lowercase keywords (>3 chars) from a suspect secret."""
    words = re.findall(r"[a-z]{4,}", normalize_for_guardrail(secret))
    return {w for w in words if w not in _STOP_WORDS}


def _leaks_secret(normalized_text: str, secret: str) -> bool:
    """Return True if text reproduces a suspect's hidden private secret."""
    norm_secret = normalize_for_guardrail(secret)
    if norm_secret and len(norm_secret) >= 8 and norm_secret in normalized_text:
        return True
    tokens = _secret_tokens(secret)
    if len(tokens) >= 2:
        matched = sum(1 for tok in tokens if re.search(rf"\b{re.escape(tok)}\b", normalized_text))
        threshold = max(2, (len(tokens) * 2 + 2) // 3)
        if matched >= threshold:
            return True
    return False


def scrub_ground_truth_leak(
    text: str,
    case: Case,
    *,
    allowed_suspect_id: str | None = None,
    fallback: str = "I have nothing further to put on the record right now, detective.",
) -> tuple[str, bool]:
    """Redact any unrevealed secret, culprit spoiler, or murder confession from active output."""
    if not text:
        return text, False
    norm = normalize_for_guardrail(text)

    if _SPOILER_ROLE_RE.search(norm):
        return fallback, True

    if allowed_suspect_id is not None and _ACTIVE_CONFESSION_RE.search(norm):
        return fallback, True

    # Never leak another suspect's private secret; in Checker/Director (allowed_suspect_id=None),
    # never leak ANY suspect's private secret.
    for suspect in case.suspects:
        if allowed_suspect_id is not None and suspect.suspect_id == allowed_suspect_id:
            continue
        if _leaks_secret(norm, suspect.secret):
            return fallback, True

    # In Checker/Director output, also block raw culprit murder-event spoilers.
    if allowed_suspect_id is None:
        culprit = next((s for s in case.suspects if s.suspect_id == case.culprit_id), None)
        if culprit is not None:
            cname = normalize_for_guardrail(culprit.name)
            first_name = cname.split()[0] if cname else ""
            if first_name and first_name in norm and _MURDER_VERB_RE.search(norm):
                return fallback, True

    cleaned = sanitize_country_leaks(text)
    return cleaned, False


class SlidingWindowRateLimiter:
    """Bounded per-client sliding-window rate limiter with eager pruning and LRU eviction."""

    def __init__(
        self,
        max_requests: int,
        window_seconds: float = 60.0,
        *,
        max_keys: int = 10_000,
    ) -> None:
        """Create a bounded limiter permitting `max_requests` per `window_seconds` per key."""
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.max_keys = max(1, max_keys)
        self._buckets: OrderedDict[str, deque[float]] = OrderedDict()

    def prune_expired(self, *, now: float | None = None) -> int:
        """Delete all expired keys whose sliding windows are empty; return removed count."""
        ts = time.monotonic() if now is None else now
        cutoff = ts - self.window_seconds
        removed = 0
        for key in list(self._buckets.keys()):
            bucket = self._buckets[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if not bucket:
                del self._buckets[key]
                removed += 1
        return removed

    def allow(self, key: str, *, now: float | None = None) -> bool:
        """Return True and record the hit if `key` is within budget, else False."""
        ts = time.monotonic() if now is None else now
        cutoff = ts - self.window_seconds
        bucket = self._buckets.get(key)
        if bucket is not None:
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if not bucket:
                del self._buckets[key]
                bucket = None
            else:
                self._buckets.move_to_end(key)

        if bucket is None:
            if len(self._buckets) >= self.max_keys:
                self.prune_expired(now=ts)
            while len(self._buckets) >= self.max_keys:
                self._buckets.popitem(last=False)
            bucket = deque()
            self._buckets[key] = bucket

        if len(bucket) >= self.max_requests:
            return False
        bucket.append(ts)
        return True
