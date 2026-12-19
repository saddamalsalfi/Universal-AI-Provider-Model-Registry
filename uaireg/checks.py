"""Frozen, restartable, serial check scheduler with durable pre-dispatch reservations."""

import hashlib
import time
from collections import Counter
from datetime import datetime, timedelta
from decimal import ROUND_CEILING, Decimal

from filelock import FileLock, Timeout

from .adapters import TRANSIENT, normalize
from .storage import check_path, dumps
from .types import Check, Error, Limits, now, parse, require, uid, utc

GOOD = {"reachable", "usable"}
BLOCK_COST = {"budget_exceeded", "price_unknown", "request_limit", "media_limit"}


def cost(policy, c, op):
    if c["provider"] == "mock":
        return Decimal(0)
    amount = policy["prices"].get(c["name"], {}).get(op)
    return None if amount is None else Decimal(amount)


def plan_id(policy, mode, row, limits):
    # Change of account, credential version, operation, owner limits or model invalidates consent.
    binding = [
        policy,
        mode,
        {k: v for k, v in row.items() if k != "usd"},
        {k: v for k, v in limits.items() if k != "budget_usd"},
    ]
    return hashlib.sha256(dumps(binding).encode()).hexdigest()


def suggestion(target, operation, tokens):
    """Public rates only prefill the owner's estimate. Never fund or authorize a request."""
    rates = target.get("price") or {}
    if (
        operation != "chat"
        or target["operation"] != "chat"
        or target["outputs"] != ["text"]
        or target.get("price_unit") != "per_million_tokens"
        or not all(
            isinstance(rates.get(k), (float, int)) and rates[k] > 0 for k in ("input", "output")
        )
    ):
        return None
    amount = (64 * Decimal(str(rates["input"])) + tokens * Decimal(str(rates["output"]))) / 1_000_000
    if not 0 < amount <= 10000:
        return None
    return format(amount.quantize(Decimal("0.000001"), rounding=ROUND_CEILING), "f")


def tighter(request, policy):
    limits = {}
    for key in Limits.model_fields:
        if key == "budget_usd":
            limits[key] = str(min(request.budget_usd, Decimal(policy[key])))
        else:
            limits[key] = min(getattr(request, key), policy[key])
    return limits


def summarize(run):
    last = {}
    for item in run["results"]:
        last[item["target_id"]] = item
    counts = Counter()
    for row in run["plan"]:
        record = last.get(row["target_id"], {})
        status = record.get("status")
        if record.get("stale"):
            counts["skipped"] += 1
        elif status is None or (
            run["input"]["mode"] == "both"
            and record.get("stage") == "connect"
            and run["state"] != "completed"
        ):
            counts["cancelled" if run["state"] == "cancelled" else "pending"] += 1
        elif status in GOOD:
            counts["success"] += 1
        elif status in ("skipped", "pending", "cancelled"):
            counts[status] += 1
        else:
            counts["failed"] += 1
    run["summary"] = {
        "targeted": len(run["plan"]),
        **{k: counts[k] for k in ("success", "failed", "skipped", "pending", "cancelled")},
    }
    return run


