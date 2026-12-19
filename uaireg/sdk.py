"""Thin sync/async HTTP clients for trusted app servers."""

from urllib.parse import urlsplit

import httpx

from .types import Error, require


def _options(url, token):
    u = urlsplit(url)
    require(
        (u.scheme == "https" or u.scheme == "http" and u.hostname in {"127.0.0.1", "localhost"})
        and not (u.username or u.password or u.query or u.fragment)
    )
    return dict(
        base_url=url.rstrip("/") + "/v1/",
        headers={"Authorization": "Bearer " + token},
        follow_redirects=False,
        trust_env=False,
        timeout=65,
    )


def _read(res):
    if not res.is_success:
        raise Error("HTTP_" + str(res.status_code), 4)
    return res.json()


class Client:
    def __init__(self, url, token):
        self._opts = _options(url, token)

    def request(self, method, route, **kwargs):
        require(
            not urlsplit(route).scheme and not route.startswith(("/", "\\")) and ".." not in route
        )
        with httpx.Client(**self._opts) as c:
            return _read(c.request(method, route, **kwargs))

    def catalog(self):
        return self.request("GET", "catalog")

    def catalog_models(self, **filters):
        return self.request("GET", "catalog/models", params=filters)

    def models(self, app, channel):
        return self.request("GET", "runtime/models", params=dict(app=app, channel=channel))

    def check(self, **spec):
        return self.request("POST", "checks", json=spec)

    def invoke(self, **data):
        return self.request("POST", "runtime/invoke", json=data)


class AsyncClient(Client):
    async def request(self, method, route, **kwargs):
        require(
            not urlsplit(route).scheme and not route.startswith(("/", "\\")) and ".." not in route
        )
        async with httpx.AsyncClient(**self._opts) as c:
            return _read(await c.request(method, route, **kwargs))
