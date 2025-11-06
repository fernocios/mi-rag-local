# Tests covering the MCP gateway FastAPI endpoints.

import pytest
from fastapi import HTTPException
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.mark.asyncio
async def test_health_endpoint() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.asyncio
async def test_mcp_success(monkeypatch: pytest.MonkeyPatch) -> None:
    async def mock_send(prompt: str) -> str:
        return f"echo: {prompt}"

    monkeypatch.setattr("app.main.send_to_sim_ai", mock_send)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.post("/mcp", json={"prompt": "hola"})

    assert response.status_code == 200
    assert response.json() == {
        "type": "mcp_response",
        "source": "sim_ai",
        "content": "echo: hola",
    }


@pytest.mark.asyncio
async def test_mcp_sim_ai_error(monkeypatch: pytest.MonkeyPatch) -> None:
    async def mock_send(_: str) -> str:
        raise HTTPException(status_code=502, detail="error de sim")

    monkeypatch.setattr("app.main.send_to_sim_ai", mock_send)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.post("/mcp", json={"prompt": "fallo"})

    assert response.status_code == 502
    assert response.json() == {"detail": "error de sim"}


@pytest.mark.asyncio
async def test_mcp_validation_error(monkeypatch: pytest.MonkeyPatch) -> None:
    # Ensure validation runs before reaching the SIM AI bridge.
    async def mock_send(_: str) -> str:
        return "never called"

    monkeypatch.setattr("app.main.send_to_sim_ai", mock_send)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.post("/mcp", json={"prompt": ""})

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_initialize_handshake() -> None:
    payload = {
        "jsonrpc": "2.0",
        "id": 0,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-03-26",
            "capabilities": {},
            "clientInfo": {"name": "anythingllm", "version": "1.0.0"},
        },
    }

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.post("/mcp", json=payload)

    assert response.status_code == 200
    body = response.json()
    assert body["jsonrpc"] == "2.0"
    assert body["id"] == 0
    assert body["result"]["serverInfo"]["name"] == "MCP Gateway"
    assert "tools" in body["result"]["capabilities"]


@pytest.mark.asyncio
async def test_initialize_notification_ack() -> None:
    payload = {
        "jsonrpc": "2.0",
        "method": "notifications/initialized",
        "params": {},
    }

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.post("/mcp", json=payload)

    assert response.status_code == 204


@pytest.mark.asyncio
async def test_tools_list_returns_sim_ai_tool() -> None:
    payload = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.post("/mcp", json=payload)

    assert response.status_code == 200
    body = response.json()
    assert body["jsonrpc"] == "2.0"
    assert body["id"] == 1
    assert body["result"]["tools"][0]["name"] == "sim_ai.prompt"


@pytest.mark.asyncio
async def test_resources_list_empty() -> None:
    payload = {"jsonrpc": "2.0", "id": 2, "method": "resources/list"}

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.post("/mcp", json=payload)

    assert response.status_code == 200
    body = response.json()
    assert body["result"] == {"resources": []}


@pytest.mark.asyncio
async def test_prompts_list_empty() -> None:
    payload = {"jsonrpc": "2.0", "id": 3, "method": "prompts/list"}

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.post("/mcp", json=payload)

    assert response.status_code == 200
    body = response.json()
    assert body["result"] == {"prompts": []}


@pytest.mark.asyncio
async def test_ping_method() -> None:
    payload = {"jsonrpc": "2.0", "id": 4, "method": "ping"}

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.post("/mcp", json=payload)

    assert response.status_code == 200
    body = response.json()
    assert body["result"] == {}


@pytest.mark.asyncio
async def test_tools_call_success(monkeypatch: pytest.MonkeyPatch) -> None:
    async def mock_send(prompt: str) -> str:
        return f"echo: {prompt}"

    monkeypatch.setattr("app.main.send_to_sim_ai", mock_send)

    payload = {
        "jsonrpc": "2.0",
        "id": 5,
        "method": "tools/call",
        "params": {"name": "sim_ai.prompt", "arguments": {"prompt": "hola"}},
    }

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.post("/mcp", json=payload)

    assert response.status_code == 200
    body = response.json()
    assert body["result"]["content"][0]["text"] == "echo: hola"


@pytest.mark.asyncio
async def test_tools_call_invalid_arguments() -> None:
    payload = {
        "jsonrpc": "2.0",
        "id": 6,
        "method": "tools/call",
        "params": {"name": "sim_ai.prompt", "arguments": {}},
    }

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.post("/mcp", json=payload)

    assert response.status_code == 200
    body = response.json()
    assert body["error"]["code"] == -32602


@pytest.mark.asyncio
async def test_tools_call_unknown_tool() -> None:
    payload = {
        "jsonrpc": "2.0",
        "id": 7,
        "method": "tools/call",
        "params": {"name": "otro.tool", "arguments": {"prompt": "hola"}},
    }

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.post("/mcp", json=payload)

    assert response.status_code == 200
    body = response.json()
    assert body["error"]["code"] == -32601
