
import json

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import JsonResponse
from django.views.decorators.http import require_POST

from openai import OpenAI
from inventory.models import InventoryRecord
from accounts.models import User


@login_required
@require_POST
def chat(request):
    u = request.user

    if not u.is_active or u.approval_status != User.Approval.APPROVED:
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

    # Start with all inventory records.
    qs = InventoryRecord.objects.select_related(
        "chemical",
        "department",
        "department__institution",
        "storage_location"
    )

    # Apply the same access restrictions as the inventory system.
    if u.role in (User.Role.STUDENT, User.Role.STAFF):
        qs = qs.filter(department_id=u.department_id)

    elif u.role in (User.Role.ADMIN, User.Role.HEAD):
        qs = qs.filter(department__institution_id=u.institution_id)

    elif u.role == User.Role.WEBSITE_ADMIN:
        pass

    else:
        qs = qs.none()

    # Diagnostic information for Vercel logs.
    total_records = qs.count()

    print("========== REAGENT CHATBOT DEBUG ==========")
    print("Username:", u.username)
    print("Role:", u.role)
    print("Institution ID:", u.institution_id)
    print("Department ID:", u.department_id)
    print("Authorized inventory records:", total_records)

    # Find records relevant to the question.
    matching_qs = qs.filter(
        Q(chemical__name__icontains=message) |
        Q(chemical__cas_number__icontains=message) |
        Q(chemical__formula__icontains=message) |
        Q(department__name__icontains=message)
    ).order_by("chemical__name")

    matching_records = list(matching_qs[:50])

    # If the question is general, provide the accessible inventory.
    if matching_records:
        records = matching_records
        print("Retrieval method: matching records")
    else:
        records = list(qs.order_by("chemical__name")[:100])
        print("Retrieval method: general inventory fallback")

    print("Records passed to Gemini:", len(records))
    print("===========================================")

    if records:
        context = "\n".join(
            (
                f"Chemical: {r.chemical.name}\n"
                f"CAS Number: {r.chemical.cas_number or 'Not recorded'}\n"
                f"Formula: {r.chemical.formula or 'Not recorded'}\n"
                f"Quantity: {r.quantity} {r.unit}\n"
                f"Department: {r.department.name}\n"
                f"Institution: {r.department.institution.name}\n"
                f"Storage Location: "
                f"{r.storage_location.name if r.storage_location else 'Not specified'}"
            )
            for r in records
        )
    else:
        context = "There are currently no inventory records accessible to this user."

    if not settings.GEMINI_API_KEY:
        return JsonResponse({
            "reply": "The AI assistant is not configured."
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
                        "Help users understand their inventory, chemicals, "
                        "CAS numbers and how to use ReAgent. "
                        "Answer stock questions using ONLY the inventory "
                        "records supplied below. "
                        "Never invent chemical quantities, CAS numbers, "
                        "formulas or safety facts. "
                        "If the requested information is not present, "
                        "clearly say so. "
                        "Never reveal information outside the supplied "
                        "authorized inventory context. "
                        "Do not provide operational instructions for "
                        "dangerous chemical synthesis.\n\n"
                        "AUTHORIZED INVENTORY RECORDS:\n"
                        + context
                    )
                },
                {
                    "role": "user",
                    "content": message
                }
            ],
            max_tokens=500
        )

        reply = response.choices[0].message.content

        return JsonResponse({
            "reply": reply or "I couldn't generate a response."
        })

    except Exception as e:
        print("GEMINI CHATBOT ERROR:", repr(e))

        return JsonResponse(
            {
                "reply": "The AI service is temporarily unavailable. Please try again later."
            },
            status=503
        )
