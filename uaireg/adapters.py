"""Protocol adapters normalize replies, never store response bodies."""

import json
import math
from urllib.parse import quote, urlencode

from . import transport
from .transport import Reply
from .types import require, validate_model

DEMO = [
    ("demo-chat", "chat"),
    ("demo-embed", "embeddings"),
    ("demo-text", "chat"),
    ("demo-vision", "vision"),
]
TRANSIENT = {"unreachable", "temporary_error", "rate_limited"}


def classify(reply, connect=False):
    code = reply.code
    err = reply.body.get("error")
    if code == 200 and "error" not in reply.body:
        return None
    label = err.get("code") or err.get("type") if isinstance(err, dict) else None
    if label in ("insufficient_quota", "billing_hard_limit_reached", "quota_exhausted"):
        return "quota_exhausted"
    if label in ("invalid_api_key", "authentication_error", "API_KEY_INVALID") or code == 401:
        return "auth_failed" if connect else "invalid_credential"
    if code == 403:
        return "metadata_denied" if connect else "denied"
    if code == 404:
        return "unknown" if connect else "not_found"
    if code == 429:
        return "rate_limited"
    if code >= 500 or code in (0, 408):
        return "unreachable" if connect else "temporary_error"
    if code in (400, 422) and not connect:
        return "invalid_probe"
    return "unknown"


def clean_output(op, value, dimension=None):
    if op == "embeddings":
        return (
            isinstance(value, list)
            and 0 < len(value) <= 65536
            and (dimension is None or len(value) == dimension)
            and all(type(n) in (int, float) and abs(n) < 1e308 and math.isfinite(n) for n in value)
        )
    if op == "tools":
        return value == {"name": "noop", "arguments": {}}
    if op == "structured":
        return value == {"ok": True}
    if op == "stream":
        return (
            isinstance(value, dict)
            and value.get("done") is True
            and clean_output("chat", value.get("text"))
        )
    if op in ("image", "video", "audio"):
        return False
    return isinstance(value, str) and bool(value.strip()) and len(value) <= 1000000


def normalize(r, protocol, op):
    failure = classify(r)
    if failure:
        return failure, None
    b = r.body
    if b.get("status") in ("failed", "cancelled", "incomplete", "expired"):
        return "unknown", None
    if b.get("status") in ("pending", "queued", "in_progress") or b.get("done") is False:
        return "pending", None
    try:
        embed = op == "embeddings"
        if protocol == "mock":
            value = b["output"]
        elif protocol == "gemini":
            if embed:
                value = b["embedding"]["values"]
            else:
                candidate = b["candidates"][0]
                if not isinstance(candidate, dict):
                    return "invalid_probe", None
                parts = (
                    (candidate.get("content") or {}).get("parts", [])
                    if isinstance(candidate.get("content"), dict)
                    else []
                )
                value = "".join(
                    p["text"]
                    for p in parts
                    if isinstance(p, dict) and not p.get("thought") and isinstance(p.get("text"), str)
                )
                if not value.strip() and candidate.get("finishReason") == "MAX_TOKENS":
                    return "output_limit", None
        elif protocol == "anthropic":
            value = b["content"][0]["text"]
        elif protocol == "ollama":
            if not embed and b.get("done") is not True:
                return "unknown", None
            value = b["embeddings"][0] if embed else b["message"]["content"]
        elif protocol == "bedrock":
            value = b["output"]["message"]["content"][0]["text"]
        else:
            if not embed and "error" in b["choices"][0]:
                return "unknown", None
            value = b["data"][0]["embedding"] if embed else b["choices"][0]["message"]["content"]
        if clean_output(op, value):
            return "usable", value
    except (TypeError, IndexError, KeyError, ValueError, OverflowError):
        pass
    return "invalid_probe", None


