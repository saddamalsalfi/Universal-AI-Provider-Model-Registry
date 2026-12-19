"""Resolve once, connect by validated numeric address, retain the TLS name. No redirects."""

import http.client
import ipaddress
import json
import socket
import ssl
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit

from .types import Error, require


@dataclass
class Reply:
    code: int
    body: dict
    retry_after: int | None = None


def request(method, url, headers, body, timeout, *, max_bytes=4_194_304):
    u = urlsplit(url)
    local = (u.scheme, u.hostname, u.port) in {
        ("http", "127.0.0.1", 11434),
        ("http", "127.0.0.1", 1234),
    }
    require(
        not (u.username or u.password or u.fragment)
        and (local or (u.scheme == "https" and u.port in (443, None))),
        "UNTRUSTED_DESTINATION",
        3,
    )
    if local:
        require(
            not any(k.lower() not in ("content-type", "accept") for k in headers),
            "UNTRUSTED_DESTINATION",
            3,
        )
    conn = None
    try:
        port = u.port or 443
        addresses = socket.getaddrinfo(u.hostname, port, type=socket.SOCK_STREAM)
        for addr in addresses:
            ip = ipaddress.ip_address(addr[4][0])
            require(
                local
                or (
                    ip.is_global
                    and not ip.is_multicast
                    and not ip.is_reserved
                    and not ip.is_link_local
                ),
                "UNTRUSTED_DESTINATION",
                3,
            )
        conn = (
            http.client.HTTPConnection(u.hostname, port, timeout=timeout)
            if local
            else http.client.HTTPSConnection(
                u.hostname, port, timeout=timeout, context=ssl.create_default_context()
            )
        )
        # http.client keeps the original hostname for Host, SNI and certificate checks.
        conn._create_connection = lambda *a, **k: socket.create_connection(
            (addresses[0][4][0], port), timeout
        )
        conn.request(
            method,
            u.path + ("?" + u.query if u.query else ""),
            body,
            headers | {"Content-Type": "application/json", "Accept": "application/json"},
        )
        res = conn.getresponse()
        if 300 <= res.status < 400:
            return Reply(res.status, {"error": {"code": "redirect_blocked"}})
        data = res.read(max_bytes + 1)
        if len(data) > max_bytes:
            return Reply(502, {})
        retry = res.getheader("Retry-After", "")
        if retry and not retry.isdecimal():
            try:
                retry = str(
                    max(
                        0,
                        min(
                            99999999,
                            int((parsedate_to_datetime(retry) - datetime.now(UTC)).total_seconds())
                            + 1,
                        ),
                    )
                )
            except (ValueError, OverflowError, TypeError):
                retry = ""
        try:
            obj = json.loads(data)
            if isinstance(obj, list):
                obj = {"data": obj}
        except (ValueError, RecursionError):
            obj = {}
        return Reply(
            res.status,
            obj if isinstance(obj, dict) else {},
            int(retry) if retry.isdecimal() and len(retry) <= 8 else None,
        )
    except (OSError, http.client.HTTPException, UnicodeError, ValueError):
        return Reply(0, {})
    finally:
        if conn:
            conn.close()


def authorization(provider, c, key, url, body, method):
    auth = provider["auth"]["type"]
    headers = {}
    if auth == "adc":
        try:
            import google.auth
            from google.auth.transport.requests import Request

            creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
            creds.refresh(Request())
            headers["Authorization"] = "Bearer " + creds.token
        except Exception:
            raise Error("CLOUD_IDENTITY_UNAVAILABLE", 3) from None
    elif auth == "aws":
        try:
            import boto3
            from botocore.auth import SigV4Auth
            from botocore.awsrequest import AWSRequest

            creds = boto3.Session().get_credentials().get_frozen_credentials()
            req = AWSRequest(
                method=method, url=url, data=body, headers={"Content-Type": "application/json"}
            )
            SigV4Auth(creds, "bedrock", c["options"]["region"]).add_auth(req)
            headers = dict(req.headers.items())
        except Exception:
            raise Error("CLOUD_IDENTITY_UNAVAILABLE", 3) from None
    elif auth == "bearer":
        headers["Authorization"] = "Bearer " + key
        if c["provider"] == "openai":
            for k, v in c["options"].items():
                headers["OpenAI-" + k.title()] = v
    elif auth != "none":
        headers[auth] = key
        if auth == "x-api-key":
            headers["anthropic-version"] = provider["api_version"]
    return headers
