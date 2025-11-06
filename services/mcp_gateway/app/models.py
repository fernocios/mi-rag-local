# Pydantic models describing request and response payloads.
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError, constr


class ClientInfo(BaseModel):
    name: str
    version: str | None = None


class MCPInitializeParams(BaseModel):
    protocolVersion: str
    capabilities: dict[str, Any] = Field(default_factory=dict)
    clientInfo: ClientInfo


class MCPInitializeRequest(BaseModel):
    jsonrpc: Literal["2.0"]
    id: int | str | None = None
    method: Literal["initialize"]
    params: MCPInitializeParams


class MCPRequest(BaseModel):
    prompt: constr(strip_whitespace=True, min_length=1)  # type: ignore[call-arg]


class MCPResponse(BaseModel):
    type: Literal["mcp_response"] = "mcp_response"
    source: str = "sim_ai"
    content: str


class ToolDefinition(BaseModel):
    name: str
    description: str
    inputSchema: dict[str, Any]
    annotations: dict[str, Any] | None = None


class ToolCallParams(BaseModel):
    name: str
    arguments: dict[str, Any] | None = None


class ToolsCallRequest(BaseModel):
    jsonrpc: Literal["2.0"]
    id: int | str | None = None
    method: Literal["tools/call"]
    params: ToolCallParams


class SimAIToolArguments(BaseModel):
    prompt: constr(strip_whitespace=True, min_length=1)  # type: ignore[call-arg]


class ErrorResponse(BaseModel):
    detail: str
