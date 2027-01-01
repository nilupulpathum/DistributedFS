"""A randomized Raft deadline, owned by the serialized voter worker."""

from collections.abc import Callable
from random import randint
from time import monotonic_ns

from distributedfs.common.models import NodeConfig


class ElectionTimer:
    """Draw a fresh timeout on reset. Reading the deadline never resamples it."""

    def __init__(
        self,
        config: NodeConfig,
        clock_ns: Callable[[], int] = monotonic_ns,
        draw_ms: Callable[[int, int], int] = randint,
    ) -> None:
        if not config.heartbeat_ms < config.election_min_ms < config.election_max_ms:
            raise ValueError("Expected heartbeat < minimum timeout < maximum timeout")
        self.config = config
        self._clock_ns = clock_ns
        self._draw_ms = draw_ms
        self.reset()

    def reset(self) -> None:
        delay_ms = self._draw_ms(self.config.election_min_ms, self.config.election_max_ms)
        self._deadline_ns = self._clock_ns() + delay_ms * 1_000_000

    def expired(self) -> bool:
        return self._clock_ns() >= self._deadline_ns
