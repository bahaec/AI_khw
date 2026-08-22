import json

import httpx
import pytest
import respx
from unittest.mock import patch

from civilization_os.core.devin_client import (
    DevinAPIError,
    DevinClient,
    MockDevinClient,
)

BASE = "https://api.devin.ai"
ORG = "org-test"
SELF_URL = f"{BASE}/v3/self"


def mock_self(respx_mock=respx):
    return respx_mock.get(SELF_URL).mock(
        return_value=httpx.Response(
            200, json={"principal_type": "pat_user", "user_name": "tester", "org_id": ORG}
        )
    )


def mock_empty_messages(session_id: str, respx_mock=respx):
    return respx_mock.get(f"{BASE}/v3/organizations/{ORG}/sessions/{session_id}/messages").mock(
        return_value=httpx.Response(200, json={"items": [], "end_cursor": None, "has_next_page": False, "total": 0})
    )


# ------------------------------------------------------------- MockDevinClient --
async def test_mock_client_create_session_returns_default_reasoning():
    client = MockDevinClient()
    state = await client.create_session("hello", structured_output_schema={"type": "object"})
    assert state.status_enum == "finished"
    assert "mock brain" in state.structured_output["reasoning"]


async def test_mock_client_custom_responder():
    client = MockDevinClient(responder=lambda prompt, schema: {"reasoning": f"echo:{prompt}"})
    state = await client.create_session("hi there")
    assert state.structured_output["reasoning"] == "echo:hi there"


async def test_mock_client_send_message_updates_structured_output():
    client = MockDevinClient(responder=lambda prompt, schema: {"reasoning": prompt})
    state = await client.create_session("first")
    await client.send_message(state.session_id, "second")
    updated = await client.get_session(state.session_id)
    assert updated.structured_output["reasoning"] == "second"
    assert len(updated.messages) == 1


async def test_mock_client_is_mock_flag():
    assert MockDevinClient().is_mock is True


async def test_mock_client_whoami():
    who = await MockDevinClient().whoami()
    assert who["org_id"]


# ------------------------------------------------------------- real DevinClient --
@respx.mock
async def test_whoami_resolves_and_caches_org_id():
    route = mock_self()
    client = DevinClient("cog_test", BASE)
    who = await client.whoami()
    assert who["org_id"] == ORG
    # create_session triggers org_id resolution internally, reusing the cached value
    mock_empty_messages("sess-1")
    respx.post(f"{BASE}/v3/organizations/{ORG}/sessions").mock(
        return_value=httpx.Response(200, json={"session_id": "sess-1", "url": "https://app.devin.ai/sessions/sess-1", "status": "new"})
    )
    await client.create_session("do the thing")
    await client.create_session("do another thing")
    assert route.call_count == 1  # /v3/self only hit once, then cached
    await client.aclose()


@respx.mock
async def test_create_session_sends_correct_payload_and_parses_response():
    mock_self()
    route = respx.post(f"{BASE}/v3/organizations/{ORG}/sessions").mock(
        return_value=httpx.Response(200, json={"session_id": "sess-1", "url": "https://app.devin.ai/sessions/sess-1", "status": "new"})
    )
    client = DevinClient("cog_test", BASE, default_max_acu_limit=5)
    state = await client.create_session(
        "do the thing", structured_output_schema={"type": "object"}, tags=["t1"], title="Test",
    )
    assert state.session_id == "sess-1"
    assert state.url == "https://app.devin.ai/sessions/sess-1"
    assert state.status_enum == "working"
    request = route.calls[0].request
    assert request.headers["Authorization"] == "Bearer cog_test"
    body = json.loads(request.content)
    assert body["prompt"] == "do the thing"
    assert body["tags"] == ["t1"]
    assert body["title"] == "Test"
    assert body["max_acu_limit"] == 5
    assert body["structured_output_required"] is True
    await client.aclose()


@respx.mock
async def test_get_session_parses_status_and_structured_output():
    mock_self()
    respx.get(f"{BASE}/v3/organizations/{ORG}/sessions/sess-1").mock(
        return_value=httpx.Response(200, json={
            "session_id": "sess-1", "status": "running", "status_detail": "working",
            "structured_output": {"reasoning": "thinking"}, "pull_requests": [],
        })
    )
    respx.get(f"{BASE}/v3/organizations/{ORG}/sessions/sess-1/messages").mock(
        return_value=httpx.Response(200, json={
            "items": [{"event_id": "e1", "source": "devin", "message": "hi", "created_at": 123}],
        })
    )
    client = DevinClient("cog_test", BASE)
    state = await client.get_session("sess-1")
    assert state.status_enum == "working"
    assert state.structured_output == {"reasoning": "thinking"}
    assert len(state.messages) == 1
    assert state.messages[0].message == "hi"
    await client.aclose()


