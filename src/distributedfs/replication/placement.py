
"""Replica placement and distinct storage receipt verification (student-authored core)."""

import asyncio
from uuid import UUID

from distributedfs.common.models import Blob, NodeConfig, StorageAck, Store
from distributedfs.common.protocols import Transport
from distributedfs.common.errors import ErrorResponse, OperationError








async def stage_blob(
    config: NodeConfig,
    transport: Transport,
    blob: Blob,
    trace_id: UUID,
) -> tuple[Store, ...]:
    """Stage a verified blob on all configured stores and return sorted distinct replica IDs."""

    async def put_to_store(peer: Store) -> StorageAck | None:
        try:
            return await transport.post(
                peer,
                "/internal/storage/put",
                blob,
                StorageAck,
                trace_id,
            )
        except OperationError:
            return None

    # Send requests to all storage nodes concurrently.
    results = await asyncio.gather(
        *(put_to_store(peer) for peer in config.storage)
    )

    # Accept only acknowledgements containing matching information.
    valid_nodes: set[Store] = set()

    for peer, ack in zip(config.storage, results, strict=True):
        if ack is None:
            continue

        if (
            ack.node == peer
            and ack.request_id == blob.request_id
            and ack.sha256 == blob.sha256
            and ack.size == blob.size
        ):
            valid_nodes.add(ack.node)

    # At least two different storage nodes must acknowledge successfully.
    if len(valid_nodes) < 2:
        raise OperationError(
            ErrorResponse(
                code="insufficient_replicas",
                detail=(
                    f"Only {len(valid_nodes)} valid storage acknowledgements "
                    "received; at least 2 are required."
                ),
            )
        )

    # Return distinct replica IDs in sorted order.
    return tuple(sorted(valid_nodes))
