"""Application management, local Swagger, and a bounded OpenAI-compatible protocol."""

import base64
import json
import struct
import time
from pathlib import Path
from typing import Literal

from fastapi import Depends
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import Field

from .integrations import Application, KeyRequest, RuntimePrice
from .types import Name, Strict, require, uid

ROOT = Path(__file__).parent
DOCS = ROOT / "swagger"
KITS = ROOT / "kits"


class State(Strict):
    enabled: bool = Field(strict=True)


class TextPart(Strict):
    type: Literal["text"]
    text: str


class Message(Strict):
    role: Literal["system", "developer", "user", "assistant"]
    content: str | list[TextPart]


class Completion(Strict):
    model: Name
    messages: list[Message] = Field(min_length=1, max_length=64)
    max_tokens: int | None = Field(default=None, gt=0, le=1000000)
    max_completion_tokens: int | None = Field(default=None, gt=0, le=1000000)
    temperature: float | None = Field(default=None, ge=0, le=2)
    stream: bool = False
    n: Literal[1] = 1


class Embedding(Strict):
    model: Name
    input: str | list[str]
    encoding_format: Literal["float", "base64"] = "float"


def application(r):
    require(r._binding, "APPLICATION_KEY_REQUIRED", 3)
    return r._binding[0]


def model_list(r):
    aid = application(r)
    items = {}
    for channel, operation in (("chat", "chat"), ("system", "embeddings")):
        if channel not in r.identity.channels:
            continue
        for row in r.active(aid, channel, operation):
            item = items.setdefault(
                row["target_id"],
                dict(
                    id=row["target_id"],
                    object="model",
                    created=0,
                    owned_by="uaireg",
                    name=row["model"],
                    operations=[],
                ),
            )
            item["operations"].append(operation)
    return list(items.values())


def event_stream(result):
    base = {**result, "object": "chat.completion.chunk"}
    text = result["choices"][0]["message"]["content"]

    def event(delta, finish=None):
        return (
            "data: "
            + json.dumps(
                base | {"choices": [dict(index=0, delta=delta, finish_reason=finish)]},
                ensure_ascii=False,
            )
            + "\n\n"
        )

    yield event({"role": "assistant"})
    for i in range(0, len(text), 64):
        yield event({"content": text[i : i + 64]})
    yield event({}, "stop")
    yield "data: [DONE]\n\n"


RUNTIME_ROUTES = frozenset(
    {
        "/v1/runtime/models",
        "/v1/runtime/chat",
        "/v1/runtime/invoke",
        "/v1/models",
        "/v1/models/{model}",
        "/v1/chat/completions",
        "/v1/embeddings",
    }
)


class GatewayModel(Strict):
    id: Name
    name: str
    object: Literal["model"]
    owned_by: str
    created: int
    operations: list[Literal["chat", "embeddings"]]


class GatewayModels(Strict):
    object: Literal["list"]
    data: list[GatewayModel]


class AssistantText(Strict):
    role: Literal["assistant"]
    content: str


class Choice(Strict):
    index: int
    message: AssistantText
    finish_reason: Literal["stop"]


class CompletionResponse(Strict):
    id: Name
    object: Literal["chat.completion"]
    created: int
    model: Name
    choices: list[Choice]


class Vector(Strict):
    index: int
    object: Literal["embedding"]
    embedding: list[float] | str


class EmbeddingResponse(Strict):
    object: Literal["list"]
    model: Name
    data: list[Vector]