class Checks:
    def _status(self, s, tid, op):
        return s["current_status"].get(
            tid + ":" + op, {"status": "not_checked", "reason": "not_checked"}
        )

    def _current(self, s, record):
        if not record.get("expires"):
            return False
        c = s["connections"][record["connection_id"]]
        until = min(
            datetime.fromisoformat(record["expires"]),
            datetime.fromisoformat(record["ended"])
            + timedelta(seconds=s["profile"]["policy"]["ttl"]),
        )
        return (
            now() < until
            and c["state"] == "active"
            and (record["version"], record["config"]) == (c["version"], c["config"])
        )

    def _publish(self, s, event):
        if event["status"] in ("skipped", "cancelled") or event.get("stale"):
            return
        op = "connect" if event["stage"] == "connect" else event["operation"]
        old = self._status(s, event["target_id"], op)
        if old.get("sequence", -1) > event["sequence"]:
            return
        stamp = event["ended"] if event["status"] in GOOD else old.get("last_success")
        s["current_status"][event["target_id"] + ":" + op] = event | {"last_success": stamp}
        if event["status"] == "usable":
            target = s["targets"][event["target_id"]]
            if target["operation"] == "unknown":
                target["operation"] = op
            target["capabilities"][op] = "supported"
            current = self._status(s, event["target_id"], "connect")
            if current["status"] != "reachable" or not self._current(s, current):
                self._publish(
                    s,
                    event
                    | dict(
                        stage="connect", evidence="inference", status="reachable", reason="inference"
                    ),
                )

    def runs(self):
        self._allow("operator", "audit")
        with self.store.tx() as s:
            return sorted(
                [
                    {
                        k: r[k]
                        for k in (
                            "id",
                            "state",
                            "summary",
                            "started",
                            "ended",
                            "actor",
                            "reserved_usd",
                            "requests",
                        )
                    }
                    for r in s["check_runs"].values()
                ],
                key=lambda r: r["started"],
                reverse=True,
            )

    def _get_run(self, s, rid):
        require(rid in s["check_runs"], "UNKNOWN_RUN")
        return s["check_runs"][rid]

    def run(self, rid):
        self._allow("operator", "audit")
        with self.store.tx() as s:
            return self._get_run(s, rid)

    def cancel(self, rid):
        self._allow("operator")
        with self.store.tx() as s:
            r = self._get_run(s, rid)
            if r["state"] in ("queued", "running"):
                r.update(state="cancelled", ended=utc())
                self._audit(s, "check.cancel", rid)
            return summarize(r)

    def retry(self, rid, limits=None):
        self._allow("operator")
        r = self.run(rid)
        require(r["state"] == "completed", "RUN_BUSY")
        require(not r["input"].get("approval"), "NEW_APPROVAL_REQUIRED", 3)
        last = {x["target_id"]: x for x in r["results"]}
        ids = [
            tid
            for tid, x in last.items()
            if x["status"] not in GOOD | {"pending"} and x["reason"] != "ambiguous"
        ]
        require(ids, "EMPTY_SCOPE")
        return self.check(
            **(
                r["input"]
                | dict(scope={"type": "selected", "target_ids": ids}, limits=limits or r["limits"])
            )
        )

    def check(
        self,
        *,
        mode,
        scope,
        operation="auto",
        limits=None,
        dry_run=False,
        idempotency=None,
        defer=False,
        approval=None,
    ):
        self._allow("operator")
        spec = parse(
            Check,
            dict(
                mode=mode,
                scope=scope,
                operation=operation,
                limits=limits or {},
                dry_run=dry_run,
                approval=approval,
            ),
        )
        inp = spec.model_dump(mode="json")
        if inp["scope"].get("expected") is None:
            inp["scope"].pop("expected", None)
        approval = spec.approval
        if approval:
            self._allow()
            require(not dry_run and mode != "connect" and idempotency, "INVALID_APPROVAL")
        else:
            inp.pop("approval")
        with self.store.tx() as s:
            if idempotency is not None:
                require(isinstance(idempotency, str) and 0 < len(idempotency) < 256)
                key = hashlib.sha256(dumps([self.identity.actor, idempotency]).encode()).hexdigest()
                if key in s["requests"]:
                    prior = self._get_run(s, s["requests"][key])
                    require(inp == prior["input"], "IDEMPOTENCY_CONFLICT")
                    return prior
            ids = self._scope(s, spec.scope)
            policy = s["profile"]["policy"]
            limits = tighter(spec.limits, policy)
            plan = []
            total = Decimal(0)
            unknown = 0
            for tid in ids:
                t = s["targets"][tid]
                c = s["connections"][t["connection_id"]]
                op = t["operation"] if operation == "auto" else operation
                price = Decimal(0) if mode == "connect" else cost(policy, c, op)
                if price is None:
                    unknown += 1
                else:
                    total += price
                plan.append(
                    dict(
                        target_id=tid,
                        connection_id=c["id"],
                        connection=c["name"],
                        model=t["model"],
                        version=c["version"],
                        config=c["config"],
                        operation=op,
                        usd=None if price is None else str(price),
                    )
                )
            offer = None
            ceiling = Decimal(policy["budget_usd"])
            if len(plan) == 1 and mode != "connect" and "owner" in self.identity.roles:
                row = plan[0]
                target = s["targets"][row["target_id"]]
                account = s["connections"][row["connection_id"]]
                op = row["operation"]
                if (
                    account["provider"] != "mock"
                    and account["state"] == "active"
                    and op in ("chat", "embeddings")
                    and op in account["definition"]["probes"]
                    and (unknown or (total > 0 and not ceiling))
                ):
                    offer = dict(
                        plan_id=plan_id(policy, mode, row, limits),
                        estimate_usd=suggestion(target, op, limits["max_tokens"])
                        if unknown
                        else format(total, "f"),
                        from_policy=not unknown,
                        max_tokens=limits["max_tokens"],
                    )
            if approval:
                require(offer and offer["plan_id"] == approval.plan_id, "PLAN_CONFLICT", 3)
                amount = approval.estimate_usd
                require(
                    amount == spec.limits.budget_usd and (unknown or amount == total),
                    "INVALID_APPROVAL",
                )
                require(not ceiling or amount <= ceiling, "budget_exceeded", 5)
                limits["budget_usd"] = plan[0]["usd"] = str(amount)
                total, unknown = amount, 0
            preview = dict(
                plan=plan,
                count=len(ids),
                limits=limits,
                known_usd=str(total),
                unknown_prices=unknown,
                concurrency_used=1,
            )
            if dry_run:
                blocked = None
                if len(plan) == 1 and mode != "connect":
                    current = plan[0]
                    account = s["connections"][current["connection_id"]]
                    if current["operation"] == "unknown":
                        blocked = "choose_operation"
                    elif account["provider"] != "mock":
                        if current["operation"] not in account["definition"]["probes"]:
                            blocked = "unsupported"
                        elif mode == "use":
                            reason = self._gate(
                                s, preview | {"input": inp, "reserved_usd": "0"}, current, "use"
                            )
                            if reason not in ("price_unknown", "budget_exceeded"):
                                blocked = reason
                return preview | {
                    "blocked_reason": blocked,
                    "dry_run": True,
                    "approval_offer": offer,
                    "policy_budget_usd": str(ceiling),
                    "owner": "owner" in self.identity.roles,
                }
            rid = uid("run")
            s["profile"]["sequence"] += 1
            r = preview | dict(
                id=rid,
                input=inp,
                state="queued",
                sequence=s["profile"]["sequence"],
                actor=self.identity.actor,
                started=utc(),
                ended=None,
                requests=0,
                reserved_usd="0",
                results=[],
                inflight=None,
                shared={},
            )
            s["check_runs"][rid] = summarize(r)
            if idempotency:
                s["requests"][key] = rid
            if approval:
                self._audit(s, "check.approve_once", rid, str(approval.estimate_usd))
            self._audit(s, "check.create", rid)
        return r if defer else self.resume(rid)

    def _gate(self, s, r, row, stage):
        c = s["connections"][row["connection_id"]]
        op = row["operation"]
        if c["state"] != "active":
            return "credential_blocked"
        if c["version"] != row["version"] or c["config"] != row["config"]:
            return "stale_connection"
        if (
            c.get("retry_at")
            and now() < datetime.fromisoformat(c["retry_at"])
            and c["provider"] != "mock"
        ):
            return "retry_after"
        if stage == "connect":
            return None
        if r["input"]["mode"] == "both":
            prior = next(
                (
                    x
                    for x in reversed(r["results"])
                    if x["target_id"] == row["target_id"] and x["stage"] == "connect"
                ),
                None,
            )
            if prior and prior["status"] == "skipped":
                return prior["reason"]
        if op == "unknown":
            return "choose_operation"
        if op in ("fine_tuning", "files", "search", "reasoning"):
            return "metadata_only"
        if op not in c["definition"]["probes"] and c["provider"] != "mock":
            return "unsupported"
        evidence = self._status(s, row["target_id"], "connect")
        if not self._current(s, evidence):
            return "connect_required"
        if evidence["status"] not in ("reachable", "provider_only", "metadata_denied", "unknown"):
            return "connection_failed"
        policy = s["profile"]["policy"]
        if (
            op in ("video", "audio", "image", "vision", "transcription")
            and c["provider"] != "mock"
            and not min(policy["max_media"], r["limits"]["max_media"])
        ):
            return "media_limit"
        ceiling = Decimal(policy["budget_usd"])
        price = cost(policy, c, op)
        if consent := r["input"].get("approval"):
            if (
                len(r["plan"]) != 1
                or consent["plan_id"] != plan_id(policy, r["input"]["mode"], row, r["limits"])
                or now() > datetime.fromisoformat(r["started"]) + timedelta(minutes=15)
            ):
                return "approval_expired"
            price = Decimal(consent["estimate_usd"])
            # The owner can authorize a single estimate when no standing budget exists.
            # A positive existing ceiling is always enforced. Runtime limits are untouched.
            ceiling = ceiling or price
        if price is None or row["usd"] is None:
            return "price_unknown"
        if price != Decimal(row["usd"]):
            return "price_changed"
        if price + Decimal(r["reserved_usd"]) > min(ceiling, Decimal(r["limits"]["budget_usd"])):
            return "budget_exceeded"
        return None

    def _record(
        self,
        s,
        r,
        row,
        stage,
        status,
        reason=None,
        reply=None,
        started=None,
        attempts=0,
        evidence=None,
    ):
        c = s["connections"][row["connection_id"]]
        stamp = now()
        stale = (
            c["version"] != row["version"] or c["config"] != row["config"] or c["state"] != "active"
        )
        code = reply.code if reply else None
        if reply and reply.retry_after and not stale:
            c["retry_at"] = (stamp + timedelta(seconds=reply.retry_after)).isoformat()
        if reply and reply.code == 0 and stage == "use":
            reason = "ambiguous"
        details = reply.body.get("error") if reply else None
        provider_code = details.get("code") if isinstance(details, dict) else None
        if provider_code not in (
            "insufficient_quota",
            "invalid_api_key",
            "redirect_blocked",
            "rate_limit_exceeded",
            "model_not_found",
            "authentication_error",
        ):
            provider_code = None
        start = started or stamp.isoformat()
        event = row | dict(
            stage=stage,
            status=status,
            reason=reason or status,
            stale=stale,
            run_id=r["id"],
            sequence=r["sequence"],
            evidence=evidence
            or ("none" if not attempts else "metadata" if stage == "connect" else "inference"),
            http=code,
            provider_code=provider_code,
            trace_id=uid("tr"),
            latency_ms=max(0, int((stamp - datetime.fromisoformat(start)).total_seconds() * 1000)),
            attempts=attempts,
            started=start,
            ended=stamp.isoformat(),
            expires=(stamp + timedelta(seconds=s["profile"]["policy"]["ttl"])).isoformat(),
            retry_after=reply.retry_after if reply else None,
        )
        r["results"].append(event)
        r["inflight"] = None
        if not stale and status in ("auth_failed", "invalid_credential"):
            self._reject(s, c)
        else:
            self._publish(s, event)
        summarize(r)

    def _step(self, rid, row, stage):
        self._allow("operator")
        started = utc()
        cid = row["connection_id"]
        status, reply = "unknown", None
        for attempt in (1, 2):
            with self.store.tx() as s:
                r = self._get_run(s, rid)
                if r["state"] != "running":
                    return False
                c = s["connections"][cid]
                gate = self._gate(s, r, row, stage)
                if gate:
                    special = {"choose_operation": "unknown", "unsupported": "unsupported"}
                    self._record(s, r, row, stage, special.get(gate, "skipped"), gate)
                    return True
                shared = stage == "connect" and c["definition"]["connect"] == "provider_only"
                if shared and cid in r["shared"]:
                    self._record(s, r, row, stage, r["shared"][cid], evidence="shared_provider")
                    return True
                policy = s["profile"]["policy"]
                if r["requests"] >= min(r["limits"]["max_requests"], policy["max_requests"]):
                    if attempt > 1:
                        self._record(
                            s, r, row, stage, status, reply=reply, started=started, attempts=1
                        )
                    else:
                        self._record(s, r, row, stage, "skipped", "request_limit")
                    return True
                try:
                    client = self._client(s, c, min(r["limits"]["timeout"], policy["timeout"]))
                except Error as e:
                    self._record(s, r, row, stage, "skipped", e.code)
                    return True
                r["requests"] += 1
                r["inflight"] = {"row": row, "stage": stage, "started": started}
                if stage == "use":
                    r["reserved_usd"] = str(Decimal(r["reserved_usd"]) + Decimal(row["usd"]))
                tokens = min(policy["max_tokens"], r["limits"]["max_tokens"])
            try:
                if stage == "connect":
                    reply, status = client.connect(row["model"])
                else:
                    reply = client.invoke(row["model"], row["operation"], "OK", tokens)
                    status, _ = normalize(reply, client.kind, row["operation"])
            except Error as exc:
                with self.store.tx() as s:
                    self._record(s, self._get_run(s, rid), row, stage, "skipped", exc.code)
                return True
            if (
                stage == "connect"
                and status in TRANSIENT
                and attempt == 1
                and reply.retry_after in (None, 0, 1)
            ):
                time.sleep(reply.retry_after or 0.15)
                continue
            with self.store.tx() as s:
                r = self._get_run(s, rid)
                if shared:
                    r["shared"][cid] = status
                self._record(
                    s,
                    r,
                    row,
                    stage,
                    status,
                    reply=reply,
                    started=started,
                    attempts=attempt,
                    evidence="provider" if shared else None,
                )
            return True

    def resume(self, rid):
        self._allow("operator")
        r = self.run(rid)
        if r["input"].get("approval"):
            self._allow()
            require(r["actor"] == self.identity.actor, "FORBIDDEN", 3)
        path = self.store.root / (r["id"] + ".lock")
        check_path(path)
        try:
            with FileLock(str(path), timeout=0, mode=0o600):
                with self.store.tx() as s:
                    r = self._get_run(s, rid)
                    if r["state"] == "completed":
                        return r
                    if pending := r.get("inflight"):
                        self._record(
                            s, r, **pending, status="unknown", reason="ambiguous", attempts=1
                        )
                    r.update(state="running", ended=None)
                    completed = {(x["stage"], x["target_id"]) for x in r["results"]}
                    self._audit(s, "check.resume", rid)
                stages = ["connect", "use"] if r["input"]["mode"] == "both" else [r["input"]["mode"]]
                for stage in stages:
                    for row in r["plan"]:
                        if (stage, row["target_id"]) in completed:
                            continue
                        account = self.store.root / (row["connection_id"] + ".lock")
                        check_path(account)
                        with FileLock(str(account), timeout=65, mode=0o600):
                            if not self._step(rid, row, stage):
                                return self.run(rid)
                with self.store.tx() as s:
                    r = self._get_run(s, rid)
                    if r["state"] == "running":
                        r.update(state="completed", ended=utc())
                    self._audit(s, "check.finish", rid, r["state"])
                    return summarize(r)
        except Timeout:
            return self.run(rid)
        except KeyboardInterrupt:
            self.cancel(rid)
            raise
