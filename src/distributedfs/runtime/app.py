"""FastAPI assembly (Member 3, Loop 5.1 foundations).

M3 registers routes and maps exceptions; peer handlers (M2 raft, M4
storage/files) are registered here without M3 reimplementing them.
Loop 5.1 wired the routes needing no peer implementation; Loop 5.3 adds
role-gated internal dispatch (raft on voters, storage on stores) through
the shared envelope pipeline: strict parse, sender/role/semantic checks
before clock merge, dispatch, result identity checks, typed replies.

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
from uuid import UUID, uuid4

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from distributedfs.common.errors import ErrorResponse, OperationError
from distributedfs.common.messages import (
    AppendEntriesRequest,
    MessageEnvelope,
    Probe,
    RequestVoteRequest,
)
from distributedfs.common.models import (
    MAX_BYTES,
    Blob,
    FaultRule,
    FileKey,
    NodeConfig,
    NodeId,
    Upload,
)
from distributedfs.common.protocols import Clock, Files, RaftRPC, Status, Storage
from distributedfs.fault_tolerance.faults import LocalFaultControl
from distributedfs.networking.tracing import bind_current_trace, reset_current_trace
from distributedfs.runtime.config import validate_node_config


def _bare_error(status: int, detail: str, code: str = "invalid") -> JSONResponse:
    error = ErrorResponse(code=code, detail=detail)  # type: ignore[arg-type]
    return JSONResponse(content=error.model_dump(mode="json"), status_code=status)


def _bare_model(body, status: int = 200) -> JSONResponse:
    return JSONResponse(content=json.loads(body.model_dump_json()), status_code=status)


def _op_error_response(exc: OperationError) -> JSONResponse:
    return JSONResponse(
        content=exc.error.model_dump(mode="json"),
        status_code=_CODE_STATUS[exc.error.code],
    )


def _request_trace(request: Request) -> UUID:
    """Client X-Trace-Id if valid, else a fresh UUID (INTERFACES.md)."""
    raw = request.headers.get("x-trace-id")
    if raw:
        try:
            return UUID(raw)
        except ValueError:
            pass
    return uuid4()


def _enveloped(status: int, body, trace_id, node: str,
               logical: int) -> JSONResponse:
    envelope = MessageEnvelope[type(body)](
        sender=node, trace_id=trace_id, message_id=uuid4(), logical=logical,
        body=body,
    )
    return JSONResponse(
        content=json.loads(envelope.model_dump_json()), status_code=status,
    )


def _enveloped_error(status: int, detail: str, trace_id, node: str,
                     logical: int) -> JSONResponse:
    return _enveloped(
        status, ErrorResponse(code="invalid", detail=detail),
        trace_id, node, logical,
    )


_CODE_STATUS = {
    "invalid": 400, "too_large": 413, "missing": 404,
    "name_conflict": 409, "id_reused": 409, "not_leader": 503,
    "no_quorum": 503, "insufficient_replicas": 503, "unavailable": 503,
    "corrupt": 502, "timeout": 504,
}


def build_app(node: NodeId, config: NodeConfig, clock: Clock,
              faults: LocalFaultControl, status: Status | None = None,
              raft: RaftRPC | None = None,
              storage: Storage | None = None,
              files: Files | None = None) -> FastAPI:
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

    def register(path, body_type, allowed_senders, semantic, call,
                 check_result=None):
        """Enveloped internal-route pipeline shared by raft/storage."""
        async def handler(request: Request) -> Response:
            raw = await request.body()
            try:
                envelope = MessageEnvelope[body_type].model_validate_json(raw)
            except ValidationError:
                return _bare_error(400, "malformed envelope")
            token = bind_current_trace(envelope.trace_id)
            try:
                if envelope.sender == node or envelope.sender not in allowed_senders:
                    return _enveloped_error(
                        400, f"sender {envelope.sender!r} not allowed for {path}",
                        envelope.trace_id, node, clock.tick(),
                    )
                problem = semantic(envelope.body, envelope.sender) if semantic else None
                if problem is not None:
                    return _enveloped_error(
                        400, problem, envelope.trace_id, node, clock.tick(),
                    )
                clock.receive(envelope.logical)
                try:
                    result = await call(envelope.body)
                except OperationError as exc:
                    return _enveloped(
                        _CODE_STATUS[exc.error.code], exc.error,
                        envelope.trace_id, node, clock.tick(),
                    )
                corrupt = check_result(result, envelope.body) if check_result else None
                if corrupt is not None:
                    return _enveloped(
                        502,
                        ErrorResponse(code="corrupt", detail=corrupt),
                        envelope.trace_id, node, clock.tick(),
                    )
                return _enveloped(
                    200, result, envelope.trace_id, node, clock.tick(),
                )
            finally:
                reset_current_trace(token)

        app.post(path)(handler)

    is_storage = node in config.storage
    voters = frozenset(config.metadata)
    if raft is not None and not is_storage:
        register(
            "/internal/raft/request-vote", RequestVoteRequest, voters,
            lambda body, sender: None if body.candidate == sender
            else "request-vote candidate does not match sender",
            raft.vote,
        )
        register(
            "/internal/raft/append-entries", AppendEntriesRequest, voters,
            lambda body, sender: None if body.leader == sender
            else "append-entries leader does not match sender",
            raft.append,
        )
    if storage is not None and is_storage:
        register(
            "/internal/storage/put", Blob, voters, None, storage.put,
            lambda result, body: None
            if (result.node == node and result.request_id == body.request_id
                and result.sha256 == body.sha256 and result.size == body.size)
            else "storage ack does not match this node/request",
        )
        register(
            "/internal/storage/fetch", FileKey, voters, None, storage.fetch,
            lambda result, body: None
            if (result.request_id == body.request_id
                and result.sha256 == body.sha256 and result.size == body.size)
            else "fetched blob does not match requested key",
        )

    if files is not None and not is_storage:

        @app.post("/files")
        async def create_file(request: Request) -> Response:
            raw = await request.body()
            try:
                upload = Upload.model_validate_json(raw)
            except ValidationError:
                too_large = False
                try:
                    parsed = json.loads(raw)
                    too_large = (
                        isinstance(parsed, dict)
                        and isinstance(parsed.get("size"), int)
                        and parsed["size"] > MAX_BYTES
                    )
                except (ValueError, TypeError):
                    pass
                if too_large:
                    return _bare_error(413, "file exceeds 65536 bytes", code="too_large")
                return _bare_error(400, "malformed upload")
            token = bind_current_trace(_request_trace(request))
            try:
                result = await files.create(upload)
            except OperationError as exc:
                return _op_error_response(exc)
            finally:
                reset_current_trace(token)
            if result.outcome != "created":
                return _bare_error(
                    409, f"create outcome: {result.outcome}", code=result.outcome,
                )
            return _bare_model(result)

        @app.get("/files")
        async def list_files(request: Request) -> Response:
            token = bind_current_trace(_request_trace(request))
            try:
                catalog = await files.list_files()
            except OperationError as exc:
                return _op_error_response(exc)
            finally:
                reset_current_trace(token)
            ordered = catalog.model_copy(update={
                "files": tuple(sorted(catalog.files, key=lambda f: f.filename)),
            })
            return _bare_model(ordered)

        @app.get("/files/{filename}")
        async def download_file(filename: str, request: Request) -> Response:
            token = bind_current_trace(_request_trace(request))
            try:
                blob = await files.download(filename)  # type: ignore[arg-type]
            except OperationError as exc:
                return _op_error_response(exc)
            finally:
                reset_current_trace(token)
            return _bare_model(blob)

    return app
