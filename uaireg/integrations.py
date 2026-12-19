"""Owner-controlled applications. Policy, authorization and reservations use the same store."""

import copy
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Literal

from pydantic import Field

from .types import Channel, Identity, Money, Name, Strict, now, parse, require, uid, utc


class Application(Strict):
    id: Name
    name: str = Field(min_length=1, max_length=100)
    channels: list[Channel] = Field(min_length=1, max_length=2)
    targets: list[Name] = Field(default_factory=list, max_length=5000)
    groups: list[Name] = Field(default_factory=list, max_length=300)
    rpm: int = Field(default=30, ge=1, le=10000)
    daily_requests: int = Field(default=1000, ge=1, le=10000000)
    daily_usd: Money = Decimal(0)
    enabled: bool = Field(default=True, strict=True)


class KeyRequest(Strict):
    label: str = Field(min_length=1, max_length=60)
    days: int = Field(default=90, ge=1, le=365)
    replace: Name | None = None


class RuntimePrice(Strict):
    connection: Name
    operation: Literal["chat", "embeddings"]
    estimate_usd: Money
    runtime_budget_usd: Money
    max_tokens: int = Field(ge=1, le=512)


def blank():
    return dict(requests=0, succeeded=0, failed=0, usd="0", latency_ms=0)


def counters(s, app):
    return s["usage"].setdefault(
        "integration:" + app, dict(total=blank(), by_target={}, days={}, last=None)
    )


def valid(record):
    return record and not record["revoked"] and datetime.fromisoformat(record["expires"]) > now()


def public_key(item):
    return {k: v for k, v in item.items() if k != "digest"} | {"active": bool(valid(item))}


def visible_entry(entry):
    return {k: v for k, v in entry.items() if k != "keys"} | {
        "keys": [public_key(k) for k in entry["keys"].values()]
    }


def allowed_ids(entry, rows):
    groups = set(entry["groups"])
    return set(entry["targets"]) | {t["target_id"] for t in rows if groups.intersection(t["groups"])}


def entry_for(s, app):
    a = s["profile"].get("integrations", {}).get(app)
    require(a, "UNKNOWN_INTEGRATION")
    return a


def authenticate(s, binding):
    app, kid, digest = binding
    entry = s["profile"].get("integrations", {}).get(app)
    item = entry["keys"].get(kid) if entry else None
    require(valid(item) and hmac.compare_digest(item["digest"], digest), "UNAUTHENTICATED", 3)
    require(entry["enabled"], "INTEGRATION_PAUSED", 3)
    return entry


