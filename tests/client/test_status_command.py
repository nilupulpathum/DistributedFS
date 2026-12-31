import httpx

from distributedfs.client.cli import main
from distributedfs.common.errors import ErrorResponse
from distributedfs.common.models import ClusterStatus


def test_status_command_prints_validated_status(capsys) -> None:
    status = ClusterStatus(
        node="metadata-1",
        role="follower",
        term=3,
        leader="metadata-2",
        commit=7,
        applied=7,
        logical=12,
        peers=(),
        objects=None,
    )

    def respond(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url.path == "/status"
        return httpx.Response(200, content=status.model_dump_json())

    with httpx.Client(
        transport=httpx.MockTransport(respond), base_url="http://metadata.test"
    ) as client:
        result = main(["status"], api_client=client)

    assert result == 0
    assert capsys.readouterr().out == status.model_dump_json() + "\n"


def test_status_command_prints_api_error_and_returns_failure(capsys) -> None:
    error = ErrorResponse(code="unavailable", detail="status unavailable")

    def respond(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, content=error.model_dump_json())

    with httpx.Client(
        transport=httpx.MockTransport(respond), base_url="http://metadata.test"
    ) as client:
        result = main(["status"], api_client=client)

    assert result == 1
    assert capsys.readouterr().err == error.model_dump_json() + "\n"


def test_status_command_maps_timeout_to_error_response(capsys) -> None:
    def timeout(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("simulated timeout", request=request)

    with httpx.Client(
        transport=httpx.MockTransport(timeout), base_url="http://metadata.test"
    ) as client:
        result = main(["status"], api_client=client)

    error = ErrorResponse(code="timeout", detail="Status request timed out")
    assert result == 1
    assert capsys.readouterr().err == error.model_dump_json() + "\n"
