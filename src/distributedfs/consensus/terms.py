"""Term checks for validated Raft traffic on the voter's serialized SQLite worker."""

from typing import Literal

from distributedfs.common.messages import (
    AppendEntriesRequest, AppendEntriesResponse, RequestVoteRequest, RequestVoteResponse,
)
from distributedfs.common.models import Voter

from .persistence import ElectionState, RaftPersistence

Role = Literal["follower", "candidate", "leader"]
RaftMessage = RequestVoteRequest | RequestVoteResponse | AppendEntriesRequest | AppendEntriesResponse


class TermTracker:
    """Own the local election state. Restart as a follower without a leader hint."""

    def __init__(self, store: RaftPersistence) -> None:
        self._store = store
        self._state = store.load_state()
        self.role: Role = "follower"
        self.leader: Voter | None = None
        self._failed = False

    @property
    def state(self) -> ElectionState:
        """Last confirmed durable state, including any vote from before restart."""
        return self._state

    def observe(self, message: RaftMessage) -> Literal["stale", "current", "advanced"]:
        """Check the term before processing an RPC body or counting a reply.

        Callers must verify peer identity first. An advanced reply supersedes
        the old round even when the peer refused the request.
        """
        if self._failed:
            raise RuntimeError("Voter unavailable after persistence failure")
        if message.term < self.state.current_term:
            return "stale"

        advanced = message.term > self.state.current_term
        if advanced:
            # Relinquish authority even if the disk cannot record the new term.
            self.role = "follower"
            self.leader = None
            self._failed = True
            new_state = ElectionState(message.term, None)
            self._store.save_state(new_state)
            self._state = new_state
            self._failed = False

        # A vote request identifies a candidate, never an established leader.
        if isinstance(message, AppendEntriesRequest):
            self.role = "follower"
            self.leader = message.leader
        return "advanced" if advanced else "current"
