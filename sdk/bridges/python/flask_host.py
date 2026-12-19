from flask import Blueprint, jsonify, request
from uaireg_client import Client


def blueprint(require_user):
    bp = Blueprint("uaireg", __name__, url_prefix="/api")

    @bp.get("/chat-models")
    @require_user
    def models():
        return jsonify(Client().models())

    @bp.post("/chat")
    @require_user
    def chat():
        return jsonify(Client().invoke(request.get_json()["text"]))

    return bp
