"""CLI parsing and command handlers for the DistributedFS client."""

import argparse
import base64
import hashlib
import os
import sys
from pathlib import Path
import time
from typing import Sequence
from uuid import uuid4

import httpx
from pydantic import ValidationError

from distributedfs.common.errors import ErrorResponse, OperationError
from distributedfs.common.models import (
    ApplyResult,
    ClusterStatus,
    MAX_BYTES,
    NodeConfig,
    Upload,
)


DEFAULT_BASE_URL = "http://127.0.0.1:8001"
DEFAULT_TIMEOUT_SECONDS = 5.0
RETRYABLE_UPLOAD_CODES = {
    "not_leader",
    "no_quorum",
    "insufficient_replicas",
    "unavailable",
}


def build_parser() -> argparse.ArgumentParser:
    """Build the parser for the documented client commands."""
    parser = argparse.ArgumentParser(prog="python -m distributedfs.client")
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("status", help="show cluster status")
    commands.add_parser("list", help="list committed files")

    upload = commands.add_parser("upload", help="create a file from a local path")
    upload.add_argument("path", type=Path, help="local source file")

    download = commands.add_parser("download", help="download a committed file")
    download.add_argument("filename", help="committed DistributedFS filename")
    download.add_argument(
        "--output", required=True, type=Path, help="local destination path"
    )

    return parser


def fetch_status(api_client: httpx.Client) -> ClusterStatus:
    """Fetch and validate the local status response."""
    try:
        response = api_client.get("/status")
    except httpx.TimeoutException as exc:
        raise OperationError(
            ErrorResponse(code="timeout", detail="Status request timed out")
        ) from exc
    except httpx.RequestError as exc:
        raise OperationError(
            ErrorResponse(code="unavailable", detail=f"Status request failed: {exc}")
        ) from exc

    if not response.is_success:
        try:
            error = ErrorResponse.model_validate_json(response.content)
        except ValidationError as exc:
            raise OperationError(
                ErrorResponse(code="corrupt", detail="Invalid status error response")
            ) from exc
        raise OperationError(error)

    try:
        return ClusterStatus.model_validate_json(response.content)
    except ValidationError as exc:
        raise OperationError(
            ErrorResponse(code="corrupt", detail="Invalid status response")
        ) from exc


def configured_voter_urls() -> dict[str, str]:
    """Load configured voters and map them to their documented host ports."""
    config_value = os.environ.get("DFS_CONFIG")
    if config_value:
        config_path = Path(config_value)
    else:
        profile = os.environ.get("DFS_PROFILE", "demonstration")
        if profile not in {"development", "demonstration"}:
            raise OperationError(
                ErrorResponse(code="invalid", detail=f"Unknown DFS_PROFILE: {profile}")
            )
        config_path = Path.cwd() / "config" / f"{profile}.json"

    try:
        config = NodeConfig.model_validate_json(config_path.read_bytes())
    except OSError as exc:
        raise OperationError(
            ErrorResponse(code="unavailable", detail=f"Unable to read {config_path}")
        ) from exc
    except ValidationError as exc:
        raise OperationError(
            ErrorResponse(code="invalid", detail=f"Invalid node config: {exc}")
        ) from exc

    return {
        node: f"http://127.0.0.1:{8000 + int(node.rsplit('-', maxsplit=1)[1])}"
        for node in config.metadata
    }