@respx.mock
async def test_get_session_maps_exit_status_and_pull_request():
    mock_self()
    respx.get(f"{BASE}/v3/organizations/{ORG}/sessions/sess-1").mock(
        return_value=httpx.Response(200, json={
            "session_id": "sess-1", "status": "exit",
            "pull_requests": [{"pr_url": "https://github.com/org/repo/pull/1", "pr_state": "open"}],
        })
    )
    mock_empty_messages("sess-1")
    client = DevinClient("cog_test", BASE)
    state = await client.get_session("sess-1")
    assert state.status_enum == "finished"
    assert state.is_terminal is True
    assert state.pull_request_url == "https://github.com/org/repo/pull/1"
    await client.aclose()


@respx.mock
async def test_send_message_posts_to_message_endpoint():
    mock_self()
    route = respx.post(f"{BASE}/v3/organizations/{ORG}/sessions/sess-1/messages").mock(
        return_value=httpx.Response(200, json=None)
    )
    client = DevinClient("cog_test", BASE)
    await client.send_message("sess-1", "please continue")
    assert json.loads(route.calls[0].request.content) == {"message": "please continue"}
    await client.aclose()


@respx.mock
async def test_error_response_raises_devin_api_error():
    mock_self()
    respx.get(f"{BASE}/v3/organizations/{ORG}/sessions/missing").mock(
        return_value=httpx.Response(404, json={"detail": "not found"})
    )
    client = DevinClient("cog_test", BASE)
    with pytest.raises(DevinAPIError) as exc_info:
        await client.get_session("missing")
    assert exc_info.value.status_code == 404
    await client.aclose()


@respx.mock
async def test_transient_error_is_retried_then_succeeds():
    mock_self()
    route = respx.get(f"{BASE}/v3/organizations/{ORG}/sessions/sess-1").mock(
        side_effect=[
            httpx.Response(500, json={"detail": "boom"}),
            httpx.Response(200, json={"session_id": "sess-1", "status": "exit", "pull_requests": []}),
        ]
    )
    mock_empty_messages("sess-1")
    client = DevinClient("cog_test", BASE)
    with patch("civilization_os.core.devin_client.asyncio.sleep", return_value=None):
        state = await client.get_session("sess-1")
    assert state.status_enum == "finished"
    assert route.call_count == 2
    await client.aclose()


@respx.mock
async def test_wait_for_update_polls_until_structured_output_appears():
    mock_self()
    respx.get(f"{BASE}/v3/organizations/{ORG}/sessions/sess-1").mock(
        side_effect=[
            httpx.Response(200, json={"session_id": "sess-1", "status": "running", "pull_requests": []}),
            httpx.Response(200, json={"session_id": "sess-1", "status": "running", "pull_requests": []}),
            httpx.Response(200, json={
                "session_id": "sess-1", "status": "exit", "pull_requests": [],
                "structured_output": {"reasoning": "done"},
            }),
        ]
    )
    mock_empty_messages("sess-1")
    client = DevinClient("cog_test", BASE)
    with patch("civilization_os.core.devin_client.asyncio.sleep", return_value=None):
        state = await client.wait_for_update("sess-1", timeout=30, poll_interval=0.01)
    assert state.structured_output == {"reasoning": "done"}
    await client.aclose()


@respx.mock
async def test_wait_for_update_times_out_and_returns_last_known_state():
    mock_self()
    respx.get(f"{BASE}/v3/organizations/{ORG}/sessions/sess-1").mock(
        return_value=httpx.Response(200, json={"session_id": "sess-1", "status": "running", "pull_requests": []})
    )
    mock_empty_messages("sess-1")
    client = DevinClient("cog_test", BASE)
    fake_time = {"t": 0.0}

    def fake_monotonic():
        fake_time["t"] += 100  # jump straight past the deadline after first check
        return fake_time["t"]

    with patch("civilization_os.core.devin_client.time.monotonic", side_effect=fake_monotonic), \
         patch("civilization_os.core.devin_client.asyncio.sleep", return_value=None):
        state = await client.wait_for_update("sess-1", timeout=1.0, poll_interval=0.01)
    assert state.status_enum == "working"
    assert state.structured_output is None
    await client.aclose()


def test_real_client_requires_api_key():
    with pytest.raises(ValueError):
        DevinClient("", BASE)
