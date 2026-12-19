"""The only public management facade. The server binds identities, never request bodies."""

from __future__ import annotations

import copy
import time
from pathlib import Path

from .adapters import Adapter, classify
from .backup import Snapshots
from .catalog import Catalog
from .checks import Checks
from .groups import SmartGroups
from .integrations import Integrations
from .registry import configured, definition, providers, signed_overlay
from .runtime import Runtime
from .storage import Store, data_home
from .types import (
    Error,
    Identity,
    Name,
    Operation,
    Policy,
    Scope,
    parse,
    public_connection,
    require,
    uid,
    utc,
    validate_model,
)
from .vault import Vault


class Registry(Catalog, Checks, Runtime, SmartGroups, Integrations, Snapshots):
    def __init__(
        self,
        folder=None,
        *,
        profile="campus",
        workspace="local",
        storage="sqlite",
        language="en",
        master=None,
        identity=None,
        allowed_endpoints=(),
        trust=None,
        adapter=Adapter,
    ):
        self.identity = identity or Identity(roles={"owner"})
        self.allowed = frozenset(allowed_endpoints)
        self.trust = trust
        self.adapter = adapter
        self.workspace = parse(Name, workspace)
        self.profile = parse(Name, profile)
        self.language = language
        self.store = Store(
            folder
            or (
                data_home() / "profiles" / profile
                if workspace == "local"
                else data_home() / "workspaces" / workspace / profile
            ),
            storage,
            self.workspace,
            self.profile,
            language,
        )
        self._vault = Vault(workspace, profile, master)

    def _allow(self, *roles, app=None, channel=None):
        who = self.identity
        if "owner" in who.roles:
            return
        require(
            who.roles.intersection(roles)
            and (app is None or app in who.apps)
            and (channel is None or channel in who.channels),
            "FORBIDDEN",
            3,
        )

    def _audit(self, s, action, resource, reason="approved"):
        event = uid("event")
        s["audit_events"][event] = dict(
            id=event,
            actor=self.identity.actor,
            action=action,
            resource=resource,
            reason=reason,
            at=utc(),
        )

    def audit(self):
        self._allow("audit")
        with self.store.tx() as s:
            return sorted(s["audit_events"].values(), key=lambda x: x["at"])

    def policy(self, **changes):
        self._allow(*(() if changes else ("operator", "admin", "audit")))
        with self.store.tx() as s:
            p = s["profile"]
            if changes:
                p["policy"] = parse(Policy, p["policy"] | changes).model_dump(mode="json")
                self._audit(s, "policy", self.profile)
            return p["policy"]

    def providers(self, provider=None):
        self._allow("credentials", "operator", "admin", "audit")
        with self.store.tx() as s:
            rows = self._definitions(s)
            if provider is None:
                return copy.deepcopy(list(rows.values()))
            require(provider in rows, "UNKNOWN_PROVIDER")
            return copy.deepcopy(rows[provider])

    def update(self, raw=None, signature=None, rollback=False):
        self._allow()
        with self.store.tx() as s:
            meta = s["profile"]
            if rollback:
                require("previous_registry" in meta, "NO_PREVIOUS_REGISTRY")
                s["providers"] = meta.pop("previous_registry")
            else:
                version, overlay = signed_overlay(
                    raw, signature, self.trust, meta["registry_version"]
                )
                require(
                    not (set(overlay) & set(meta.get("approved_providers", {}))), "DUPLICATE_PROVIDER"
                )
                meta["previous_registry"] = s["providers"]
                s["providers"] = overlay
                meta["registry_version"] = version
            self._audit(s, "registry.rollback" if rollback else "registry.update", self.profile)
            return {"providers": len(providers(s)), "high_water": meta["registry_version"]}

    @staticmethod
    def _connection(s, name, active=True):
        c = next(
            (
                c
                for c in s["connections"].values()
                if name in (c["name"], c["id"]) and c["state"] != "deleted"
            ),
            None,
        )
        require(c, "UNKNOWN_CONNECTION")
        if active:
            require(c["state"] == "active", "CONNECTION_DISABLED", 3)
        return c

    def connections(self):
        self._allow("credentials", "operator", "admin", "audit")
        with self.store.tx() as s:
            return [
                public_connection(c) for c in s["connections"].values() if c["state"] != "deleted"
            ]

    def add(self, name, provider, key=None, *, secret_ref=None, options=None, expected_endpoint=None):
        self._allow("credentials")
        parse(Name, name)
        with self.store.tx() as s:
            require(
                not any(name in (v["name"], v["id"]) for v in s["connections"].values()),
                "DUPLICATE_CONNECTION",
            )
            p = providers(s).get(provider)
            require(p, "UNKNOWN_PROVIDER")
            endpoint = configured(p, options, self.allowed)
            require(
                expected_endpoint is None or expected_endpoint == endpoint, "ENDPOINT_CONFLICT", 3
            )
            cid = uid("c")
            has_key = bool(p["auth"]["fields"])
            c = dict(
                id=cid,
                name=name,
                provider=provider,
                definition=p,
                version=1,
                config=1,
                state="active",
                has_key=has_key,
                created=utc(),
                updated=utc(),
                endpoint=endpoint,
                options=options or {},
            )
            if has_key:
                s["credentials"][cid] = self._vault.seal(c, key, secret_ref)
            else:
                require(not key and not secret_ref, "KEY_NOT_ALLOWED")
            s["connections"][cid] = c
            self._audit(s, "connection.add", cid)
            return public_connection(c)

    def _invalidate(self, s, c):
        tids = {tid for tid, t in s["targets"].items() if t["connection_id"] == c["id"]}
        for table in ("current_status", "activations"):
            for k, row in list(s[table].items()):
                if row["target_id"] in tids:
                    del s[table][k]
        s["profile"]["revision"] += 1

    def rebind_endpoint(self, name, endpoint, version, key):
        """Adopt the approved URL on one account, with a newly supplied credential only."""
        self._allow()
        require(type(version) is int and version > 0)
        with self.store.tx() as s:
            c = self._connection(s, name, False)
            definition = s["profile"].get("approved_providers", {}).get(c["provider"])
            require(
                definition
                and definition["source"] == "owner-confirmed"
                and definition["adapter"] == "compatible",
                "ENDPOINT_LOCKED",
                3,
            )
            require(
                version == c["version"]
                and endpoint == definition["endpoint"]
                and endpoint != c["endpoint"],
                "ENDPOINT_CONFLICT",
                3,
            )
            original = c["endpoint"]
            c.update(
                endpoint=endpoint,
                definition=copy.deepcopy(definition),
                options={},
                config=c["config"] + 1,
                version=c["version"] + 1,
                state="active",
                has_key=True,
                updated=utc(),
            )
            s["credentials"][c["id"]] = self._vault.seal(c, key)
            c.pop("retry_at", None)
            s["profile"]["policy"]["prices"].pop(c["name"], None)
            self._invalidate(s, c)
            self._audit(s, "connection.rebind", c["id"], original + " -> " + endpoint)
            return public_connection(c)

    def rotate(self, name, key=None, *, secret_ref=None, options=None, expected_endpoint=None):
        self._allow("credentials")
        with self.store.tx() as s:
            c = self._connection(s, name, False)
            require(
                expected_endpoint is None or expected_endpoint == c["endpoint"],
                "ENDPOINT_CONFLICT",
                3,
            )
            c.update(version=c["version"] + 1, state="active", updated=utc())
            if options is not None:
                c.update(
                    config=c["config"] + 1,
                    options=options,
                    endpoint=configured(c["definition"], options, self.allowed),
                )
            c["has_key"] = bool(c["definition"]["auth"]["fields"])
            if c["has_key"]:
                s["credentials"][c["id"]] = self._vault.seal(c, key, secret_ref)
            else:
                require(not key and not secret_ref, "KEY_NOT_ALLOWED")
            self._invalidate(s, c)
            self._audit(s, "connection.rotate", c["id"])
            return public_connection(c)

    def disable(self, name, delete=False):
        self._allow("credentials")
        with self.store.tx() as s:
            c = self._connection(s, name, False)
            c.update(
                state="deleted" if delete else "disabled", version=c["version"] + 1, updated=utc()
            )
            if delete:
                c["has_key"] = False
                s["credentials"].pop(c["id"], None)
            self._invalidate(s, c)
            self._audit(s, "connection." + c["state"], c["id"], "local_only")
            return {"id": c["id"], "state": c["state"], "remote_revoked": False}

    def _client(self, s, c, timeout=15):
        require(c["state"] == "active", "CONNECTION_DISABLED", 3)
        require(
            c["endpoint"] == configured(c["definition"], c["options"], self.allowed),
            "UNTRUSTED_DESTINATION",
            3,
        )
        return self.adapter(c, self._vault.read(s, c), timeout)

    def test(self, name):
        self._allow("credentials", "operator")
        with self.store.tx() as s:
            c = self._connection(s, name)
            client = self._client(s, c)
        reply, _, _ = client.page()
        status = classify(reply, True) or "provider_only"
        with self.store.tx() as s:
            current = self._connection(s, name)
            require(current["version"] == c["version"], "STALE_CONNECTION", 3)
            if status == "auth_failed":
                self._reject(s, current)
            self._audit(s, "connection.test", c["id"], status)
        return {"id": c["id"], "status": status, "http": reply.code}

    def _merge(self, s, c, rows, source):
        current = {t["model"]: t for t in s["targets"].values() if t["connection_id"] == c["id"]}
        ids = []
        facts = (
            self._snapshot()["providers"].get(c["provider"], {}).get("models", {})
            if c["provider"] != "mock"
            else {}
        )
        for model, op, info in rows:
            validate_model(model)
            if model in current:
                t = current[model]
                if source != "catalog":
                    t.update(last_seen=utc(), review=False)
                if source == "discovery":
                    t["source"] = "discovery"
                if (
                    source != "catalog"
                    and op != "unknown"
                    and (source == "manual" or t["operation"] == "unknown")
                ):
                    t["operation"] = op
                    if source != "manual":
                        t["capabilities"][op] = "supported"
            else:
                tid = uid("t")
                t = definition(model, op, source, info) | dict(
                    target_id=tid,
                    connection_id=c["id"],
                    connection=c["name"],
                    provider=c["provider"],
                    order=len(s["targets"]),
                )
                if source in ("manual", "catalog") and op != "unknown":
                    t["capabilities"][op] = "unknown"
                s["targets"][tid] = current[model] = t
            self._enrich(t, facts.get(model), info)
            ids.append(t["target_id"])
        return list(dict.fromkeys(ids))

    def manual(self, name, model, operation):
        self._allow("operator")
        parse(Operation, operation)
        with self.store.tx() as s:
            c = self._connection(s, name)
            ids = self._merge(s, c, [(model, operation, {})], "manual")
            self._audit(s, "model.manual", ids[0])
            return {"target_id": ids[0]}

    def discover(self, name, *, then_check=None, operation="auto", limits=None, dry_run=False):
        self._allow("operator")
        if dry_run:
            rows = [
                t["target_id"]
                for t in self.targets()
                if name in (t["connection"], t["connection_id"])
            ]
            result = {"dry_run": True, "count_may_change": True, "target_ids": rows}
            if then_check and rows:
                result["run"] = self.check(
                    mode=then_check,
                    scope={"type": "selected", "target_ids": rows},
                    operation=operation,
                    limits=limits or {},
                    dry_run=True,
                )
            return result
        from .types import Check

        if then_check:
            parse(
                Check,
                dict(
                    mode=then_check, scope={"type": "all"}, operation=operation, limits=limits or {}
                ),
            )
        cursor = None
        seen = set()
        rows = []
        reason = None
        start = time.monotonic()
        version = None
        for _ in range(100):
            with self.store.tx() as s:
                c = self._connection(s, name)
                if version is None:
                    version = c["version"]
                require(c["version"] == version, "STALE_CONNECTION", 3)
                client = self._client(s, c)
            try:
                reply, page, cursor = client.page(cursor)
                reason = classify(reply, True)
            except Error as e:
                if e.code not in ("BAD_METADATA", "INVALID_INPUT", "PAGE_INCOMPLETE"):
                    raise
                reason = "invalid_metadata"
            if reason:
                break
            if len(rows) + len(page) > 5000 or time.monotonic() - start > 60 or cursor in seen:
                reason = "page_limit_or_loop"
                break
            rows.extend(page)
            if not cursor:
                break
            seen.add(cursor)
        else:
            reason = "page_limit"
        with self.store.tx() as s:
            c = self._connection(s, name)
            require(c["version"] == version, "STALE_CONNECTION", 3)
            ids = self._merge(s, c, rows, "discovery")
            if not reason:
                for t in s["targets"].values():
                    if (
                        t["connection_id"] == c["id"]
                        and t["source"] == "discovery"
                        and t["target_id"] not in ids
                    ):
                        t["review"] = True
            if reason == "auth_failed":
                self._reject(s, c)
            self._audit(s, "discover", c["id"], reason or "complete")
        result = {"target_ids": ids, "complete": reason is None, "reason": reason}
        if then_check and ids and not reason:
            result["run"] = self.check(
                mode=then_check,
                scope={"type": "selected", "target_ids": ids},
                operation=operation,
                limits=limits or {},
            )
        return result

    def _reject(self, s, c):
        c.update(state="auth_failed", version=c["version"] + 1, updated=utc())
        self._invalidate(s, c)
        self._audit(s, "credential.rejected", c["id"])

    def group(self, name, selected=None, filters=None, delete=False, edit=False):
        self._allow("operator")
        parse(Name, name)
        with self.store.tx() as s:
            groups = s["groups"]
            require(not name.startswith("auto.") or name in groups, "AUTOMATIC_GROUP", 3)
            if delete or edit:
                require(name in groups, "UNKNOWN_GROUP")
                if any(
                    name in app["groups"] for app in s["profile"].get("integrations", {}).values()
                ):
                    self._allow()  # Membership now affects the owner's access policy.
                    require(not delete, "GROUP_IN_USE", 3)
            else:
                require(name not in groups, "DUPLICATE_GROUP")
            if delete:
                del groups[name]
            else:
                require((selected is None) != (filters is None))
                if filters is not None:
                    require(
                        filters
                        and set(filters) <= {"provider", "operation", "connection", "status"}
                        and all(isinstance(v, str) for v in filters.values())
                    )
                if selected is not None:
                    require(
                        isinstance(selected, list) and all(i in s["targets"] for i in selected),
                        "UNKNOWN_TARGET",
                    )
                    selected = list(dict.fromkeys(selected))
                groups[name] = dict(id=name, selected=selected, filters=filters)
            self._audit(s, "group.delete" if delete else "group.save", name)
            return groups.get(name, {"deleted": name})

    def groups(self):
        self._allow("operator", "admin", "audit")
        with self.store.tx() as s:
            return self._inventory(s)[1]

    def _members(self, s, g):
        if g["selected"] is not None:
            return g["selected"]

        def matches(t):
            status = self._status(s, t["target_id"], t["operation"])["status"]
            return all((status if k == "status" else t[k]) == v for k, v in g["filters"].items())

        return [tid for tid, t in s["targets"].items() if matches(t)]

    def _scope(self, s, scope):
        q = parse(Scope, scope)
        if q.type == "all":
            ids = [
                t["target_id"]
                for t in sorted(s["targets"].values(), key=lambda t: t["order"])
                if s["connections"][t["connection_id"]]["state"] != "deleted"
            ]
        elif q.type == "group":
            if q.group_id in s["groups"]:
                ids = [
                    tid
                    for tid in self._members(s, s["groups"][q.group_id])
                    if s["connections"][s["targets"][tid]["connection_id"]]["state"] != "deleted"
                ]
            else:
                rows, directory = self._inventory(s)
                require(any(g["id"] == q.group_id for g in directory), "UNKNOWN_GROUP")
                ids = [row["target_id"] for row in rows if q.group_id in row["groups"]]
            if q.expected is not None:
                require(set(ids) == set(q.expected), "GROUP_CHANGED", 3)
        else:
            ids = q.target_ids if q.type == "selected" else [q.target_id]
        require(ids, "EMPTY_SCOPE")
        require(
            all(
                i in s["targets"]
                and s["connections"][s["targets"][i]["connection_id"]]["state"] != "deleted"
                for i in ids
            ),
            "UNKNOWN_TARGET",
        )
        return list(dict.fromkeys(ids))

    def select(self, scope):
        self._allow("operator", "admin", "audit")
        with self.store.tx() as s:
            return self._scope(s, scope)

    def export(self):
        self._allow("audit")
        with self.store.tx() as s:
            self._audit(s, "export", self.profile)
            return {
                "profile": {
                    k: s["profile"][k]
                    for k in ("workspace", "profile", "language", "policy", "revision")
                },
                "connections": [public_connection(c) for c in s["connections"].values()],
                "targets": self._targets(s),
                "groups": s["groups"],
            }

    def migrate(self, folder, storage):
        self._allow()
        with self.store.tx() as s:
            for c in s["connections"].values():
                if c["state"] == "active":
                    self._vault.read(s, c)
        dest = Store(Path(folder), storage, self.workspace, self.profile)
        return self.store.migrate(dest)
