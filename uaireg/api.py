"""Optional REST boundary; routes delegate all authorization and business logic to Registry."""

import hmac
import json
import os
import secrets
import sys
import time
from pathlib import Path
from threading import Lock
from typing import Annotated, Literal

from fastapi import BackgroundTasks, Depends, FastAPI, Header, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import Field, SecretStr
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .contracts import CatalogPage, CatalogSummary, Failure, Provider, RuntimeModel, RuntimeResult
from .core import Registry
from .gateway import RUNTIME_ROUTES, install
from .types import (
    Channel,
    Check,
    Error,
    Limits,
    ModelName,
    Name,
    Operation,
    Save,
    Strict,
    require,
    uid,
)


class KeyInput(Strict):
    expected_endpoint: str | None = Field(default=None, max_length=300)
    api_key: SecretStr | None = None
    options: dict[str, str] | None = None


class NewConnection(KeyInput):
    name: Name
    provider: Name


class CatalogImport(Strict):
    provider: Name
    model_ids: list[ModelName] = Field(min_length=1, max_length=500)


class EndpointApproval(Strict):
    endpoint: str = Field(min_length=10, max_length=300)


class EndpointChange(EndpointApproval):
    expected_endpoint: str = Field(min_length=10, max_length=300)
    confirm_endpoint: str = Field(min_length=10, max_length=300)


class AccountRebind(EndpointApproval):
    version: int = Field(gt=0, strict=True)
    api_key: SecretStr


class LocalLogin(Strict):
    password: SecretStr = Field(min_length=1, max_length=256)


class Discovery(Strict):
    then_check: Literal["connect", "both", "use"] | None = None
    limits: Limits = Field(default_factory=Limits)
    operation: Operation | Literal["auto"] = "auto"
    dry_run: bool = False


class Manual(Strict):
    model: ModelName
    operation: Operation


class Preference(Strict):
    kind: Literal["favorite", "later"]
    enabled: bool = Field(strict=True)


class GroupInput(Strict):
    name: Name
    selected: list[Name] | None = None
    filters: dict[str, str] | None = None


class Invoke(Strict):
    app: Name
    channel: Channel
    operation: Operation = "chat"
    text: str = Field(min_length=1, max_length=8192)
    target_id: Name | None = None
    stream: bool = False


auth = HTTPBearer(auto_error=False)


def principal(
    request: Request, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(auth)]
):
    if credentials:
        if (
            credentials.credentials.startswith("uai_key_")
            and request.app.state.app_registry is not None
        ):
            client = request.app.state.app_registry.application_client(credentials.credentials)
            require(request.scope["route"].path in RUNTIME_ROUTES, "FORBIDDEN", 3)
            return client
        for token, registry in request.app.state.identities.items():
            if hmac.compare_digest(token.encode(), credentials.credentials.encode()):
                return registry
    raise Error("UNAUTHENTICATED", 3)


Context = Annotated[Registry, Depends(principal)]


def failure(code, status):
    return JSONResponse({"error": {"code": code, "trace_id": uid("tr")}}, status_code=status)


