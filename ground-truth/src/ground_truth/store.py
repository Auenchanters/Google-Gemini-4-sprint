"""Stateless persistence abstraction for Cloud Run: Firestore (OCC) plus bounded memory store."""

import asyncio
import importlib
import time
from collections import OrderedDict
from collections.abc import Awaitable, Callable
from typing import Protocol

from ground_truth.config import Settings
from ground_truth.models import GameSession
from ground_truth.observability import log_event

DEFAULT_MEMORY_MAX_ITEMS = 1000
DEFAULT_MEMORY_TTL_S = 3600.0


class ConcurrencyConflictError(RuntimeError):
    """Raised when optimistic concurrency control detects a concurrent session update."""


class CaseStore(Protocol):
    """Async persistence interface for Ground Truth game sessions."""

    async def save(self, session: GameSession, *, expected_version: int | None = None) -> None:
        """Persist a game session, enforcing optimistic concurrency if `expected_version` is set."""
        ...

    async def get(self, case_id: str) -> GameSession | None:
        """Load a game session by id, or return None if not found."""
        ...

    async def delete(self, case_id: str) -> None:
        """Delete a game session if present."""
        ...


class MemoryCaseStore:
    """Bounded LRU + TTL in-memory session store storing deep-copied JSON snapshots."""

    def __init__(
        self,
        *,
        max_items: int = DEFAULT_MEMORY_MAX_ITEMS,
        ttl_seconds: float = DEFAULT_MEMORY_TTL_S,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """Initialize a bounded in-memory store with LRU eviction and TTL expiration."""
        self.max_items = max(1, max_items)
        self.ttl_seconds = max(1.0, ttl_seconds)
        self._clock = clock
        self._items: OrderedDict[str, tuple[float, dict[str, object]]] = OrderedDict()
        self._lock = asyncio.Lock()

    def _evict_expired(self, now: float) -> None:
        """Remove all entries whose TTL has elapsed."""
        expired = [k for k, (expires_at, _) in self._items.items() if expires_at <= now]
        for k in expired:
            del self._items[k]

    async def save(self, session: GameSession, *, expected_version: int | None = None) -> None:
        """Persist a session snapshot atomically with optional version check and LRU/TTL bounds."""
        now = self._clock()
        async with self._lock:
            self._evict_expired(now)
            existing = self._items.get(session.case_id)
            if expected_version is not None:
                current_version = existing[1].get("version") if existing is not None else None
                if current_version != expected_version:
                    raise ConcurrencyConflictError(
                        f"Case {session.case_id!r} version conflict: "
                        f"expected {expected_version}, found {current_version}"
                    )
            session.version += 1
            payload: dict[str, object] = session.model_dump(mode="json")
            self._items[session.case_id] = (now + self.ttl_seconds, payload)
            self._items.move_to_end(session.case_id)
            while len(self._items) > self.max_items:
                self._items.popitem(last=False)

    async def get(self, case_id: str) -> GameSession | None:
        """Deserialize and return a fresh copy of the session, or None if missing/expired."""
        now = self._clock()
        async with self._lock:
            entry = self._items.get(case_id)
            if entry is None:
                return None
            expires_at, payload = entry
            if expires_at <= now:
                del self._items[case_id]
                return None
            self._items.move_to_end(case_id)
        return GameSession.model_validate(payload)

    async def delete(self, case_id: str) -> None:
        """Remove a stored session if present."""
        async with self._lock:
            self._items.pop(case_id, None)


class _FirestoreSnap(Protocol):
    exists: bool

    def to_dict(self) -> object: ...


class _FirestoreDoc(Protocol):
    async def set(self, data: dict[str, object]) -> object: ...
    async def get(self, *, transaction: object = None) -> object: ...
    async def delete(self) -> object: ...


class _FirestoreCollection(Protocol):
    def document(self, document_id: str) -> _FirestoreDoc: ...


class _FirestoreClient(Protocol):
    def collection(self, name: str) -> _FirestoreCollection: ...


class _FirestoreTransaction(Protocol):
    def set(self, reference: _FirestoreDoc, data: dict[str, object]) -> object: ...


class FirestoreCaseStore:
    """Google Cloud Firestore async session store with optimistic concurrency for Cloud Run."""

    def __init__(self, *, client: _FirestoreClient, collection: str = "gt_cases") -> None:
        """Wrap an async Firestore client and target collection name."""
        self._client = client
        self._collection = collection

    async def save(self, session: GameSession, *, expected_version: int | None = None) -> None:
        """Write the full session JSON document to Firestore with optional OCC transaction."""
        doc = self._client.collection(self._collection).document(session.case_id)
        if expected_version is None:
            session.version += 1
            await doc.set(session.model_dump(mode="json"))
            return

        # Use a native Firestore async transaction when available on the client.
        tx_factory = getattr(self._client, "transaction", None)
        if callable(tx_factory):
            tx: _FirestoreTransaction = tx_factory()
            await self._save_transactional(doc, tx, session, expected_version)
            return

        # Fallback read-verify-write for lightweight test doubles without transaction().
        snap = await doc.get()
        current_ver = self._extract_version(snap)
        if current_ver != expected_version:
            raise ConcurrencyConflictError(
                f"Case {session.case_id!r} version conflict: "
                f"expected {expected_version}, found {current_ver}"
            )
        session.version += 1
        await doc.set(session.model_dump(mode="json"))

    async def _save_transactional(
        self,
        doc: _FirestoreDoc,
        tx: _FirestoreTransaction,
        session: GameSession,
        expected_version: int,
    ) -> None:
        """Execute an atomic Firestore compare-and-swap transaction."""
        firestore_mod = importlib.import_module("google.cloud.firestore")

        async def _commit(transaction: _FirestoreTransaction) -> None:
            snap = await doc.get(transaction=transaction)
            current_ver = self._extract_version(snap)
            if current_ver != expected_version:
                raise ConcurrencyConflictError(
                    f"Case {session.case_id!r} version conflict: "
                    f"expected {expected_version}, found {current_ver}"
                )
            next_data = session.model_copy(update={"version": session.version + 1}).model_dump(
                mode="json"
            )
            transaction.set(doc, next_data)

        wrapped: Callable[[_FirestoreTransaction], Awaitable[None]] = (
            firestore_mod.async_transactional(_commit)
        )
        await wrapped(tx)
        session.version += 1

    @staticmethod
    def _extract_version(snap: object) -> int | None:
        """Read integer `version` from a Firestore snapshot if present."""
        if not getattr(snap, "exists", False):
            return None
        to_dict = getattr(snap, "to_dict", None)
        if not callable(to_dict):
            return None
        raw = to_dict()
        if not isinstance(raw, dict):
            return None
        ver = raw.get("version")
        return ver if isinstance(ver, int) else None

    async def get(self, case_id: str) -> GameSession | None:
        """Fetch and validate a session document from Firestore."""
        snap = await self._client.collection(self._collection).document(case_id).get()
        if not getattr(snap, "exists", False):
            return None
        to_dict = getattr(snap, "to_dict", None)
        if not callable(to_dict):
            return None
        raw = to_dict()
        if not isinstance(raw, dict):
            return None
        return GameSession.model_validate(raw)

    async def delete(self, case_id: str) -> None:
        """Delete a session document from Firestore."""
        await self._client.collection(self._collection).document(case_id).delete()


def _create_firestore_client() -> _FirestoreClient | None:
    """Dynamically construct `google.cloud.firestore.AsyncClient` if installed and configured."""
    try:
        firestore_mod = importlib.import_module("google.cloud.firestore")
        client_cls = firestore_mod.AsyncClient
        client: _FirestoreClient = client_cls()
        return client
    except Exception as exc:
        log_event("WARNING", "firestore_unavailable_fallback", reason=str(exc))
        return None


def build_store(settings: Settings) -> CaseStore:
    """Create the configured `CaseStore` (Firestore on Cloud Run, safe memory fallback)."""
    if settings.store_backend == "memory":
        return MemoryCaseStore()
    client = _create_firestore_client()
    if client is not None:
        log_event("INFO", "store_initialized", backend="firestore")
        return FirestoreCaseStore(client=client, collection=settings.firestore_collection)
    if settings.store_backend == "firestore":
        raise RuntimeError(
            "GT_STORE=firestore requested, but google-cloud-firestore AsyncClient could not start"
        )
    log_event("INFO", "store_initialized", backend="memory")
    return MemoryCaseStore()
