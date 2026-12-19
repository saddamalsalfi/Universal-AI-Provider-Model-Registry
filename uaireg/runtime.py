"""Activation and invocation use the same decision at every read, save and dispatch."""

import time
from decimal import Decimal

from .adapters import normalize
from .checks import cost
from .types import Channel, Error, Name, Operation, Save, parse, require, uid, utc


class Runtime:
    def _reason(self, s, t, channel, operation):
        c = s["connections"][t["connection_id"]]
        if c["state"] != "active":
            return c["state"]
        if t["retired"] or t["review"]:
            return "review_required"
        if channel == "chat" and operation != "chat":
            return "incompatible_channel"
        if t["capabilities"].get(operation) == "unsupported":
            return "unsupported"
        use = self._status(s, t["target_id"], operation)
        if use["status"] != "usable":
            return use["reason"]
        if not self._current(s, use):
            return "expired"
        conn = self._status(s, t["target_id"], "connect")
        if (
            conn["status"] in ("auth_failed", "unreachable", "rate_limited", "quota_exhausted")
            and conn["sequence"] >= use["sequence"]
        ):
            return conn["status"]
        if c["has_key"]:
            try:
                self._vault.read(s, c)
            except Error as e:
                return e.code
        return None

    def _effective(self, s, a):
        reason = (
            self._reason(s, s["targets"][a["target_id"]], a["channel"], a["operation"])
            if a["enabled"]
            else "disabled"
        )
        return a | {"reason": reason, "effective": not reason}

    def _visible(self, a):
        return bool(self.identity.roles & {"owner", "audit"}) or (
            a["app"] in self.identity.apps and a["channel"] in self.identity.channels
        )

    def _targets(self, s):
        return self._inventory(s)[0]

    def _inventory(self, s):
        rows = []
        # Skips are attempts, not provider evidence. Include historical (0.2.0) skips
        # without replacing the last successful check or modifying the user's store.
        skips = {}
        for run in s["check_runs"].values():
            for event in run["results"]:
                if event["stage"] != "use" or event["status"] != "skipped" or event.get("stale"):
                    continue
                key = (event["target_id"], event["operation"])
                if key not in skips or event["sequence"] > skips[key]["sequence"]:
                    skips[key] = event
        by_target = {}
        for (tid, op), event in skips.items():
            conn = s["connections"].get(event["connection_id"])
            if (
                conn
                and (event["version"], event["config"]) == (conn["version"], conn["config"])
                and event["sequence"] > self._status(s, tid, op).get("sequence", -1)
            ):
                by_target.setdefault(tid, {})[op] = event
        operations = {}
        for event in s["current_status"].values():
            if event["stage"] == "use":
                operations.setdefault(event["target_id"], {})[event["operation"]] = event
        activations = {}
        for a in s["activations"].values():
            if self._visible(a):
                activations.setdefault(a["target_id"], []).append(self._effective(s, a))
        for tid, t in s["targets"].items():
            c = s["connections"][t["connection_id"]]
            if c["state"] == "deleted":
                continue
            op = t["operation"]
            use = self._status(s, tid, op)
            rows.append(
                t
                | dict(
                    connect=self._status(s, tid, "connect"),
                    use=use,
                    operations=operations.get(tid, {}),
                    last_skips=by_target.get(tid, {}),
                    blocked=self._reason(s, t, "system", op),
                    activations=activations.get(tid, []),
                )
            )
        rows.sort(key=lambda t: t["order"])
        return rows, self._group_directory(s, rows)

    def targets(self):
        self._allow("admin", "operator", "audit")
        with self.store.tx() as s:
            return self._targets(s)

    def activations(self):
        self._allow("admin", "audit")
        with self.store.tx() as s:
            rows, directory = self._inventory(s)
            return {"revision": s["profile"]["revision"], "targets": rows, "groups": directory}

    def save(self, changes, revision, dry_run=False):
        self._allow("admin")
        spec = parse(Save, dict(changes=changes, revision=revision, dry_run=dry_run))
        with self.store.tx() as s:
            p = s["profile"]
            require(revision == p["revision"], "REVISION_CONFLICT")
            rows = s["activations"].copy()
            updates = []
            seen = set()
            defaults = set()
            for change in spec.changes:
                for channel in ("system", "chat") if change.channel == "both" else (change.channel,):
                    app, op, tid = change.app, change.operation, change.target_id
                    self._allow("admin", app=app, channel=channel)
                    require(tid in s["targets"], "UNKNOWN_TARGET")
                    if change.enabled:
                        reason = self._reason(s, s["targets"][tid], channel, op)
                        require(not reason, "BLOCKED_" + str(reason), 3)
                    key = ":".join([app, channel, op, tid])
                    require(key not in seen, "DUPLICATE_CHANGE")
                    seen.add(key)
                    if change.default:
                        require(
                            change.enabled and (app, channel, op) not in defaults, "DUPLICATE_DEFAULT"
                        )
                        defaults.add((app, channel, op))
                        for k, a in list(rows.items()):
                            if (a["app"], a["channel"], a["operation"]) == (app, channel, op) and a[
                                "default"
                            ]:
                                rows[k] = a | {"default": False}
                    rows[key] = change.model_dump() | dict(channel=channel, updated=utc())
                    updates.append(self._effective(s, rows[key]))
            if not dry_run:
                s["activations"] = rows
                p["revision"] += 1
                for row in updates:
                    self._audit(
                        s,
                        "activation.save",
                        row["target_id"],
                        f"{row['app']}:{row['channel']}:{row['operation']}:{row['enabled']}:{row['default']}",
                    )
            return {"revision": p["revision"], "changes": updates, "dry_run": dry_run}

    def _active(self, s, app, channel, operation=None):
        allowed = self._restriction(s, app, channel)
        result = []
        for a in s["activations"].values():
            if allowed is not None and a["target_id"] not in allowed:
                continue
            if (
                a["app"] != app
                or a["channel"] != channel
                or (operation and a["operation"] != operation)
            ):
                continue
            if self._effective(s, a)["effective"]:
                t = s["targets"][a["target_id"]]
                result.append(
                    dict(
                        target_id=t["target_id"],
                        model=t["display_name"],
                        operation=a["operation"],
                        channel=channel,
                        default=a["default"],
                    )
                )
        return result

    def active(self, app, channel, operation=None):
        self._allow("runtime", "admin", app=parse(Name, app), channel=parse(Channel, channel))
        if operation:
            parse(Operation, operation)
        with self.store.tx() as s:
            return self._active(s, app, channel, operation)

    def invoke(
        self,
        app,
        channel,
        operation,
        text,
        target_id=None,
        *,
        messages=None,
        limit=None,
        temperature=None,
    ):
        self._allow("runtime", app=parse(Name, app), channel=parse(Channel, channel))
        parse(Operation, operation)
        require(isinstance(text, str) and 0 < len(text) <= 8192 and text.strip())
        with self.store.tx() as s:
            available = self._active(s, app, channel, operation)
            choice = next(
                (
                    x
                    for x in available
                    if (x["target_id"] == target_id if target_id is not None else x["default"])
                ),
                None,
            )
            require(choice, "NO_ACTIVE_MODEL", 3)
            tid = choice["target_id"]
            t = s["targets"][tid]
            c = s["connections"][t["connection_id"]]
            policy = s["profile"]["policy"]
            price = cost(policy, c, operation)
            require(price is not None, "COST_UNKNOWN", 5)
            stamp = utc()
            self._reserve_application(s, app, tid, price, stamp)
            bucket = stamp[:16]
            for resource in ("app:" + app, "connection:" + c["id"]):
                usage = s["usage"].get(resource, {})
                if usage.get("bucket") != bucket:
                    usage = {"bucket": bucket, "requests": 0, "usd": "0"}
                require(
                    usage["requests"] < policy["runtime_calls"]
                    and Decimal(usage["usd"]) + price <= Decimal(policy["runtime_budget_usd"]),
                    "RATE_OR_BUDGET_LIMIT",
                    5,
                )
                usage.update(requests=usage["requests"] + 1, usd=str(Decimal(usage["usd"]) + price))
                s["usage"][resource] = usage
            client = self._client(s, c, policy["timeout"])
            s["profile"]["sequence"] += 1
            seq = s["profile"]["sequence"]
            self._audit(s, "runtime.invoke", tid, app + ":" + channel)
        started = time.monotonic()
        status = "unknown"
        try:
            opts = {"messages": messages, "temperature": temperature} if messages is not None else {}
            reply = client.invoke(
                t["model"],
                operation,
                text,
                min(limit or policy["max_tokens"], policy["max_tokens"]),
                **opts,
            )
            status, output = normalize(reply, client.kind, operation)
        finally:
            self._finish_application(
                app, tid, stamp, status == "usable", round((time.monotonic() - started) * 1000)
            )
        if status != "usable":
            with self.store.tx() as s:
                current = s["connections"][c["id"]]
                if current["version"] == c["version"] and current["state"] == "active":
                    if status == "invalid_credential":
                        self._reject(s, current)
                    else:
                        previous = self._status(s, tid, operation)
                        if previous.get("sequence", -1) <= seq:
                            self._publish(
                                s,
                                previous
                                | dict(
                                    sequence=seq,
                                    status=status,
                                    reason=status,
                                    ended=utc(),
                                    evidence="runtime",
                                    http=reply.code,
                                ),
                            )
            raise Error("INVOCATION_FAILED", 4)
        return dict(target_id=tid, operation=operation, output=output, trace_id=uid("tr"))

    def stream(self, *args, **kwargs):
        result = self.invoke(*args, **kwargs)
        value = result.pop("output")
        if isinstance(value, str):
            for i in range(0, len(value), 64):
                yield {"delta": value[i : i + 64]}
        else:
            yield {"output": value}
        yield result | {"done": True}
