import os
from urllib.parse import urlsplit

import httpx
from openai import OpenAI


def client():
    url = os.environ["UAIREG_URL"].rstrip("/")
    u = urlsplit(url)
    if (
        not u.hostname
        or u.username
        or u.password
        or u.query
        or u.fragment
        or not (
            u.scheme == "https" or (u.scheme == "http" and u.hostname in {"127.0.0.1", "localhost"})
        )
    ):
        raise ValueError("Invalid service address")
    return OpenAI(
        base_url=url + "/v1",
        http_client=httpx.Client(timeout=65, follow_redirects=False, trust_env=False),
        api_key=os.environ["UAIREG_API_KEY"],
        max_retries=0,
    )


def models():
    with client() as api:
        return list(api.models.list())


def chat(text, model="default"):
    with client() as api:
        response = api.chat.completions.create(
            model=model, messages=[{"role": "user", "content": text}]
        )
    return response.choices[0].message.content


def embeddings(text, model="default"):
    with client() as api:
        return (
            api.embeddings.create(input=text, model=model, encoding_format="float").data[0].embedding
        )
