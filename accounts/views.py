
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.http import HttpResponseForbidden
from django import forms

from .models import Institution, Department
from .forms import IndividualSignupForm, InstitutionSignupForm

User = get_user_model()


def home(request):
    return render(request, "home.html")


def signup(request):
    form = IndividualSignupForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        user = form.save(commit=False)
        user.approval_status = User.Approval.PENDING
        user.is_active = False
        user.save()

        messages.success(
            request,
            "Registration submitted. Your institution administrator must approve your account."
        )
        return redirect("login")

    departments = list(
        Department.objects.filter(
            institution__status=Institution.Status.APPROVED
        ).values("id", "name", "institution_id")
    )

    return render(
        request,
        "accounts/signup.html",
        {"form": form, "departments": departments}
    )


def institution_signup(request):
    form = InstitutionSignupForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data

        if User.objects.filter(username=d["admin_username"]).exists():
            form.add_error("admin_username", "Username already exists.")

        else:
            inst = Institution.objects.create(
                name=d["institution_name"],
                institution_type=d["institution_type"],
                address=d["address"],
                contact_email=d["contact_email"]
            )

            dept = Department.objects.create(
                institution=inst,
                name="General"
            )

            User.objects.create_user(
                username=d["admin_username"],
                email=d["admin_email"],
                first_name=d["admin_first_name"],
                last_name=d["admin_last_name"],
                password=d["password"],
                institution=inst,
                department=dept,
                role=User.Role.ADMIN,
                approval_status=User.Approval.PENDING,
                is_active=False
            )

            messages.success(
                request,
                "Institution application submitted. The platform team must approve it before access is activated."
            )
            return redirect("login")

    return render(
        request,
        "accounts/institution_signup.html",
        {"form": form}
    )


@login_required
def dashboard(request):
    u = request.user

    if not u.is_active or u.approval_status != User.Approval.APPROVED:
        return render(request, "accounts/pending.html")

    from inventory.models import InventoryRecord, StockTransaction

    if u.role == User.Role.WEBSITE_ADMIN:
        records = InventoryRecord.objects.select_related(
            "chemical", "department", "department__institution"
        )
        transactions = StockTransaction.objects.select_related(
            "record", "performed_by"
        )
        pending = Institution.objects.filter(
            status=Institution.Status.PENDING
        ).count()

    elif u.role in (User.Role.ADMIN, User.Role.HEAD):
        records = InventoryRecord.objects.filter(
            department__institution=u.institution
        ).select_related("chemical", "department")

        transactions = StockTransaction.objects.filter(
            record__department__institution=u.institution
        ).select_related("record", "performed_by")

        pending = 0

    else:
        records = InventoryRecord.objects.filter(
            department=u.department
        ).select_related("chemical", "department")

        transactions = StockTransaction.objects.filter(
            record__department=u.department
        ).select_related("record", "performed_by")

        pending = 0

    pending_users = (
        User.objects.filter(
            institution=u.institution,
            approval_status=User.Approval.PENDING
        )
        if u.role in (User.Role.ADMIN, User.Role.HEAD)
        else User.objects.none()
    )

    pending_institutions_qs = (
        Institution.objects.filter(status=Institution.Status.PENDING)
        if u.role == User.Role.WEBSITE_ADMIN
        else Institution.objects.none()
    )

    return render(
        request,
        "accounts/dashboard.html",
        {
            "records": records[:8],
            "transactions": transactions[:8],
            "pending_institutions": pending,
            "pending_institutions_list": pending_institutions_qs,
            "pending_users": pending_users,
            "record_count": records.count()
        }
    )


@login_required
def approve_institution(request, pk):
    if request.user.role != User.Role.WEBSITE_ADMIN:
        return HttpResponseForbidden()

    if request.method != "POST":
        return redirect("dashboard")

    inst = get_object_or_404(Institution, pk=pk)

    if inst.status != Institution.Status.APPROVED:
        inst.status = Institution.Status.APPROVED
        inst.approved_at = timezone.now()
        inst.save()

        inst.users.filter(
            role=User.Role.ADMIN
        ).update(
            approval_status=User.Approval.APPROVED,
            is_active=True
        )

        messages.success(request, f"{inst.name} approved.")

    return redirect("dashboard")


