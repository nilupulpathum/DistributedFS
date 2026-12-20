"""Raft's log freshness requirement for RequestVote."""

from distributedfs.common.messages import LogEntry, RequestVoteRequest


def candidate_log_is_up_to_date(
    request: RequestVoteRequest, local_last: LogEntry | None
) -> bool:
    """Compare against the last stored entry, including uncommitted entries.

    Pass None only for a known empty log. The caller checks the election term
    and prior vote separately before granting a vote.
    """
    # Only (0, 0) denotes an empty log. Both wire fields allow zero independently.
    if (request.last_term == 0) != (request.last_index == 0):
        return False
    if request.last_term > request.term:
        return False

    local_tail = (local_last.term, local_last.index) if local_last is not None else (0, 0)
    # The index breaks ties only when the final entries have the same term.
    return (request.last_term, request.last_index) >= local_tail
