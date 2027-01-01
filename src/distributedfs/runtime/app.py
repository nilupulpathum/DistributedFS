"""FastAPI assembly (Member 3, Loop 5.1 foundations).

M3 registers routes and maps exceptions; peer handlers (M2 raft, M4
storage/files) are registered here in later loops without M3
reimplementing them. This loop wires the two routes that need no peer
implementation:

- ``POST /internal/health`` — enveloped Probe ping→pong. Malformed
  envelopes return a bare 400; errors after successful parsing use an
  enveloped ``ErrorResponse``. Sender must be a configured peer other
  than this node, validated before its logical stamp is merged.
- ``POST/DELETE /admin/faults`` — bare (non-internal) FaultRule
  install/echo and idempotent clear, delegating validation to
  ``LocalFaultControl``. Fault matching affects outbound peer calls
  only, so admin stays reachable during a partition by construction.

Raw request bytes are parsed through the contract models directly, so
framework JSON coercions cannot weaken strict fields (INTERFACES.md).
"""
import json
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from distributedfs.common.errors import ErrorResponse
from distributedfs.common.messages import MessageEnvelope, Probe
from distributedfs.common.models import FaultRule, NodeConfig, NodeId
from distributedfs.common.protocols import Clock, Status
from distributedfs.fault_tolerance.faults import LocalFaultControl
from distributedfs.networking.tracing import bind_current_trace, reset_current_trace
from distributedfs.runtime.config import validate_node_config


def _bare_error(status: int, detail: str) -> JSONResponse:
    error = ErrorResponse(code="invalid", detail=detail)
    return JSONResponse(content=error.model_dump(mode="json"), status_code=status)


def _enveloped_error(status: int, detail: str, trace_id, node: str,
                     logical: int) -> JSONResponse:
    envelope = MessageEnvelope[ErrorResponse](
        sender=node, trace_id=trace_id, message_id=uuid4(), logical=logical,
        body=ErrorResponse(code="invalid", detail=detail),
    )
    return JSONResponse(
        content=json.loads(envelope.model_dump_json()), status_code=status,
    )


def build_app(node: NodeId, config: NodeConfig, clock: Clock,
              faults: LocalFaultControl, status: Status | None = None) -> FastAPI:
    """Assemble the node app for ``node`` under ``config`` (no I/O performed)."""
    validate_node_config(node, config)
    members = frozenset(config.metadata + config.storage)
    app = FastAPI(title=f"distributedfs-{node}")
    app.state.node = node
    app.state.config = config
    app.state.faults = faults

    @app.post("/internal/health")
    async def health(request: Request) -> Response:
        raw = await request.body()
        try:
            envelope = MessageEnvelope[Probe].model_validate_json(raw)
        except ValidationError:
            return _bare_error(400, "malformed health envelope")
        token = bind_current_trace(envelope.trace_id)
        try:
            if envelope.sender == node or envelope.sender not in members:
                return _enveloped_error(
                    400, f"unknown health sender {envelope.sender!r}",
                    envelope.trace_id, node, clock.tick(),
                )
            if envelope.body.action != "ping":
                return _enveloped_error(
                    400, "health probe requires action 'ping'",
                    envelope.trace_id, node, clock.tick(),
                )
            clock.receive(envelope.logical)
            reply = MessageEnvelope[Probe](
                sender=node, trace_id=envelope.trace_id, message_id=uuid4(),
                logical=clock.tick(), body=Probe(action="pong"),
            )
            return JSONResponse(content=json.loads(reply.model_dump_json()))
        finally:
            reset_current_trace(token)

    @app.post("/admin/faults")
    async def install_fault(request: Request) -> Response:
        raw = await request.body()
        try:
            rule = FaultRule.model_validate_json(raw)
        except ValidationError:
            return _bare_error(400, "malformed fault rule")
        try:
            faults.install(rule)
        except ValueError as exc:
            return _bare_error(400, str(exc))
        return JSONResponse(content=json.loads(rule.model_dump_json()))

    @app.delete("/admin/faults")
    async def clear_faults() -> Response:
        faults.clear()
        return Response(status_code=204)

    if status is not None:

        @app.get("/status")
        async def get_status() -> Response:
            return JSONResponse(
                content=status.current().model_dump(mode="json"),
            )

    return app