class Adapter:
    def __init__(self, connection, key, timeout=15):
        self.c = connection
        self.p = connection["definition"]
        self.kind = self.p["adapter"]
        self.key = key
        self.timeout = timeout

    def send(self, path, payload=None, runtime=False):
        url = self.c["endpoint"] + path
        if self.kind == "bedrock" and runtime:
            url = url.replace("://bedrock.", "://bedrock-runtime.")
        body = json.dumps(payload, separators=(",", ":")).encode() if payload is not None else None
        method = "POST" if body else "GET"
        headers = transport.authorization(self.p, self.c, self.key, url, body, method)
        response = transport.request(method, url, headers, body, self.timeout)
        if (
            self.key
            and self.key in json.dumps(response.body, ensure_ascii=False)
            and len(self.key) >= 6
        ):
            return Reply(502, {})
        return response

    def page(self, cursor=None):
        paging = self.p["discovery"]["paging"]
        if self.kind == "mock":
            if self.key == "reject":
                return Reply(401, {}), [], None
            if self.key == "restricted":
                return Reply(403, {}), [], None
            return (
                Reply(200, {}),
                [(m, op, {}) for m, op in (DEMO[:2] if not cursor else DEMO[2:])],
                None if cursor else "second",
            )
        require(paging != "manual", "MANUAL_MODEL_REQUIRED")
        path = {"tags": "/tags", "foundation": "/foundation-models"}.get(paging, "/models")
        if cursor:
            path += "?" + urlencode({"after_id" if paging == "after_id" else "pageToken": cursor})
        r = self.send(path)
        if classify(r, True):
            return r, [], None
        b = r.body
        rows = b.get(
            {"tags": "models", "token": "models", "foundation": "modelSummaries"}.get(paging, "data")
        )
        if not isinstance(rows, list):
            return Reply(502, {}), [], None
        result = []
        for item in rows:
            require(isinstance(item, dict), "BAD_METADATA")
            mid = item.get(
                {"tags": "name", "token": "name", "foundation": "modelId"}.get(paging, "id")
            )
            require(isinstance(mid, str), "BAD_METADATA")
            mid = validate_model(mid.removeprefix("models/") if self.kind == "gemini" else mid)
            if self.key:
                require(mid != self.key, "BAD_METADATA")
            methods = item.get("supportedGenerationMethods", [])
            require(isinstance(methods, list), "BAD_METADATA")
            op = (
                "chat"
                if self.kind == "anthropic" or "generateContent" in methods
                else "embeddings"
                if "embedContent" in methods
                else "unknown"
            )
            info = {}
            author = item.get("owned_by") or item.get("providerName")
            if (
                isinstance(author, str)
                and author.isprintable()
                and len(author) < 100
                and author != self.key
            ):
                info["developer"] = author
            for k, v in (("inputTokenLimit", "context"), ("outputTokenLimit", "output_limit")):
                if type(item.get(k)) is int:
                    info[v] = item[k]
            result.append((mid, op, info))
        next_id = (
            b.get("nextPageToken")
            if paging == "token"
            else b.get("last_id")
            if b.get("has_more")
            else None
        )
        require(not b.get("has_more") or next_id, "PAGE_INCOMPLETE")
        require(
            next_id is None or isinstance(next_id, str) and len(next_id) <= 2048, "PAGE_INCOMPLETE"
        )
        return r, result, next_id

    def connect(self, model):
        if self.kind == "mock":
            if self.key == "reject":
                return Reply(401, {}), "auth_failed"
            if self.key == "restricted":
                return Reply(403, {}), "metadata_denied"
            return Reply(200, {}), "reachable"
        if self.p["connect"] == "inference":
            return Reply(0, {}), "unknown"
        if self.p["connect"] == "provider_only":
            r, _, _ = self.page()
            return r, classify(r, True) or "provider_only"
        r = (
            self.send("/show", {"model": model})
            if self.kind == "ollama"
            else self.send("/models/" + quote(model, safe=""))
        )
        status = classify(r, True)
        if not status:
            matched = (
                r.body.get("id") == model
                or r.body.get("name") == "models/" + model
                or (self.kind == "ollama" and "details" in r.body)
            )
            status = "reachable" if matched else "unknown"
        return r, status

    def invoke(self, model, op, text, tokens, *, messages=None, temperature=None):
        if self.kind == "mock":
            if self.key == "reject":
                return Reply(401, {})
            if model == "demo-text":
                return Reply(403, {})
            if model == "demo-vision":
                return Reply(429, {"error": {"code": "insufficient_quota"}})
            if model == "pending-video":
                return Reply(200, {"status": "pending"})
            if model == "embedded-error":
                return Reply(200, {"error": {"code": "backend"}})
            if model == "rate-limit":
                return Reply(429, {}, 30)
            if model == "timeout":
                return Reply(0, {})
            if model in dict(DEMO) and op != dict(DEMO)[model]:
                return Reply(400, {})
            value = {
                "embeddings": [0.25, -0.5, 0.75],
                "tools": {"name": "noop", "arguments": {}},
                "structured": {"ok": True},
                "stream": {"done": True, "text": "OK"},
            }.get(op, "Mock: " + text)
            return Reply(200, {"output": value})
        embed = op == "embeddings"
        msg = messages or [{"role": "user", "content": text}]
        system = "\n".join(m["content"] for m in msg if m["role"] in ("system", "developer"))
        history = [m for m in msg if m["role"] in ("user", "assistant")]
        extra = {"temperature": temperature} if temperature is not None else {}
        if self.kind == "gemini":
            content = {"parts": [{"text": text}]}
            return self.send(
                "/models/"
                + quote(model, safe="")
                + (":embedContent" if embed else ":generateContent"),
                {"content": content, "model": "models/" + model}
                if embed
                else {
                    "contents": [
                        {
                            "role": "model" if m["role"] == "assistant" else "user",
                            "parts": [{"text": m["content"]}],
                        }
                        for m in history
                    ]
                    if messages
                    else [content],
                    "generationConfig": {"maxOutputTokens": tokens, **extra},
                    **({"systemInstruction": {"parts": [{"text": system}]}} if system else {}),
                },
            )
        if self.kind == "ollama":
            return self.send(
                "/embed" if embed else "/chat",
                dict(model=model, input=text)
                if embed
                else dict(
                    model=model, messages=msg, stream=False, options={"num_predict": tokens, **extra}
                ),
            )
        if self.kind == "anthropic":
            return self.send(
                "/messages",
                dict(
                    model=model,
                    messages=history,
                    max_tokens=tokens,
                    **extra,
                    **({"system": system} if system else {}),
                ),
            )
        if self.kind == "bedrock":
            return self.send(
                "/model/" + quote(model, safe="") + "/converse",
                {
                    "messages": [
                        {"role": m["role"], "content": [{"text": m["content"]}]} for m in history
                    ],
                    "inferenceConfig": {"maxTokens": tokens, **extra},
                    **({"system": [{"text": system}]} if system else {}),
                },
                True,
            )
        if embed:
            return self.send("/embeddings", {"input": text, "model": model})
        limit = "max_completion_tokens" if self.kind == "openai" else "max_tokens"
        return self.send(
            "/chat/completions", {"messages": msg, "model": model, limit: tokens, **extra}
        )
