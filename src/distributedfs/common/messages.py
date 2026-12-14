"""Peer HTTP bodies. All indexes are one-based with zero as the empty prefix."""
from typing import Generic, Literal, TypeVar
from uuid import UUID

from .models import Contract, CreateFileCommand, Index, NodeId, Positive, Voter


class LogEntry(Contract):
    index: Positive
    term: Positive
    command: CreateFileCommand | None  # None denotes a leader no-op.


class RequestVoteRequest(Contract):
    term: Positive
    candidate: Voter
    last_index: Index
    last_term: Index


class RequestVoteResponse(Contract):
    term: Positive
    granted: bool


class AppendEntriesRequest(Contract):
    term: Positive
    leader: Voter
    prev_index: Index
    prev_term: Index
    entries: tuple[LogEntry, ...]
    leader_commit: Index


class AppendEntriesResponse(Contract):
    term: Positive
    success: bool
    match_index: Index


class Probe(Contract):
    action: Literal["ping", "pong"]


T = TypeVar("T", bound=Contract)


class MessageEnvelope(Contract, Generic[T]):
    sender: NodeId
    trace_id: UUID
    message_id: UUID
    logical: Positive
    body: T
