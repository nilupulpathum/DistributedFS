"""Replay durably committed Raft log entries into the metadata state machine."""

from distributedfs.metadata.state_machine import MetadataStateMachine

from .log import RaftLog


def replay_committed(log: RaftLog, machine: MetadataStateMachine) -> int:
    """Apply every entry up to the commit index, in order, once.

    The caller runs both stores on the same single worker thread. Each apply
    commits atomically, so a crash mid-replay resumes at the last applied
    index and uncommitted entries are never applied.
    """
    applied_count = 0
    while True:
        applied = machine.applied_index()
        committed = log.commit_index()
        if applied > committed:
            raise ValueError("Applied index exceeds the committed log")
        if applied == committed:
            return applied_count
        entry = log.entry(applied + 1)
        if entry is None:
            raise ValueError(f"Missing committed entry {applied + 1}")
        machine.apply(entry)
        applied_count += 1
