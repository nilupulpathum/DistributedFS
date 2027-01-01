import base64
import hashlib
from pathlib import Path
from uuid import UUID

import httpx

from distributedfs.client import cli
from distributedfs.client.cli import main
from distributedfs.common.errors import ErrorResponse
from distributedfs.common.models import ApplyResult, FileMetadata, Upload


def _created_response(upload: Upload) -> httpx.Response:
    metadata = FileMetadata(
        request_id=upload.request_id,
        filename=upload.filename,
        sha256=upload.sha256,
        size=upload.size,
        replicas=("storage-1", "storage-2"),
        index=1,
    )
    result = ApplyResult(request_id=upload.request_id, outcome="created", file=metadata)
    return httpx.Response(200, content=result.model_dump_json())


def test_upload_posts_contract_payload_and_prints_created_result(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    payload = b"small immutable file"
    source = tmp_path / "report.txt"
    source.write_bytes(payload)
    request_id = UUID("11111111-1111-4111-8111-111111111111")
    trace_id = UUID("22222222-2222-4222-8222-222222222222")
    ids = iter((request_id, trace_id))
    monkeypatch.setattr("distributedfs.client.cli.uuid4", lambda: next(ids))
    digest = hashlib.sha256(payload).hexdigest()
    metadata = FileMetadata(
        request_id=request_id,
        filename="report.txt",
        sha256=digest,
        size=len(payload),
        replicas=("storage-1", "storage-2"),
        index=1,
    )
    result = ApplyResult(request_id=request_id, outcome="created", file=metadata)

    def respond(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        assert request.url.path == "/files"
        assert request.headers["x-trace-id"] == str(trace_id)
        upload = Upload.model_validate_json(request.content)
        assert upload.request_id == request_id
        assert upload.filename == "report.txt"
        assert upload.size == len(payload)
        assert upload.sha256 == digest
        assert upload.content_b64 == base64.b64encode(payload).decode("ascii")
        return httpx.Response(200, content=result.model_dump_json())

    with httpx.Client(
        transport=httpx.MockTransport(respond), base_url="http://metadata.test"
    ) as client:
        exit_code = main(["upload", str(source)], api_client=client)

    assert exit_code == 0
    assert capsys.readouterr().out == result.model_dump_json() + "\n"


def test_upload_reports_api_error(capsys, tmp_path: Path) -> None:
    source = tmp_path / "report.txt"
    source.write_bytes(b"content")

    def respond(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            409,
            json={"code": "name_conflict", "detail": "name already exists"},
        )

    with httpx.Client(
        transport=httpx.MockTransport(respond), base_url="http://metadata.test"
    ) as client:
        exit_code = main(["upload", str(source)], api_client=client)

    assert exit_code == 1
    assert '"code":"name_conflict"' in capsys.readouterr().err


def test_upload_rejects_files_over_contract_limit_without_http(tmp_path: Path, capsys) -> None:
    source = tmp_path / "large.bin"
    source.write_bytes(b"x" * 65_537)

    def unexpected_request(request: httpx.Request) -> httpx.Response:
        raise AssertionError("oversized file must not be uploaded")

    with httpx.Client(
        transport=httpx.MockTransport(unexpected_request), base_url="http://metadata.test"
    ) as client:
        exit_code = main(["upload", str(source)], api_client=client)

    assert exit_code == 1
    assert '"code":"too_large"' in capsys.readouterr().err


def test_upload_follows_configured_leader_hint_with_same_request(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    source = tmp_path / "hinted.txt"
    source.write_bytes(b"same request bytes")
    request_id = UUID("33333333-3333-4333-8333-333333333333")
    trace_id = UUID("44444444-4444-4444-8444-444444444444")
    ids = iter((request_id, trace_id))
    monkeypatch.setattr(cli, "uuid4", lambda: next(ids))
    monkeypatch.setattr(
        cli,
        "configured_voter_urls",
        lambda: {
            "metadata-1": "http://127.0.0.1:8001",
            "metadata-2": "http://127.0.0.1:8002",
        },
        raising=False,
    )
    requests: list[tuple[int, bytes, str]] = []

    def respond(request: httpx.Request) -> httpx.Response:
        upload = Upload.model_validate_json(request.content)
        requests.append(
            (request.url.port, request.content, request.headers["x-trace-id"])
        )
        if request.url.port == 8001:
            error = ErrorResponse(
                code="not_leader", detail="leadership changed", leader="metadata-2"
            )
            return httpx.Response(503, content=error.model_dump_json())
        return _created_response(upload)

    with httpx.Client(
        transport=httpx.MockTransport(respond), base_url="http://127.0.0.1:8001"
    ) as client:
        exit_code = main(["upload", str(source)], api_client=client)

    assert exit_code == 0
    assert [port for port, _, _ in requests] == [8001, 8002]
    assert requests[0][1:] == requests[1][1:]
    assert requests[0][2] == str(trace_id)
    assert capsys.readouterr().out


def test_upload_does_not_follow_unconfigured_leader_hint(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    source = tmp_path / "safe.txt"
    source.write_bytes(b"configured voters only")
    monkeypatch.setattr(
        cli,
        "configured_voter_urls",
        lambda: {
            "metadata-1": "http://127.0.0.1:8001",
            "metadata-2": "http://127.0.0.1:8002",
        },
        raising=False,
    )
    visited: list[int] = []

    def respond(request: httpx.Request) -> httpx.Response:
        visited.append(request.url.port)
        upload = Upload.model_validate_json(request.content)
        if request.url.port == 8001:
            error = ErrorResponse(
                code="not_leader", detail="unknown voter", leader="metadata-5"
            )
            return httpx.Response(503, content=error.model_dump_json())
        return _created_response(upload)

    with httpx.Client(
        transport=httpx.MockTransport(respond), base_url="http://127.0.0.1:8001"
    ) as client:
        exit_code = main(["upload", str(source)], api_client=client)

    assert exit_code == 0
    assert visited == [8001, 8002]
    assert 8005 not in visited
    assert capsys.readouterr().out


def test_upload_bounds_rediscovery_to_configured_voters(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    source = tmp_path / "redirects.txt"
    source.write_bytes(b"no repeated voters")
    monkeypatch.setattr(
        cli,
        "configured_voter_urls",
        lambda: {
            "metadata-1": "http://127.0.0.1:8001",
            "metadata-2": "http://127.0.0.1:8002",
            "metadata-3": "http://127.0.0.1:8003",
        },
        raising=False,
    )
    visited: list[int] = []

    def respond(request: httpx.Request) -> httpx.Response:
        visited.append(request.url.port)
        error = ErrorResponse(
            code="not_leader", detail="try metadata-1 again", leader="metadata-1"
        )
        return httpx.Response(503, content=error.model_dump_json())

    with httpx.Client(
        transport=httpx.MockTransport(respond), base_url="http://127.0.0.1:8001"
    ) as client:
        exit_code = main(["upload", str(source)], api_client=client)

    assert exit_code == 1
    assert visited == [8001, 8002, 8003]
    assert '"code":"not_leader"' in capsys.readouterr().err


def test_configured_voter_urls_uses_selected_profile(monkeypatch) -> None:
    monkeypatch.delenv("DFS_CONFIG", raising=False)
    monkeypatch.setenv("DFS_PROFILE", "development")

    assert cli.configured_voter_urls() == {
        "metadata-1": "http://127.0.0.1:8001",
        "metadata-2": "http://127.0.0.1:8002",
        "metadata-3": "http://127.0.0.1:8003",
    }


def test_upload_retries_one_timeout_with_same_request_identity(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    source = tmp_path / "retry.txt"
    source.write_bytes(b"retry these exact bytes")
    request_id = UUID("55555555-5555-4555-8555-555555555555")
    trace_id = UUID("66666666-6666-4666-8666-666666666666")
    ids = iter((request_id, trace_id))
    monkeypatch.setattr(cli, "uuid4", lambda: next(ids))
    monkeypatch.setattr(
        cli,
        "configured_voter_urls",
        lambda: {"metadata-1": "http://127.0.0.1:8001"},
        raising=False,
    )
    requests: list[tuple[bytes, str, int | None]] = []

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(
            (request.content, request.headers["x-trace-id"], request.url.port)
        )
        if len(requests) == 1:
            raise httpx.ReadTimeout("simulated timeout", request=request)
        return _created_response(Upload.model_validate_json(request.content))

    with httpx.Client(
        transport=httpx.MockTransport(respond), base_url="http://127.0.0.1:8001"
    ) as client:
        exit_code = main(["upload", str(source)], api_client=client)

    assert exit_code == 0
    assert len(requests) == 2
    assert requests[0] == requests[1]
    assert requests[0][1] == str(trace_id)
    assert requests[0][2] == 8001
    assert capsys.readouterr().out


def test_upload_stops_after_second_timeout_with_unknown_outcome(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    source = tmp_path / "unknown.txt"
    source.write_bytes(b"outcome may be unknown")
    monkeypatch.setattr(
        cli,
        "configured_voter_urls",
        lambda: {"metadata-1": "http://127.0.0.1:8001"},
        raising=False,
    )
    attempts = 0

    def timeout(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        raise httpx.ReadTimeout("simulated timeout", request=request)

    with httpx.Client(
        transport=httpx.MockTransport(timeout), base_url="http://127.0.0.1:8001"
    ) as client:
        exit_code = main(["upload", str(source)], api_client=client)

    assert exit_code == 1
    assert attempts == 2
    assert '"code":"timeout"' in capsys.readouterr().err
