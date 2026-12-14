"""Shared errors for domain calls and HTTP boundaries."""
from typing import Literal

from .models import Contract, Voter

Code = Literal[
    "invalid", "missing", "name_conflict", "id_reused", "too_large",
    "not_leader", "no_quorum", "insufficient_replicas", "unavailable",
    "corrupt", "timeout",
]


class ErrorResponse(Contract):
    code: Code
    detail: str
    leader: Voter | None = None


class OperationError(Exception):
    def __init__(self, error: ErrorResponse):
        super().__init__(error.detail)
        self.error = error
