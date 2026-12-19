from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from uaireg_client import Client


class Prompt(BaseModel):
    text: str = Field(min_length=1, max_length=8192)


def router(authorize):
    api = APIRouter(prefix="/api", dependencies=[Depends(authorize)])

    @api.get("/chat-models")
    def models():
        return Client().models()

    @api.post("/chat")
    def chat(body: Prompt):
        return Client().invoke(body.text)

    return api
