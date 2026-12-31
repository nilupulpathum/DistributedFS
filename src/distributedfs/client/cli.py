"""CLI parsing and command handlers for the DistributedFS client."""

import argparse
import sys
from pathlib import Path
from typing import Sequence

import httpx
from pydantic import ValidationError

from distributedfs.common.errors import ErrorResponse, OperationError
from distributedfs.common.models import ClusterStatus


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


def main(
    argv: Sequence[str] | None = None, *, api_client: httpx.Client | None = None
) -> int:
    """Run one supported client command and return its process status."""
    args = build_parser().parse_args(argv)
    if args.command != "status":
        print(f"{args.command} command is not implemented yet", file=sys.stderr)
        return 2

    try:
        if api_client is None:
            with httpx.Client(
                base_url=DEFAULT_BASE_URL, timeout=DEFAULT_TIMEOUT_SECONDS
            ) as owned_client:
                status = fetch_status(owned_client)
        else:
            status = fetch_status(api_client)
    except OperationError as exc:
        print(exc.error.model_dump_json(), file=sys.stderr)
        return 1

    print(status.model_dump_json())
    return 0
