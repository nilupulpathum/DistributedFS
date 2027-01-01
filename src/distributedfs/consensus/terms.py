"""Term checks for validated Raft traffic on the voter's serialized SQLite worker."""

from collections.abc import Callable, Iterable
from typing import Literal

from distributedfs.common.messages import (
    AppendEntriesRequest, AppendEntriesResponse, LogEntry, RequestVoteRequest, RequestVoteResponse,
)
from distributedfs.common.models import NodeConfig, Voter

from .election_timer import ElectionTimer
from .persistence import ElectionState, RaftPersistence

Role = Literal["follower", "candidate", "leader"]
RaftMessage = RequestVoteRequest | RequestVoteResponse | AppendEntriesRequest | AppendEntriesResponse


class TermTracker:
    """Own the local election state. Restart as a follower without a leader hint."""

    def __init__(self, store: RaftPersistence, timer: ElectionTimer | None = None) -> None:
        self._store = store
        self._timer = timer
        self._state = store.load_state()
        self._campaign_voters: frozenset[Voter] = frozenset()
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

    def _reset_timer(self) -> None:
        if self._timer is not None:
            self._timer.reset()

    def poll_election(
        self, node: Voter, last_entry: Callable[[], LogEntry | None]
    ) -> RequestVoteRequest | None:
        """Check the latest deadline on the worker immediately before campaigning."""
        if self._timer is None:
            raise RuntimeError("Election timer is required for polling")
        if self._failed:
            raise RuntimeError("Voter unavailable after persistence failure")
        if self.role == "leader" or not self._timer.expired():
            return None
        return self.start_election(node, self._timer.config, last_entry)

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
        self._campaign_voters = frozenset(config.metadata)
        self.role = "candidate"
        self._reset_timer()
        return request

    def is_campaigning(self, request: RequestVoteRequest) -> bool:
        """Check a round on the serialized worker before using network results."""
        if self._failed:
            raise RuntimeError("Voter unavailable after persistence failure")
        return (
            self.role == "candidate"
            and self.state.current_term == request.term
            and self.state.voted_for == request.candidate
        )

    def is_leader(self, request: AppendEntriesRequest) -> bool:
        """Check that this tracker still leads the request's term on the worker."""
        if self._failed:
            raise RuntimeError("Voter unavailable after persistence failure")
        return (
            self.role == "leader"
            and self.leader == request.leader
            and self.state.current_term == request.term
        )

    def retry_campaign(self, request: RequestVoteRequest) -> bool:
        """Arm a fresh deadline after a failed round that is still current."""
        if not self.is_campaigning(request):
            return False
        self._reset_timer()
        return True

    def try_promote(self, request: RequestVoteRequest, grants: Iterable[Voter]) -> bool:
        """Consume this round's peer grants and change role on the serialized worker."""
        if not self.is_campaigning(request) or request.candidate not in self._campaign_voters:
            return False

        # The confirmed self-vote counts once. Unreachable voters stay in the denominator.
        votes = self._campaign_voters.intersection(grants) | {request.candidate}
        majority = len(self._campaign_voters) // 2 + 1
        if len(votes) < majority:
            return False

        self.role = "leader"
        self.leader = request.candidate
        return True

    def record_vote(self, candidate: Voter) -> bool:
        """Record an eligible candidate in the observed term before acknowledging."""
        if self._failed:
            raise RuntimeError("Voter unavailable after persistence failure")
        if self.state.voted_for is None:
            self._persist(ElectionState(self.state.current_term, candidate))
        elif self.state.voted_for != candidate:
            return False
        self._reset_timer()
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

        was_leader = self.role == "leader"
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
            self._reset_timer()
        elif advanced and was_leader:
            # The old deadline was inactive throughout leadership.
            self._reset_timer()
        return "advanced" if advanced else "current"
