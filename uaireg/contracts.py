"""Strict responses shared by REST clients, OpenAPI and schema examples."""

from typing import Literal

from pydantic import Field

from .types import Channel, Name, Operation, Strict


class RuntimeModel(Strict):
    target_id: Name
    model: str
    operation: Operation
    channel: Channel
    default: bool


class RuntimeResult(Strict):
    target_id: Name
    operation: Operation
    output: str | list[float] | dict
    trace_id: Name


class FailureDetail(Strict):
    code: str
    trace_id: Name


class Failure(Strict):
    error: FailureDetail


class AuthField(Strict):
    id: Literal["api_key"]
    label: str
    input: Literal["password"]
    required: Literal[True]
    writeOnly: Literal[True]
    secret: Literal[True]


class Auth(Strict):
    type: Literal[
        "bearer",
        "api-key",
        "x-api-key",
        "x-goog-api-key",
        "synthetic",
        "aws",
        "adc",
        "none",
        "unconfigured",
    ]
    fields: list[AuthField] = Field(max_length=1)


class DiscoveryInfo(Strict):
    method: Literal["GET"] | None
    path: str | None
    paging: Literal["mock", "manual", "after_id", "token", "tags", "foundation", "models", "list"]


class Provider(Strict):
    provider_id: Name
    name: str
    owner: str
    logo_text: str
    adapter: Literal[
        "mock", "openai", "gemini", "anthropic", "compatible", "ollama", "bedrock", "catalog"
    ]
    endpoint: str | None
    hosting: Literal["simulation", "local", "remote"]
    api_version: str
    auth: Auth
    options: list[Name]
    discovery: DiscoveryInfo
    connect: Literal["metadata", "provider_only", "inference", "unconfigured"]
    probes: list[Operation]
    rate_limits: str
    errors: str
    docs_url: str | None
    website: str | None
    key_url: str | None
    pricing_url: str | None
    source: str
    reviewed_at: str | None = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    schema_version: Literal[1]
    min_adapter: str


class CatalogProvider(Strict):
    provider_id: Name
    name: str
    source_id: str | None
    source_name: str | None
    model_count: int
    integration: Literal["ready", "review", "reference"]
    candidate: str | None
    original_endpoint: str | None = None
    auth: str | None
    adapter: str | None
    discovery: str | None


class CatalogSummary(Strict):
    source: str
    fetched_at: str
    content_hash: str
    provider_count: int
    source_count: int
    model_count: int
    ready_count: int
    providers: list[CatalogProvider]


class CatalogModel(Strict):
    provider_id: Name
    model: str
    display_name: str
    canonical_id: str | None
    family: str | None
    description: str
    operation: Operation | Literal["unknown"]
    kind: str
    inputs: list[str]
    outputs: list[str]
    context: int | float | None
    input_limit: int | float | None
    output_limit: int | float | None
    capabilities: dict[str, bool | None]
    cost: dict[str, int | float | None] = Field(
        description="Public USD estimates per million tokens. Not an account price or spending authorization."
    )
    release_date: str
    updated: str
    status: str | None
    selectable: bool


class CatalogPage(Strict):
    items: list[CatalogModel]
    total: int
    offset: int
    limit: int
    fetched_at: str
