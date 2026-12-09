
import json
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.db.models import Q
from openai import OpenAI
from inventory.models import InventoryRecord
from accounts.models import User


@login_required
@require_POST
def chat(request):
    u = request.user

    if not u.is_active or u.approval_status != User.Approval.APPROVED:
        return JsonResponse({"reply": "Your account is awaiting approval."}, status=403)

    try:
        payload = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return JsonResponse({"reply": "Please send a valid message."}, status=400)

    message = str(payload.get("message", "")).strip()[:2000]

    if not message:
        return JsonResponse({"reply": "Ask me a question about chemicals or using ReAgent."}, status=400)

    # Restrict inventory access according to the user's role.
    qs = InventoryRecord.objects.select_related(
        "chemical", "department", "department__institution", "storage_location"
    )

    if u.role in (User.Role.STUDENT, User.Role.STAFF):
        qs = qs.filter(department=u.department)
    elif u.role != User.Role.WEBSITE_ADMIN:
        qs = qs.filter(department__institution=u.institution)

    # Retrieve matching chemicals first.
    matches = qs.filter(
        Q(chemical__name__icontains=message) |
        Q(chemical__cas_number__icontains=message) |
        Q(department__name__icontains=message)
    )[:20]

    # For general questions, provide the user's accessible inventory.
    if not matches.exists():
        matches = qs.order_by("chemical__name")[:50]

    records = list(matches)

    if records:
        context = "\n".join(
            f"Chemical: {r.chemical.name}; "
            f"CAS: {r.chemical.cas_number or 'unknown'}; "
            f"Formula: {r.chemical.formula or 'unknown'}; "
            f"Quantity: {r.quantity} {r.unit}; "
            f"Department: {r.department.name}; "
            f"Institution: {r.department.institution.name}; "
            f"Storage: {r.storage_location.name if r.storage_location else 'Not specified'}"
            for r in records
        )
    else:
        context = "No inventory records exist in this user's authorized scope."

    if not settings.GEMINI_API_KEY:
        return JsonResponse({"reply": "The AI assistant is not configured."})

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
                        "Answer questions about inventory and using ReAgent. "
                        "Use the supplied inventory records to answer stock questions. "
                        "Never invent stock levels, CAS numbers, or safety facts. "
                        "Do not provide operational instructions for dangerous chemical synthesis. "
                        "If the records do not contain the requested information, say so. "
                        "The user's authorized inventory records are:\n" + context
                    )
                },
                {"role": "user", "content": message}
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
