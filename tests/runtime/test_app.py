"""Loop 5.1 acceptance tests: health + fault-admin routes (ASGI, doubles)."""
from pathlib import Path
from uuid import UUID, uuid4

import httpx
import pytest

from distributedfs.common.messages import MessageEnvelope, Probe
from distributedfs.common.models import FaultRule, NodeConfig
from distributedfs.fault_tolerance.faults import LocalFaultControl
from distributedfs.runtime.app import build_app
from tests.networking.doubles import FakeClock

ROOT = Path(__file__).resolve().parents[2]
CONFIG = NodeConfig.model_validate_json((ROOT / "config/development.json").read_bytes())
TRACE = UUID("11111111-1111-4111-8111-111111111111")
NODE = "metadata-1"


def make_app(node=NODE):
    clock = FakeClock()
    faults = LocalFaultControl(node, CONFIG)
    app = build_app(node, CONFIG, clock, faults)
    client = httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test",
    )
    return client, clock, faults


def ping_envelope(sender="metadata-2", action="ping", logical=3):
    return MessageEnvelope[Probe](
        sender=sender, trace_id=TRACE, message_id=uuid4(),
        logical=logical, body=Probe(action=action),
    ).model_dump_json().encode()


@pytest.mark.asyncio
async def test_health_ping_returns_pong_envelope():
    client, clock, _ = make_app()
    response = await client.post(
        "/internal/health", content=ping_envelope(),
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 200
    reply = MessageEnvelope[Probe].model_validate_json(response.content)
    assert reply.sender == NODE
    assert reply.trace_id == TRACE
    assert reply.body.action == "pong"
    assert reply.logical > 3  # receive(3) merged, then tick for reply
    assert clock.received == [3]


@pytest.mark.asyncio
async def test_health_malformed_envelope_is_bare_400():
    client, _, _ = make_app()
    response = await client.post("/internal/health", content=b"not an envelope")
    assert response.status_code == 400
    body = response.json()
    assert body["code"] == "invalid" and "sender" not in body  # bare, not enveloped


@pytest.mark.asyncio
async def test_health_unknown_sender_is_enveloped_invalid():
    client, _, _ = make_app()
    # metadata-5 is a valid ID pattern but not in the development profile
    response = await client.post(
        "/internal/health", content=ping_envelope(sender="metadata-5"),
    )
    assert response.status_code == 400
    reply = response.json()
    assert reply["body"]["code"] == "invalid"  # enveloped error


@pytest.mark.asyncio
async def test_health_non_ping_action_is_enveloped_invalid():
    client, _, _ = make_app()
    response = await client.post(
        "/internal/health", content=ping_envelope(action="pong"),
    )
    assert response.status_code == 400
    assert response.json()["body"]["code"] == "invalid"


@pytest.mark.asyncio
async def test_admin_faults_install_echo_and_clear():
    client, _, faults = make_app()
    rule = FaultRule(kind="delay", peers=("metadata-2",), milliseconds=100)
    created = await client.post(
        "/admin/faults", content=rule.model_dump_json().encode(),
        headers={"Content-Type": "application/json"},
    )
    assert created.status_code == 200
    assert FaultRule.model_validate_json(created.content) == rule
    assert faults.rules() == (rule,)

    cleared = await client.delete("/admin/faults")
    assert cleared.status_code == 204 and cleared.content == b""
    assert faults.rules() == ()
    again = await client.delete("/admin/faults")
    assert again.status_code == 204  # idempotent


@pytest.mark.asyncio
async def test_admin_faults_invalid_rule_is_bare_400_without_mutation():
    client, _, faults = make_app()
    bad = FaultRule(kind="skew", peers=("metadata-2",), milliseconds=5000)
    response = await client.post("/admin/faults", content=bad.model_dump_json().encode())
    assert response.status_code == 400
    assert response.json()["code"] == "invalid"
    assert faults.rules() == ()


def test_build_app_rejects_node_outside_profile():
    with pytest.raises(ValueError):
        build_app("metadata-4", CONFIG, FakeClock(), LocalFaultControl("metadata-1", CONFIG))