def upload_file(path: Path, api_client: httpx.Client) -> ApplyResult:
    """Upload one bounded local file using the shared Upload contract."""
    try:
        with path.open("rb") as source:
            content = source.read(MAX_BYTES + 1)
    except FileNotFoundError as exc:
        raise OperationError(
            ErrorResponse(code="missing", detail=f"Local file not found: {path}")
        ) from exc
    except OSError as exc:
        raise OperationError(
            ErrorResponse(code="unavailable", detail=f"Unable to read {path}: {exc}")
        ) from exc

    if len(content) > MAX_BYTES:
        raise OperationError(
            ErrorResponse(
                code="too_large", detail=f"File exceeds the {MAX_BYTES}-byte limit"
            )
        )

    request_id = uuid4()
    trace_id = uuid4()
    try:
        upload = Upload(
            request_id=request_id,
            filename=path.name,
            sha256=hashlib.sha256(content).hexdigest(),
            size=len(content),
            content_b64=base64.b64encode(content).decode("ascii"),
        )
    except ValidationError as exc:
        raise OperationError(
            ErrorResponse(code="invalid", detail=f"Invalid upload: {exc}")
        ) from exc

    voter_urls = configured_voter_urls()
    if not voter_urls:
        raise OperationError(
            ErrorResponse(code="unavailable", detail="No configured metadata voters")
        )

    candidates = list(voter_urls)
    current = "metadata-1" if "metadata-1" in voter_urls else candidates[0]
    attempted: set[str] = set()
    last_error: ErrorResponse | None = None
    deadline = time.monotonic() + DEFAULT_TIMEOUT_SECONDS
    body = upload.model_dump_json()
    headers = {"content-type": "application/json", "x-trace-id": str(trace_id)}
    timeout_retry_node: str | None = None
    timeout_retry_used = False

    while len(attempted) < len(candidates) or timeout_retry_node is not None:
        if timeout_retry_node is not None:
            current = timeout_retry_node
            timeout_retry_node = None
        else:
            if current in attempted:
                current = next(
                    (node for node in candidates if node not in attempted), ""
                )
            if not current:
                break
            attempted.add(current)

        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise OperationError(
                ErrorResponse(code="timeout", detail="Upload attempt cycle timed out")
            )
        remaining_voters = len(candidates) - len(attempted)
        remaining_slots = remaining_voters + 1 + (0 if timeout_retry_used else 1)
        try:
            response = api_client.post(
                f"{voter_urls[current]}/files",
                content=body,
                headers=headers,
                timeout=min(remaining, remaining / remaining_slots),
            )
        except httpx.TimeoutException as exc:
            if not timeout_retry_used and time.monotonic() < deadline:
                timeout_retry_used = True
                timeout_retry_node = current
                continue
            raise OperationError(
                ErrorResponse(code="timeout", detail="Upload outcome is unknown")
            ) from exc
        except httpx.RequestError as exc:
            last_error = ErrorResponse(
                code="unavailable", detail=f"Upload request failed: {exc}"
            )
            current = next((node for node in candidates if node not in attempted), "")
            continue

        if not response.is_success:
            try:
                error = ErrorResponse.model_validate_json(response.content)
            except ValidationError as exc:
                raise OperationError(
                    ErrorResponse(code="corrupt", detail="Invalid upload error response")
                ) from exc
            if error.code not in RETRYABLE_UPLOAD_CODES:
                raise OperationError(error)
            last_error = error
            if error.leader in voter_urls and error.leader not in attempted:
                current = error.leader
            else:
                current = next(
                    (node for node in candidates if node not in attempted), ""
                )
            continue

        try:
            result = ApplyResult.model_validate_json(response.content)
        except ValidationError as exc:
            raise OperationError(
                ErrorResponse(code="corrupt", detail="Invalid upload result")
            ) from exc

        if result.request_id != request_id:
            raise OperationError(
                ErrorResponse(code="corrupt", detail="Upload result request ID mismatch")
            )
        if result.outcome != "created":
            raise OperationError(
                ErrorResponse(code=result.outcome, detail=f"Upload {result.outcome}")
            )
        if (
            result.file is None
            or result.file.request_id != upload.request_id
            or result.file.filename != upload.filename
            or result.file.size != upload.size
            or result.file.sha256 != upload.sha256
        ):
            raise OperationError(
                ErrorResponse(code="corrupt", detail="Created upload result is incomplete")
            )
        return result

    if last_error is not None:
        raise OperationError(last_error)
    raise OperationError(
        ErrorResponse(code="unavailable", detail="No configured voter accepted upload")
    )


def main(
    argv: Sequence[str] | None = None, *, api_client: httpx.Client | None = None
) -> int:
    """Run one supported client command and return its process status."""
    args = build_parser().parse_args(argv)
    if args.command not in {"status", "upload"}:
        print(f"{args.command} command is not implemented yet", file=sys.stderr)
        return 2

    try:
        if api_client is None:
            with httpx.Client(
                base_url=DEFAULT_BASE_URL, timeout=DEFAULT_TIMEOUT_SECONDS
            ) as owned_client:
                result = (
                    fetch_status(owned_client)
                    if args.command == "status"
                    else upload_file(args.path, owned_client)
                )
        else:
            result = (
                fetch_status(api_client)
                if args.command == "status"
                else upload_file(args.path, api_client)
            )
    except OperationError as exc:
        print(exc.error.model_dump_json(), file=sys.stderr)
        return 1

    print(result.model_dump_json())
    return 0
