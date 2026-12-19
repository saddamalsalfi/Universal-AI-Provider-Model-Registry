"""Small synchronous backend client. No credentials in source or default arguments."""

import os
from urllib.parse import urlsplit

import httpx


class Client:
    def __init__(self):
        self.app = os.environ["UAIREG_APP_ID"]
        self.url = os.environ["UAIREG_URL"].rstrip("/") + "/v1/runtime/"
        u = urlsplit(self.url)
        if (
            not u.hostname
            or u.username
            or u.password
            or u.query
            or u.fragment
            or not (
                u.scheme == "https"
                or (u.scheme == "http" and u.hostname in {"localhost", "127.0.0.1"})
            )
        ):
            raise ValueError("Invalid service address")
        self._key = os.environ["UAIREG_API_KEY"]

    def _call(self, method, path, **kwargs):
        with httpx.Client(timeout=65, trust_env=False, follow_redirects=False) as client:
            res = client.request(
                method, self.url + path, headers={"Authorization": "Bearer " + self._key}, **kwargs
            )
            res.raise_for_status()
            return res.json()

    def models(self, channel="chat"):
        return self._call("GET", "models", params={"app": self.app, "channel": channel})

    def invoke(self, text, target_id=None, channel="chat", operation="chat"):
        return self._call(
            "POST",
            "invoke",
            json=dict(
                app=self.app, text=text, target_id=target_id, channel=channel, operation=operation
            ),
        )

    def chat(self, text, target_id=None):
        return self.invoke(text, target_id)["output"]
