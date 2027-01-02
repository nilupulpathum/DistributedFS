"""Member 3 networking: envelope transport + shared trace context.

``current_trace`` is the INTERFACES.md helper other members import from
``distributedfs.networking`` (e.g. M2's consensus service).
"""
from distributedfs.networking.tracing import current_trace

__all__ = ["current_trace"]