def create_app(
    tokens: dict[str, Registry],
    *,
    simulation=False,
    hosts=None,
    session_password=None,
    runtime_only=False,
):
    require(
        tokens and all(isinstance(t, str) and len(t) >= 32 for t in tokens),
        "SERVICE_TOKEN_REQUIRED",
        3,
    )
    if simulation:
        require(
            len(tokens) == 1
            and all(c["provider"] == "mock" for c in next(iter(tokens.values())).connections())
        )
    api = FastAPI(
        title="Universal AI Provider & Model Registry",
        version="1.4.1",
        docs_url=None,
        redoc_url=None,
        openapi_url="/v1/openapi.json",
        responses={i: {"model": Failure} for i in (401, 403, 409, 413, 422, 429, 500, 502)},
    )
    if runtime_only:
        require(not simulation and session_password is None and len(tokens) == 1)
    admin = next(iter(tokens.values()))
    api.state.app_registry = admin if len(tokens) == 1 and "owner" in admin.identity.roles else None
    api.state.identities = {} if runtime_only else tokens.copy()
    api.add_middleware(
        TrustedHostMiddleware, allowed_hosts=hosts or ["127.0.0.1", "localhost", "testserver"]
    )

    @api.middleware("http")
    async def boundary(req: Request, call_next):
        try:
            if runtime_only and not (
                req.url.path.startswith(("/v1/runtime/", "/v1/models/", "/docs/"))
                or req.url.path
                in (
                    "/v1/models",
                    "/v1/chat/completions",
                    "/v1/embeddings",
                    "/v1/openapi.json",
                    "/docs",
                )
            ):
                return failure("NOT_FOUND", 404)
            if req.method in ("POST", "PUT", "PATCH"):
                n = req.headers.get("content-length")
                if (
                    not n
                    or not n.isdecimal()
                    or int(n) > 262144
                    or req.headers.get("transfer-encoding")
                ):
                    return failure("SIZE_LIMIT", 413)
            if req.headers.get("origin") and req.headers["origin"] != str(req.base_url).rstrip("/"):
                return failure("ORIGIN_DENIED", 403)
            out = await call_next(req)
        except Exception:
            return failure("INTERNAL_ERROR", 500)
        out.headers.update(
            {
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "Referrer-Policy": "no-referrer",
                "Content-Security-Policy": "default-src 'self'; frame-ancestors 'self'; object-src 'none'; base-uri 'none'; form-action 'self'",
            }
        )
        if req.url.path == "/docs":
            out.headers["Content-Security-Policy"] += "; img-src 'self' data:"
        return out

    @api.exception_handler(Error)
    async def handle(req, exc):
        return failure(
            exc.code,
            401
            if exc.code == "UNAUTHENTICATED"
            else 409
            if exc.code.endswith("CONFLICT")
            else {1: 500, 2: 422, 3: 403, 4: 502, 5: 429}.get(exc.status, 400),
        )

    @api.exception_handler(RequestValidationError)
    async def invalid(req, exc):
        return failure("INVALID_INPUT", 422)

    web = Path(__file__).with_name("panel")

    @api.get("/", include_in_schema=False)
    def panel():
        return FileResponse(web / "index.html")

    @api.get("/panel/{asset}", include_in_schema=False)
    def assets(asset: str):
        require(
            asset
            in {
                "main.js",
                "catalog.js",
                "groups.js",
                "groups.css",
                "integrations.js",
                "integrations.css",
                "snippets.js",
                "style.css",
                "catalog.css",
                "locale.json",
                "mark.svg",
            }
        )
        return FileResponse(web / asset)

    if session_password is not None:
        require(
            len(tokens) == 1 and not simulation and len(session_password) >= 12, "INVALID_SESSION", 3
        )
        lock = Lock()
        failures = []

        @api.post("/local/session", include_in_schema=False)
        def session(body: LocalLogin):
            with lock:
                failures[:] = [ts for ts in failures if time.monotonic() - ts < 60]
                require(len(failures) < 5, "TOO_MANY_ATTEMPTS", 5)
                if not hmac.compare_digest(
                    session_password.encode(), body.password.get_secret_value().encode()
                ):
                    failures.append(time.monotonic())
                    raise Error("UNAUTHENTICATED", 3)
                failures.clear()
                return {"token": next(iter(tokens))}

    @api.get("/bootstrap", include_in_schema=False)
    def bootstrap(request: Request):
        require(request.headers.get("x-uaireg-panel") == "1", "FORBIDDEN", 3)
        return {
            "simulation": simulation,
            "local_login": session_password is not None,
            "token": next(iter(tokens)) if simulation else None,
            "language": next(iter(tokens.values())).language if len(tokens) == 1 else "en",
        }

    @api.get("/v1/providers", response_model=list[Provider])
    def providers(r: Context):
        return r.providers()

    @api.get("/v1/providers/{id}/schema", response_model=Provider)
    def schema(id: Name, r: Context):
        return r.providers(id)

    @api.get("/v1/catalog", response_model=CatalogSummary)
    def directory(r: Context):
        return r.catalog()

    @api.get("/v1/catalog/models", response_model=CatalogPage)
    def catalog_models(
        r: Context,
        provider: Name | None = None,
        q: str = Query("", max_length=200),
        operation: Operation | Literal["unknown"] | None = None,
        offset: int = Query(0, ge=0),
        limit: int = Query(50, ge=1, le=500),
    ):
        return r.catalog_models(provider, q, operation, offset, limit)

    @api.post("/v1/catalog/refresh", response_model=CatalogSummary)
    def refresh(r: Context):
        require(not simulation, "MOCK_ONLY", 3)
        return r.refresh_catalog()

    @api.post("/v1/catalog/{id}/approve", response_model=Provider)
    def approve(id: Name, body: EndpointApproval, r: Context):
        require(not simulation, "MOCK_ONLY", 3)
        return r.approve_provider(id, body.endpoint)

    @api.put("/v1/catalog/{id}/endpoint", response_model=Provider)
    def edit_endpoint(id: Name, body: EndpointChange, r: Context):
        """Owner only: update or reconfirm a previously approved compatible connector. No account is moved."""
        require(not simulation, "MOCK_ONLY", 3)
        return r.update_endpoint(id, **body.model_dump())

    @api.post("/v1/connections/{id}/rebind")
    def rebind(id: Name, body: AccountRebind, r: Context):
        """Bind one account to the approved default with an explicitly supplied key. Clears checks, approvals and estimates."""
        require(not simulation, "MOCK_ONLY", 3)
        return r.rebind_endpoint(id, body.endpoint, body.version, body.api_key.get_secret_value())

    @api.post("/v1/connections/{id}/catalog")
    def catalog_import(id: Name, body: CatalogImport, r: Context):
        require(not simulation, "MOCK_ONLY", 3)
        return r.import_models(id, body.provider, body.model_ids)

    @api.get("/v1/connections")
    def connections(r: Context):
        return r.connections()

    @api.post("/v1/connections", status_code=201)
    def add(data: NewConnection, r: Context):
        require(not simulation or data.provider == "mock", "MOCK_ONLY", 3)
        return r.add(
            data.name,
            data.provider,
            data.api_key.get_secret_value() if data.api_key else None,
            options=data.options,
            expected_endpoint=data.expected_endpoint,
        )

    @api.post("/v1/connections/{id}/rotate")
    def rotate(id: Name, data: KeyInput, r: Context):
        return r.rotate(
            id,
            data.api_key.get_secret_value() if data.api_key else None,
            options=data.options,
            expected_endpoint=data.expected_endpoint,
        )

    @api.post("/v1/connections/{id}/disable")
    def disable(id: Name, r: Context):
        return r.disable(id)

    @api.delete("/v1/connections/{id}")
    def delete(id: Name, r: Context):
        return r.disable(id, True)

    @api.post("/v1/connections/{id}/test")
    def test(id: Name, r: Context):
        return r.test(id)

    @api.post("/v1/connections/{id}/discover")
    def discover(id: Name, r: Context, data: Discovery | None = None):
        return r.discover(id, **(data or Discovery()).model_dump(mode="json"))

    @api.post("/v1/connections/{id}/manual")
    def manual(id: Name, r: Context, data: Manual):
        return r.manual(id, data.model, data.operation)

    @api.get("/v1/targets")
    def targets(r: Context, offset: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=500)):
        rows = r.targets()
        return {"items": rows[offset : offset + limit], "total": len(rows), "offset": offset}

    @api.put("/v1/targets/{id}/preferences")
    def preference(id: Name, data: Preference, r: Context):
        return r.preference(id, data.kind, data.enabled)

    @api.get("/v1/groups")
    def groups(r: Context):
        return r.groups()

    @api.post("/v1/groups")
    def group(r: Context, data: GroupInput):
        return r.group(**data.model_dump())

    @api.put("/v1/groups/{id}")
    def update(id: Name, r: Context, data: GroupInput):
        require(id == data.name)
        return r.group(**data.model_dump(), edit=True)

    @api.delete("/v1/groups/{id}")
    def remove(id: Name, r: Context):
        return r.group(id, delete=True)

    @api.get("/v1/checks")
    def runs(r: Context):
        return r.runs()

    @api.post("/v1/checks", status_code=202)
    def check(
        data: Check,
        r: Context,
        background: BackgroundTasks,
        idempotency_key: str | None = Header(None),
    ):
        item = r.check(**data.model_dump(mode="json"), defer=True, idempotency=idempotency_key)
        if item.get("state") == "queued":
            background.add_task(r.resume, item["id"])
        return item

    @api.get("/v1/checks/{id}")
    def run(id: Name, r: Context):
        return r.run(id)

    @api.post("/v1/checks/{id}/cancel")
    def cancel(id: Name, r: Context):
        return r.cancel(id)

    @api.post("/v1/checks/{id}/resume")
    def resume(id: Name, r: Context, background: BackgroundTasks):
        item = r.run(id)
        r._allow("operator")
        background.add_task(r.resume, id)
        return {"id": id, "state": item["state"]}

    @api.post("/v1/checks/{id}/retry")
    def retry(id: Name, r: Context, data: Limits):
        return r.retry(id, data.model_dump(mode="json"))

    @api.get("/v1/activations")
    def activations(r: Context):
        return r.activations()

    @api.put("/v1/activations")
    def save(data: Save, r: Context):
        return r.save(**data.model_dump())

    @api.get("/v1/audit")
    def audit(r: Context):
        return r.audit()

    @api.get("/v1/runtime/models", response_model=list[RuntimeModel])
    def models(app: Name, channel: Channel, r: Context, operation: Operation | None = None):
        return r.active(app, channel, operation)

    @api.post("/v1/runtime/chat", response_model=RuntimeResult)
    @api.post("/v1/runtime/invoke", response_model=RuntimeResult)
    def invoke(request: Request, r: Context, data: Invoke):
        if request.url.path.endswith("/chat"):
            require(data.operation == "chat")
        params = data.model_dump(exclude={"stream"})
        if data.stream:
            stream = r.stream(**params)
            first = next(stream)

            def encode():
                yield json.dumps(first) + "\n"
                for event in stream:
                    yield json.dumps(event) + "\n"

            return StreamingResponse(encode(), media_type="application/x-ndjson")
        return r.invoke(**params)

    install(api, principal, runtime_only)
    return api


def serve(registry, port=8787, simulation=False, session_password=None, runtime_only=False):
    import uvicorn

    token = (
        secrets.token_hex(32)
        if runtime_only or simulation or session_password is not None
        else os.getenv("UAIREG_TOKEN", "")
    )
    api = create_app(
        {token: registry},
        simulation=simulation,
        session_password=session_password,
        runtime_only=runtime_only,
    )
    print(f"http://127.0.0.1:{port}/" + ("docs" if runtime_only else ""), file=sys.stderr, flush=True)
    uvicorn.run(api, host="127.0.0.1", port=port, access_log=False, log_level="warning")
