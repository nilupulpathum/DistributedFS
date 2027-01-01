"""CLI parsing and command handlers for the DistributedFS client."""

import argparse
import base64
import hashlib
import sys
from pathlib import Path
from typing import Sequence
from uuid import uuid4

import httpx
from pydantic import ValidationError

from distributedfs.common.errors import ErrorResponse, OperationError
from distributedfs.common.models import ApplyResult, ClusterStatus, MAX_BYTES, Upload


DEFAULT_BASE_URL = "http://127.0.0.1:8001"
DEFAULT_TIMEOUT_SECONDS = 5.0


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

    try:
        response = api_client.post(
            "/files",
            content=upload.model_dump_json(),
            headers={"content-type": "application/json", "x-trace-id": str(trace_id)},
        )
    except httpx.TimeoutException as exc:
        raise OperationError(
            ErrorResponse(code="timeout", detail="Upload outcome is unknown")
        ) from exc
    except httpx.RequestError as exc:
        raise OperationError(
            ErrorResponse(code="unavailable", detail=f"Upload request failed: {exc}")
        ) from exc

    if not response.is_success:
        try:
            error = ErrorResponse.model_validate_json(response.content)
        except ValidationError as exc:
            raise OperationError(
                ErrorResponse(code="corrupt", detail="Invalid upload error response")
            ) from exc
        raise OperationError(error)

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