@login_required
def approve_user(request, pk):
    u = request.user

    # Only these three roles can approve users.
    if u.role not in (
        User.Role.ADMIN,
        User.Role.HEAD,
        User.Role.WEBSITE_ADMIN
    ):
        return HttpResponseForbidden()

    if request.method != "POST":
        return redirect("dashboard")

    target = get_object_or_404(User, pk=pk)

    # Website Admin cannot be approved through this workflow.
    if target.is_superuser or target.role == User.Role.WEBSITE_ADMIN:
        return HttpResponseForbidden()

    # Institution Admin and Institution Head can only
    # approve users belonging to their own institution.
    if u.role != User.Role.WEBSITE_ADMIN:
        if target.institution_id != u.institution_id:
            return HttpResponseForbidden()

    # Institution Head can approve only Students and Staff.
    if u.role == User.Role.HEAD:
        if target.role not in (
            User.Role.STUDENT,
            User.Role.STAFF
        ):
            return HttpResponseForbidden()

    # Every ordinary account must belong to a valid institution.
    if not target.institution_id:
        messages.error(request, "This account is not linked to an institution.")
        return redirect("dashboard")

    # Institution must already be approved.
    if target.institution.status != Institution.Status.APPROVED:
        messages.error(
            request,
            "This institution must be approved before its users can be approved."
        )
        return redirect("dashboard")

    target.approval_status = User.Approval.APPROVED
    target.is_active = True
    target.save()

    messages.success(
        request,
        f"{target.username} has been approved."
    )

    return redirect("dashboard")


class DepartmentForm(forms.ModelForm):
    class Meta:
        model = Department
        fields = ["name"]


@login_required
def add_department(request):
    if request.user.role not in (
        User.Role.ADMIN,
        User.Role.WEBSITE_ADMIN
    ):
        return HttpResponseForbidden()

    form = DepartmentForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        dept = form.save(commit=False)

        if request.user.role == User.Role.ADMIN:
            dept.institution = request.user.institution

        else:
            inst_id = request.POST.get("institution")
            dept.institution = Institution.objects.filter(
                pk=inst_id
            ).first()

        if not dept.institution:
            form.add_error(None, "Choose a valid institution.")

        elif Department.objects.filter(
            institution=dept.institution,
            name=dept.name
        ).exists():
            form.add_error("name", "That department already exists.")

        else:
            dept.save()
            messages.success(request, "Department created.")
            return redirect("dashboard")

    return render(
        request,
        "accounts/department_form.html",
        {
            "form": form,
            "institutions": (
                Institution.objects.filter(
                    status=Institution.Status.APPROVED
                )
                if request.user.role == User.Role.WEBSITE_ADMIN
                else []
            )
        }
    )


@login_required
def manage_users(request):
    u = request.user

    if u.role not in (
        User.Role.ADMIN,
        User.Role.HEAD,
        User.Role.WEBSITE_ADMIN
    ):
        return HttpResponseForbidden()

    users = (
        User.objects.all()
        if u.role == User.Role.WEBSITE_ADMIN
        else User.objects.filter(institution=u.institution)
    )

    return render(
        request,
        "accounts/manage_users.html",
        {
            "users": users.select_related(
                "department", "institution"
            ).order_by("username")
        }
    )


@login_required
def change_user_role(request, pk):
    u = request.user
    target = User.objects.filter(pk=pk).first()

    if not target or request.method != "POST":
        return redirect("manage_users")

    if u.role not in (
        User.Role.ADMIN,
        User.Role.HEAD,
        User.Role.WEBSITE_ADMIN
    ):
        return HttpResponseForbidden()

    if (
        u.role != User.Role.WEBSITE_ADMIN
        and target.institution_id != u.institution_id
    ):
        return HttpResponseForbidden()

    if target.is_superuser or target.role == User.Role.WEBSITE_ADMIN:
        return HttpResponseForbidden()

    # Prevent privilege changes through self-editing.
    if target.pk == u.pk:
        messages.error(request, "You cannot change your own role.")
        return redirect("manage_users")

    if u.role == User.Role.HEAD:
        allowed = [User.Role.STUDENT, User.Role.STAFF]
    elif u.role == User.Role.ADMIN:
        allowed = [
            User.Role.STUDENT, User.Role.STAFF,
            User.Role.HEAD, User.Role.ADMIN
        ]
    else:
        allowed = [
            User.Role.STUDENT, User.Role.STAFF,
            User.Role.HEAD, User.Role.ADMIN
        ]

    role = request.POST.get("role")
    if role in allowed:
        target.role = role
        target.save(update_fields=["role"])
        messages.success(request, "User role updated.")
    else:
        messages.error(request, "That role change is not permitted.")

    return redirect("manage_users")
