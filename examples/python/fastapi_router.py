import os

from fastapi import APIRouter, Depends

from uaireg.sdk import AsyncClient


def router(require_chat):
    api = APIRouter(dependencies=[Depends(require_chat)])
    client = AsyncClient(os.environ["UAIREG_URL"], os.environ["UAIREG_TOKEN"])

    @api.get("/api/chat-models")
    async def models():
        return await client.models("portal", "chat")

    return api