def install(api, principal, runtime_only):
    ctx = Depends(principal)

    @api.get("/docs", include_in_schema=False)
    def docs():
        return FileResponse(DOCS / "index.html")

    @api.get("/docs/{asset}", include_in_schema=False)
    def doc_asset(asset: str):
        require(
            asset
            in {
                "ui.js",
                "swagger-ui.css",
                "swagger-ui-bundle.js",
                "LICENSE",
                "NOTICE",
                "swagger-ui-bundle.js.LICENSE.txt",
            }
        )
        return FileResponse(DOCS / asset)

    @api.get("/v1/integrations", tags=["Integration Center"])
    def applications(r=ctx):
        return r.integrations()

    @api.post("/v1/integrations", tags=["Integration Center"], status_code=201)
    def register(data: Application, r=ctx):
        return r.register_integration(data)

    @api.put("/v1/integrations/{id}", tags=["Integration Center"])
    def edit(id: Name, data: Application, r=ctx):
        require(id == data.id)
        return r.register_integration(data, edit=True)

    @api.patch("/v1/integrations/{id}", tags=["Integration Center"])
    def enable(id: Name, data: State, r=ctx):
        return r.integration_state(id, data.enabled)

    @api.post("/v1/integrations/{id}/keys", status_code=201, tags=["Integration Center"])
    def issue(id: Name, data: KeyRequest, r=ctx):
        """Returns a new bearer once. Supply replace for atomic rotation."""
        return r.issue_key(id, **data.model_dump())

    @api.delete("/v1/integrations/{id}/keys/{kid}", tags=["Integration Center"])
    def revoke(id: Name, kid: Name, r=ctx):
        return r.revoke_key(id, kid)

    @api.get("/v1/integration-policy", tags=["Integration Center"])
    def read_prices(r=ctx):
        r._allow()
        return r.policy()

    @api.put("/v1/integration-policy", tags=["Integration Center"])
    def write_price(data: RuntimePrice, r=ctx):
        return r.runtime_price(data)

    @api.get("/v1/kits", tags=["Integration Center"])
    def list_kits(r=ctx):
        r._allow()
        return json.loads((KITS / "index.json").read_text("utf8"))

    @api.get("/v1/kits/{kit}", tags=["Integration Center"], response_class=FileResponse)
    def download(kit: Name, r=ctx):
        r._allow()
        require(kit in {k["id"] for k in list_kits(r)}, "UNKNOWN_KIT")
        return FileResponse(
            KITS / (kit + ".zip"), media_type="application/zip", filename="uaireg-" + kit + ".zip"
        )

    @api.get("/v1/models", response_model=GatewayModels, tags=["OpenAI compatibility"])
    def models(r=ctx):
        """Use an application key. IDs are account-qualified registry target IDs."""
        return {"object": "list", "data": model_list(r)}

    @api.get("/v1/models/{model}", response_model=GatewayModel, tags=["OpenAI compatibility"])
    def retrieve(model: Name, r=ctx):
        result = next((m for m in model_list(r) if m["id"] == model), None)
        require(result, "NO_ACTIVE_MODEL", 3)
        return result

    @api.post(
        "/v1/chat/completions",
        response_model=CompletionResponse,
        responses={200: {"content": {"text/event-stream": {"schema": {"type": "string"}}}}},
        tags=["OpenAI compatibility"],
    )
    def completion(data: Completion, r=ctx):
        """Text messages, one choice, optional SSE buffered after provider validation. Use target ID or default."""
        aid = application(r)
        require(not (data.max_tokens and data.max_completion_tokens))
        messages = [
            {
                "role": m.role,
                "content": m.content
                if isinstance(m.content, str)
                else "".join(p.text for p in m.content),
            }
            for m in data.messages
        ]
        require(
            any(m["role"] == "user" for m in messages) and all(m["content"].strip() for m in messages)
        )
        answer = r.invoke(
            aid,
            "chat",
            "chat",
            "\n".join(m["content"] for m in messages),
            None if data.model == "default" else data.model,
            messages=messages,
            limit=data.max_completion_tokens or data.max_tokens,
            temperature=data.temperature,
        )
        result = dict(
            id=uid("chatcmpl"),
            object="chat.completion",
            created=int(time.time()),
            model=answer["target_id"],
            choices=[
                dict(
                    index=0,
                    message=dict(role="assistant", content=answer["output"]),
                    finish_reason="stop",
                )
            ],
        )
        if data.stream:
            return StreamingResponse(event_stream(result), media_type="text/event-stream")
        return result

    @api.post("/v1/embeddings", response_model=EmbeddingResponse, tags=["OpenAI compatibility"])
    def embeddings(data: Embedding, r=ctx):
        """One text per request. Requires System-channel embeddings activation."""
        aid = application(r)
        require(isinstance(data.input, str) or len(data.input) == 1, "SINGLE_INPUT_REQUIRED")
        x = data.input if isinstance(data.input, str) else data.input[0]
        answer = r.invoke(
            aid, "system", "embeddings", x, None if data.model == "default" else data.model
        )
        value = answer["output"]
        if data.encoding_format == "base64":
            value = base64.b64encode(struct.pack(f"<{len(value)}f", *value)).decode("ascii")
        return dict(
            object="list",
            model=answer["target_id"],
            data=[dict(index=0, object="embedding", embedding=value)],
        )

    if runtime_only:
        # Do not publish admin handlers in the runtime OpenAPI contract.
        api.router.routes[:] = [
            route
            for route in api.router.routes
            if route.path in RUNTIME_ROUTES
            or route.path in ("/docs", "/docs/{asset}", "/v1/openapi.json")
        ]