class Integrations:
    _binding = None

    def integrations(self):
        self._allow()
        with self.store.tx() as s:
            directory = s["profile"].get("integrations", {})
            rows = self._targets(s) if directory else []
            result = []
            for aid, entry in directory.items():
                item = visible_entry(entry)
                allowed = allowed_ids(entry, rows)
                item["effective"] = [
                    dict(
                        target_id=t["target_id"],
                        model=t["display_name"],
                        channel=a["channel"],
                        operation=a["operation"],
                        default=a["default"],
                    )
                    for t in rows
                    if t["target_id"] in allowed
                    for a in t["activations"]
                    if a["app"] == aid and a["channel"] in entry["channels"] and a["effective"]
                ]
                usage = copy.deepcopy(
                    s["usage"].get(
                        "integration:" + aid, dict(total=blank(), by_target={}, days={}, last=None)
                    )
                )
                usage["today"] = usage["days"].get(utc()[:10], blank())
                item["stats"] = usage
                result.append(item)
            return result

    def register_integration(self, data, *, edit=False):
        self._allow()
        spec = parse(Application, data)
        require(
            spec.name.strip() and spec.name.isprintable() and (spec.targets or spec.groups),
            "SELECT_ACCESS",
        )
        with self.store.tx() as s:
            apps = s["profile"].setdefault("integrations", {})
            old = apps.get(spec.id)
            require(bool(old) == edit, "UNKNOWN_INTEGRATION" if edit else "DUPLICATE_INTEGRATION")
            rows, groups = self._inventory(s)
            require(set(spec.targets) <= {r["target_id"] for r in rows}, "UNKNOWN_TARGET")
            require(
                set(spec.groups) <= {g["id"] for g in groups if g["category"] != "personal"},
                "UNKNOWN_GROUP",
            )
            record = spec.model_dump(mode="json")
            for field in ("channels", "groups", "targets"):
                record[field] = list(dict.fromkeys(record[field]))
            record.update(
                keys=old["keys"] if old else {},
                created=old["created"] if old else utc(),
                updated=utc(),
            )
            apps[spec.id] = record
            self._audit(s, "integration.update" if edit else "integration.create", spec.id)
            return visible_entry(record)

    def integration_state(self, app, enabled):
        self._allow()
        require(type(enabled) is bool)
        with self.store.tx() as s:
            a = entry_for(s, app)
            a.update(enabled=enabled, updated=utc())
            self._audit(s, "integration.enable" if enabled else "integration.pause", app)
            return visible_entry(a)

    def issue_key(self, app, label, days=90, replace=None):
        self._allow()
        spec = parse(KeyRequest, dict(label=label, days=days, replace=replace))
        require(spec.label.isprintable() and spec.label.strip())
        with self.store.tx() as s:
            a = entry_for(s, app)
            if replace:
                require(replace in a["keys"] and not a["keys"][replace]["revoked"], "UNKNOWN_APP_KEY")
                a["keys"][replace]["revoked"] = utc()
                self._audit(s, "integration.revoke", app, replace)
            require(sum(bool(valid(k)) for k in a["keys"].values()) < 20, "KEY_LIMIT", 5)
            kid = uid("key")
            secret = "uai_" + kid + "." + secrets.token_urlsafe(36)
            item = dict(
                id=kid,
                label=spec.label,
                created=utc(),
                expires=(now() + timedelta(days=days)).isoformat(),
                revoked=None,
                digest=hashlib.sha256(secret.encode()).hexdigest(),
                last_used=None,
            )
            a["keys"][kid] = item
            self._audit(s, "integration.issue", app, kid)
            return {"key": public_key(item), "api_key": secret}

    def revoke_key(self, app, kid):
        self._allow()
        with self.store.tx() as s:
            a = entry_for(s, app)
            require(kid in a["keys"], "UNKNOWN_APP_KEY")
            a["keys"][kid]["revoked"] = utc()
            self._audit(s, "integration.revoke", app, kid)
            return public_key(a["keys"][kid])

    def application_client(self, secret):
        self._allow()
        require(
            isinstance(secret, str) and secret.startswith("uai_key_") and len(secret) < 128,
            "UNAUTHENTICATED",
            3,
        )
        kid = secret.partition(".")[0][4:]
        with self.store.tx() as s:
            app = next(
                (a["id"] for a in s["profile"].get("integrations", {}).values() if kid in a["keys"]),
                None,
            )
            binding = (app, kid, hashlib.sha256(secret.encode()).hexdigest())
            entry = authenticate(s, binding)
            client = copy.copy(self)
            client._binding = binding
            client.identity = Identity(
                actor=kid, roles={"runtime"}, apps={app}, channels=set(entry["channels"])
            )
            return client

    def _restriction(self, s, app, channel):
        if not self._binding:
            return None
        entry = authenticate(s, self._binding)
        require(entry["id"] == app and channel in entry["channels"], "FORBIDDEN", 3)
        return allowed_ids(entry, self._targets(s) if entry["groups"] else [])

    def _reserve_application(self, s, app, target, price, stamp):
        if not self._binding:
            return
        entry = authenticate(s, self._binding)
        stats = counters(s, app)
        day = stats["days"].setdefault(stamp[:10], blank())
        require(
            day["requests"] < entry["daily_requests"]
            and Decimal(day["usd"]) + price <= Decimal(entry["daily_usd"]),
            "APP_DAILY_LIMIT",
            5,
        )
        minute = stats.get("minute", {})
        if minute.get("time") != stamp[:16]:
            minute = stats["minute"] = dict(time=stamp[:16], n=0)
        require(minute["n"] < entry["rpm"], "APP_RATE_LIMIT", 5)
        minute["n"] += 1
        for row in (day, stats["total"], stats["by_target"].setdefault(target, blank())):
            row["requests"] += 1
            row["usd"] = str(Decimal(row["usd"]) + price)
        stats["last"] = stamp
        entry["keys"][self._binding[1]]["last_used"] = stamp
        for old in sorted(stats["days"])[:-31]:
            del stats["days"][old]

    def _finish_application(self, app, target, stamp, ok, ms):
        if not self._binding:
            return
        with self.store.tx() as s:
            stats = counters(s, app)
            for row in (stats["total"], stats["days"].get(stamp[:10]), stats["by_target"][target]):
                if row is not None:
                    row["succeeded" if ok else "failed"] += 1
                    row["latency_ms"] += ms

    def runtime_price(self, data):
        self._allow()
        spec = parse(RuntimePrice, data)
        with self.store.tx() as s:
            c = self._connection(s, spec.connection)
            policy = s["profile"]["policy"]
            require(spec.operation in c["definition"]["probes"], "unsupported")
            require(
                spec.estimate_usd > 0 or c["definition"]["hosting"] != "remote", "INVALID_ESTIMATE"
            )
            policy["prices"].setdefault(c["name"], {})[spec.operation] = str(spec.estimate_usd)
            policy["runtime_budget_usd"] = str(spec.runtime_budget_usd)
            policy["max_tokens"] = spec.max_tokens
            self._audit(s, "integration.cost", c["id"], spec.operation)
            return copy.deepcopy(policy)
