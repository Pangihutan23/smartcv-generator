"""Short-lived drafts and chat scoped to a user, login session and CV."""

from collections import OrderedDict
from dataclasses import dataclass, field
from math import ceil
from threading import Lock
from time import monotonic
from uuid import UUID

from apps.ml.llm_assistant.review import Rewrite

TTL = 20 * 60
MAX_CONVERSATIONS = 64
Key = tuple[UUID, UUID, UUID]


@dataclass(frozen=True)
class Pending:
    revision: int
    section_id: UUID
    item_id: UUID | None
    original: str
    text: str
    rewrite: Rewrite
    sources: dict[str, str]
    target: str | None
    redacted_original: str
    faithful: bool
    language: str


@dataclass
class Conversation:
    expires: float
    revision: int
    drafts: dict[UUID, Pending] = field(default_factory=dict)
    chat: list[dict[str, str]] = field(default_factory=list)


class AssistantState:
    def __init__(self):
        self.lock = Lock()
        self.entries: OrderedDict[Key, Conversation] = OrderedDict()
        self.requests: dict[tuple[UUID, UUID], list[float]] = {}
        self.active: set[Key] = set()
        self.quota_until = 0.0
        self.quota_reason = "unknown"

    def quota_delay(self) -> tuple[str, int]:
        with self.lock:
            return self.quota_reason, max(0, ceil(self.quota_until - monotonic()))

    def defer_provider(self, reason: str, delay: int) -> None:
        with self.lock:
            until = monotonic() + delay
            if until > self.quota_until:
                self.quota_until = until
                self.quota_reason = reason

    def start(self, key: Key, revision: int) -> tuple[Conversation, list[dict[str, str]]] | None:
        now = monotonic()
        with self.lock:
            actor = key[:2]
            self.requests = {
                owner: recent
                for owner, stamps in self.requests.items()
                if (recent := [stamp for stamp in stamps if stamp > now - 60])
            }
            requests = self.requests.get(actor, [])
            if (
                key in self.active
                or len(requests) >= 6
                or (actor not in self.requests and len(self.requests) >= 256)
            ):
                return None
            self.active.add(key)
            self.requests[actor] = [*requests, now]
            self.entries = OrderedDict(
                (owner, entry) for owner, entry in self.entries.items() if entry.expires > now
            )
            current = self.entries.get(key)
            if not current or current.revision != revision:
                current = Conversation(now + TTL, revision)
                self.entries[key] = current
            current.expires = now + TTL
            self.entries.move_to_end(key)
            while len(self.entries) > MAX_CONVERSATIONS:
                self.entries.popitem(last=False)
            return current, list(current.chat)

    def finish(self, key: Key):
        with self.lock:
            self.active.discard(key)

    def publish(self, key: Key, current: Conversation, drafts: dict, chat: list | None) -> bool:
        with self.lock:
            if self.entries.get(key) is not current or monotonic() >= current.expires:
                return False
            current.drafts.update(drafts)
            for id_ in list(current.drafts)[:-12]:
                current.drafts.pop(id_)
            if chat is not None:
                current.chat = chat[-8:]
            return True

    def pending(self, key: Key, id_: UUID) -> Pending | None:
        with self.lock:
            current = self.entries.get(key)
            if current and monotonic() < current.expires:
                return current.drafts.get(id_)
            return None

    def discard(self, key: Key, id_: UUID):
        with self.lock:
            if current := self.entries.get(key):
                current.drafts.pop(id_, None)

    def clear(self, key: Key):
        with self.lock:
            self.entries.pop(key, None)
