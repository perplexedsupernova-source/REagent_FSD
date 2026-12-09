

import json
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from openai import OpenAI
from inventory.models import InventoryRecord
from accounts.models import User


@login_required
@require_POST
def chat(request):
    if not request.user.is_active or request.user.approval_status != User.Approval.APPROVED:
        return JsonResponse(
            {"reply": "Your account is awaiting approval."},
            status=403
        )

    try:
        payload = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return JsonResponse(
            {"reply": "Please send a valid message."},
            status=400
        )

    message = str(payload.get("message", "")).strip()[:2000]

    if not message:
        return JsonResponse(
            {"reply": "Ask me a question about chemicals or using ReAgent."},
            status=400
        )

    qs = InventoryRecord.objects.select_related("chemical", "department")
    u = request.user

    if u.role in (User.Role.STUDENT, User.Role.STAFF):
        qs = qs.filter(department=u.department)
    elif u.role != User.Role.WEBSITE_ADMIN:
        qs = qs.filter(department__institution=u.institution)

    matches = qs.filter(
        chemical__name__icontains=message[:100]
    )[:8]

    context = "\n".join(
        f"{r.chemical.name} (CAS {r.chemical.cas_number or 'unknown'}): "
        f"{r.quantity} {r.unit}; department {r.department.name}"
        for r in matches
    )

    if not settings.GEMINI_API_KEY:
        return JsonResponse({
            "reply": "The AI assistant is not configured. Please contact the administrator."
        })

    try:
        client = OpenAI(
            api_key=settings.GEMINI_API_KEY,
            base_url="https://generativelanguage.googleapis.com/v1beta/openai/"
        )

        response = client.chat.completions.create(
            model=settings.GEMINI_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are ReAgent's chemical inventory assistant. "
                        "Give concise, cautious inventory guidance. "
                        "Never invent stock levels, CAS numbers, or safety facts. "
                        "Do not provide operational instructions for dangerous chemical synthesis. "
                        "If context is absent, say so. "
                        "The user's authorized inventory context is:\n"
                        + (context or "No matching authorized inventory records.")
                    )
                },
                {
                    "role": "user",
                    "content": message
                }
            ],
            max_tokens=500
        )

        return JsonResponse({
            "reply": response.choices[0].message.content
            or "I couldn't generate a response."
        })

    except Exception as e:
        print("GEMINI CHATBOT ERROR:", repr(e))

        return JsonResponse(
            {"reply": "The AI service is temporarily unavailable. Please try again later."},
            status=503
        )
