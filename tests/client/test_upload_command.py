import base64
import hashlib
from pathlib import Path
from uuid import UUID

import httpx

from distributedfs.client.cli import main
from distributedfs.common.models import ApplyResult, FileMetadata, Upload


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
