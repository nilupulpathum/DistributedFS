"""Term checks for validated Raft traffic on the voter's serialized SQLite worker."""

from collections.abc import Callable
from typing import Literal

from distributedfs.common.messages import (
    AppendEntriesRequest, AppendEntriesResponse, LogEntry, RequestVoteRequest, RequestVoteResponse,
)
from distributedfs.common.models import NodeConfig, Voter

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

    def _persist(self, state: ElectionState) -> None:
        # Leave the voter unavailable if the outcome of a write is uncertain.
        self._failed = True
        self._store.save_state(state)
        self._state = state
        self._failed = False

    def start_election(
        self,
        node: Voter,
        config: NodeConfig,
        last_entry: Callable[[], LogEntry | None],
    ) -> RequestVoteRequest:
        """Start one round on the SQLite worker using the local voter's identity.

        Each call starts a new term. Reuse the returned request for retries
        within the same round. The log reader must raise on read failure.
        """
        if self._failed:
            raise RuntimeError("Voter unavailable after persistence failure")
        if node not in config.metadata:
            raise ValueError("Local node must be a configured voter")
        if self.role == "leader":
            raise RuntimeError("A leader cannot start an election")

        tail = last_entry()
        if tail is not None and tail.term > self.state.current_term:
            raise ValueError("Local log term exceeds the persisted current term")
        request = RequestVoteRequest(
            term=self.state.current_term + 1,
            candidate=node,
            last_index=tail.index if tail is not None else 0,
            last_term=tail.term if tail is not None else 0,
        )

        # Retire any previous campaign before attempting the single durable write.
        self.role = "follower"
        self.leader = None
        self._persist(ElectionState(request.term, node))
        self.role = "candidate"
        return request

    def record_vote(self, candidate: Voter) -> bool:
        """Record an eligible candidate in the observed term before acknowledging."""
        if self._failed:
            raise RuntimeError("Voter unavailable after persistence failure")
        if self.state.voted_for is not None:
            return self.state.voted_for == candidate
        self._persist(ElectionState(self.state.current_term, candidate))
        return True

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
            self._persist(ElectionState(message.term, None))

        # A vote request identifies a candidate, never an established leader.
        if isinstance(message, AppendEntriesRequest):
            self.role = "follower"
            self.leader = message.leader
        return "advanced" if advanced else "current"
