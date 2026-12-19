"""Optional, deliberate single-model live check with explicit operator-supplied prices."""

import os
import secrets
from decimal import Decimal
from tempfile import TemporaryDirectory

from uaireg import Registry
from uaireg.types import require


def main():
    require(os.environ.get("UAIREG_LIVE_APPROVAL") == "ONE_TEST_REQUEST", "APPROVAL_REQUIRED")
    limit = Decimal(os.environ["UAIREG_LIVE_USD"])
    price = Decimal(os.environ["UAIREG_LIVE_ESTIMATE"])
    require(0 < price <= limit <= Decimal("1.00"), "COST_LIMIT")
    with TemporaryDirectory() as d:
        r = Registry(d, master=secrets.token_bytes(32))
        provider = os.environ["UAIREG_LIVE_PROVIDER"]
        require(provider in ("openai", "gemini", "anthropic"))
        r.add("isolated", provider, secret_ref="UAIREG_SECRET_LIVE")
        tid = r.manual("isolated", os.environ["UAIREG_LIVE_MODEL"], "chat")["target_id"]
        r.policy(prices={"isolated": {"chat": str(price)}}, budget_usd=str(limit))
        run = r.check(
            mode="both",
            scope={"type": "model", "target_id": tid},
            limits={"budget_usd": str(limit), "max_requests": 2},
        )
        print([(x["stage"], x["status"]) for x in run["results"]])
        return 0 if run["results"][-1]["status"] == "usable" else 4


if __name__ == "__main__":
    raise SystemExit(main())
