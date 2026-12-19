from django.contrib.auth.decorators import login_required, permission_required
from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_POST
from uaireg_client import Client


@login_required
@permission_required("portal.use_ai", raise_exception=True)
@require_GET
def models(request):
    return JsonResponse(Client().models(), safe=False)


@login_required
@permission_required("portal.use_ai", raise_exception=True)
@require_POST
def chat(request):
    return JsonResponse(Client().invoke(request.POST["text"]))
