"""Language-neutral public inputs and safe failure codes."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError

VERSION = "0.4.1"
Name = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$")]
ModelName = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._:/@+-]{0,239}$")]
Operation = Literal[
    "chat",
    "text",
    "embeddings",
    "vision",
    "image",
    "audio",
    "transcription",
    "video",
    "stream",
    "tools",
    "structured",
    "search",
    "files",
    "reasoning",
    "fine_tuning",
]
Channel = Literal["system", "chat"]
Money = Annotated[
    Decimal, Field(ge=0, le=10000, max_digits=15, decimal_places=9, allow_inf_nan=False)
]


def now():
    return datetime.now(UTC)


def utc():
    return now().isoformat()


def uid(prefix):
    return prefix + "_" + uuid4().hex[:20]


class Error(Exception):
    def __init__(self, code, status=2):
        self.code = code
        self.status = status
        super().__init__(code)


def require(condition, code="INVALID_INPUT", status=2):
    if not condition:
        raise Error(code, status)


def parse(schema, value):
    try:
        return TypeAdapter(schema).validate_python(value)
    except (ValueError, TypeError, ValidationError):
        raise Error("INVALID_INPUT") from None


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)


class All(Strict):
    type: Literal["all"]


class Group(Strict):
    type: Literal["group"]
    group_id: Name
    expected: list[Name] | None = Field(default=None, min_length=1, max_length=5000)


class Selected(Strict):
    type: Literal["selected"]
    target_ids: list[Name] = Field(min_length=1, max_length=5000)


class Model(Strict):
    type: Literal["model"]
    target_id: Name


Scope = Annotated[All | Group | Selected | Model, Field(discriminator="type")]


class Limits(Strict):
    max_requests: int = Field(default=100, gt=0, le=10000)
    budget_usd: Money = Decimal(0)
    concurrency: int = Field(default=1, ge=1, le=16)
    max_tokens: int = Field(default=16, ge=1, le=512)
    timeout: int = Field(default=15, ge=1, le=60)
    max_media: int = Field(default=0, ge=0, le=8)


class Policy(Limits):
    concurrency: int = Field(default=2, ge=1, le=16)
    ttl: int = Field(default=86400, ge=1, le=2592000)
    prices: dict[Name, dict[Operation, Money]] = {}
    runtime_calls: int = Field(default=60, ge=1, le=10000)
    runtime_budget_usd: Money = Decimal(0)


class ProbeApproval(Strict):
    """Positive owner estimate for one frozen usability probe, never a policy edit."""

    plan_id: str = Field(pattern=r"^[a-f0-9]{64}$")
    estimate_usd: Money = Field(gt=0)


class Check(Strict):
    mode: Literal["connect", "use", "both"]
    scope: Scope
    operation: Operation | Literal["auto"] = "auto"
    limits: Limits = Field(default_factory=Limits)
    approval: ProbeApproval | None = None
    dry_run: bool = False


class Change(Strict):
    app: Name
    target_id: Name
    operation: Operation
    channel: Literal["chat", "system", "both"]
    enabled: bool = Field(strict=True)
    default: bool = Field(default=False, strict=True)


class Save(Strict):
    revision: int = Field(ge=0)
    changes: list[Change] = Field(min_length=1, max_length=5000)
    dry_run: bool = False


class Identity(Strict):
    model_config = ConfigDict(frozen=True, extra="forbid")
    actor: Name = "local"
    roles: frozenset[Literal["owner", "credentials", "operator", "admin", "runtime", "audit"]] = (
        frozenset()
    )
    apps: frozenset[Name] = frozenset()
    channels: frozenset[Channel] = frozenset({"chat", "system"})


def public_connection(c):
    return {
        k: c[k]
        for k in [
            "id",
            "name",
            "provider",
            "version",
            "config",
            "state",
            "has_key",
            "created",
            "updated",
            "options",
            "endpoint",
        ]
    }


def validate_model(model):
    parse(ModelName, model)
    require(all(s not in ("", ".", "..") for s in model.split("/")))
    return model
