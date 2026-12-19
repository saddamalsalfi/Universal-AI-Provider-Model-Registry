"""Mount under /api/chat-models and grant a host-defined permission."""

import os

from django.contrib.auth.decorators import permission_required
from django.http import JsonResponse

from uaireg.sdk import Client


@permission_required("portal.use_chat", raise_exception=True)
def chat_models(request):
    client = Client(os.environ["UAIREG_URL"], os.environ["UAIREG_TOKEN"])
    return JsonResponse(client.models("portal", "chat"), safe=False)
