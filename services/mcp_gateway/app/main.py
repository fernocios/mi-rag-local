# FastAPI entrypoint exposing MCP-compatible endpoints.
import os

import httpx
from fastapi import Body, FastAPI, HTTPException, Response, status
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from .models import (
    ErrorResponse,
    MCPInitializeRequest,
    MCPRequest,
    MCPResponse,
    SimAIToolArguments,
    ToolDefinition,
    ToolsCallRequest,
)
from .utils import extract_sim_ai_content, log_stage


app = FastAPI(title="MCP Gateway", version="1.0.0")


SIM_AI_TOOL_NAME = "sim_ai.prompt"
SIM_AI_TOOL = ToolDefinition(
    name=SIM_AI_TOOL_NAME,
    description="Puentea solicitudes a SIM AI y devuelve la respuesta textual.",
    inputSchema={
        "type": "object",
        "properties": {
            "prompt": {
                "type": "string",
                "description": "Texto a enviar a SIM AI.",
            }
        },
        "required": ["prompt"],
    },
    annotations={"title": "SIM AI"},
)


def json_rpc_error(
    request_id: int | str | None,
    *,
    code: int,
    message: str,
) -> JSONResponse:
    return JSONResponse(
        {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}},
        status_code=status.HTTP_200_OK,
    )


@app.get("/health", response_model=dict)
async def healthcheck() -> dict[str, str]:
    """Simple readiness probe for orchestration."""
    return {"status": "ok"}


async def send_to_sim_ai(prompt: str) -> str:
    """Forward the prompt to SIM AI and return the processed text."""
    sim_ai_url = os.getenv("SIM_AI_URL")
    if not sim_ai_url:
        log_stage("error", "SIM_AI_URL no configurada")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="SIM_AI_URL no configurada",
        )

    payload = {"flow": "default", "input": prompt}
    log_stage("enviado a SIM AI", f"url={sim_ai_url}")

    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(sim_ai_url, json=payload, timeout=30.0)
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        status_code = exc.response.status_code if exc.response else "desconocido"
        log_stage("error", f"SIM AI devolvio estado {status_code}")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"SIM AI devolvio estado {status_code}",
        ) from exc
    except httpx.RequestError as exc:
        log_stage("error", f"Fallo de red con SIM AI: {exc}")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="No se pudo contactar a SIM AI",
        ) from exc

    try:
        data = response.json()
    except ValueError as exc:
        log_stage("error", "Respuesta de SIM AI no es JSON valido")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Respuesta de SIM AI no es JSON valido",
        ) from exc

    log_stage("respuesta recibida", f"status={response.status_code}")
    content = extract_sim_ai_content(data)
    return content


@app.post(
    "/mcp",
    response_model=MCPResponse,
    responses={
        500: {"model": ErrorResponse},
        502: {"model": ErrorResponse},
    },
)
async def handle_mcp(payload: dict = Body(...)) -> MCPResponse | JSONResponse:
    """Main MCP entrypoint called by AnythingLLM."""
    if "method" in payload:
        method = payload.get("method")
        log_stage("mcp metodo", method or "<sin metodo>")
        if method == "initialize":
            init_request = MCPInitializeRequest.model_validate(payload)
            result = {
                "protocolVersion": init_request.params.protocolVersion,
                "serverInfo": {"name": app.title, "version": app.version or "1.0.0"},
                "capabilities": {"tools": {}},
            }
            return JSONResponse(
                {"jsonrpc": "2.0", "id": init_request.id, "result": result},
                status_code=status.HTTP_200_OK,
            )

        if method == "notifications/initialized":
            return Response(status_code=status.HTTP_204_NO_CONTENT)

        if method == "tools/list":
            return JSONResponse(
                {
                    "jsonrpc": "2.0",
                    "id": payload.get("id"),
                    "result": {"tools": [SIM_AI_TOOL.model_dump()]},
                },
                status_code=status.HTTP_200_OK,
            )

        if method == "resources/list":
            return JSONResponse(
                {
                    "jsonrpc": "2.0",
                    "id": payload.get("id"),
                    "result": {"resources": []},
                },
                status_code=status.HTTP_200_OK,
            )

        if method == "prompts/list":
            return JSONResponse(
                {
                    "jsonrpc": "2.0",
                    "id": payload.get("id"),
                    "result": {"prompts": []},
                },
                status_code=status.HTTP_200_OK,
            )

        if method == "ping":
            return JSONResponse(
                {
                    "jsonrpc": "2.0",
                    "id": payload.get("id"),
                    "result": {},
                },
                status_code=status.HTTP_200_OK,
            )

        if method == "tools/call":
            call_request = ToolsCallRequest.model_validate(payload)
            request_id = call_request.id
            tool_name = call_request.params.name
            if tool_name != SIM_AI_TOOL_NAME:
                log_stage("herramienta desconocida", tool_name)
                return json_rpc_error(
                    request_id,
                    code=-32601,
                    message=f"Herramienta no soportada: {tool_name}",
                )

            try:
                args = SimAIToolArguments.model_validate(call_request.params.arguments or {})
            except ValidationError:
                return json_rpc_error(
                    request_id,
                    code=-32602,
                    message="Argumentos invalidos: 'prompt' requerido",
                )

            log_stage("tool call", args.prompt)
            content = await send_to_sim_ai(args.prompt)
            return JSONResponse(
                {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "result": {
                        "content": [
                            {
                                "type": "text",
                                "text": content,
                            }
                        ]
                    },
                },
                status_code=status.HTTP_200_OK,
            )

        log_stage("mcp metodo no soportado", str(method))
        return json_rpc_error(
            payload.get("id"),
            code=-32601,
            message=f"Metodo MCP no soportado: {method}",
        )

    try:
        request = MCPRequest.model_validate(payload)
    except ValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="prompt invalido",
        ) from exc
    log_stage("recibido", request.prompt)
    content = await send_to_sim_ai(request.prompt)
    return MCPResponse(content=content)
