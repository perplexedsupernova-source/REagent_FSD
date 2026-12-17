from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render

from accounts.models import Department, User
from .forms import ChemicalForm, InventoryForm, TransactionForm
from .models import Chemical, InventoryRecord, StockTransaction


def user_is_approved(user):
    return (
        user.is_authenticated
        and user.is_active
        and user.approval_status == User.Approval.APPROVED
    )


def scoped_records(user):
    qs = InventoryRecord.objects.select_related(
        "chemical", "department", "department__institution", "storage_location"
    )
    if user.role == User.Role.WEBSITE_ADMIN:
        return qs
    if user.role in (User.Role.ADMIN, User.Role.HEAD):
        if not user.institution_id:
            return qs.none()
        return qs.filter(department__institution_id=user.institution_id)
    if user.role in (User.Role.STAFF, User.Role.STUDENT):
        if not user.department_id:
            return qs.none()
        return qs.filter(department_id=user.department_id)
    return qs.none()


def can_manage(user, department):
    if user.role == User.Role.WEBSITE_ADMIN:
        return True
    if user.role == User.Role.ADMIN:
        return bool(user.institution_id and department.institution_id == user.institution_id)
    if user.role == User.Role.STAFF:
        return bool(user.department_id and department.pk == user.department_id)
    return False


def approved_required(view):
    def wrapped(request, *args, **kwargs):
        if not user_is_approved(request.user):
            return redirect("dashboard")
        return view(request, *args, **kwargs)
    return login_required(wrapped)


@approved_required
def inventory_list(request):
    q = request.GET.get("q", "").strip()[:100]
    records = scoped_records(request.user)
    if q:
        records = records.filter(
            Q(chemical__name__icontains=q)
            | Q(chemical__cas_number__icontains=q)
            | Q(department__name__icontains=q)
        )
    can_add = request.user.role in (
        User.Role.WEBSITE_ADMIN, User.Role.ADMIN, User.Role.STAFF
    )
    return render(
        request,
        "inventory/list.html",
        {"records": records.order_by("chemical__name"), "query": q, "can_add": can_add},
    )


@approved_required
def add_chemical(request):
    if request.user.role not in (
        User.Role.WEBSITE_ADMIN, User.Role.ADMIN, User.Role.STAFF
    ):
        return HttpResponseForbidden()
    form = ChemicalForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Chemical saved to the central catalogue.")
        return redirect("inventory_list")
    return render(request, "inventory/form.html", {"form": form, "title": "Add chemical to catalogue"})


@approved_required
def add_record(request):
    user = request.user
    if user.role not in (User.Role.WEBSITE_ADMIN, User.Role.ADMIN, User.Role.STAFF):
        return HttpResponseForbidden()

    dept_id = request.GET.get("department") or request.POST.get("department")
    if user.role == User.Role.STAFF:
        dept = Department.objects.filter(pk=user.department_id).first()
    elif user.role == User.Role.ADMIN:
        dept = Department.objects.filter(
            pk=dept_id, institution_id=user.institution_id
        ).first() if dept_id else None
    else:
        dept = Department.objects.filter(pk=dept_id).first() if dept_id else None

    if not dept:
        departments = (
            Department.objects.filter(institution_id=user.institution_id)
            if user.role == User.Role.ADMIN
            else Department.objects.select_related("institution").all()
        )
        return render(request, "inventory/select_department.html", {"departments": departments})

    form = InventoryForm(request.POST or None, department=dept)
    if request.method == "POST" and form.is_valid():
        location = form.cleaned_data.get("storage_location")
        if location and (
            location.department_id != dept.pk
            or location.institution_id != dept.institution_id
        ):
            form.add_error("storage_location", "Choose a storage location in this department.")
        elif InventoryRecord.objects.filter(
            chemical=form.cleaned_data["chemical"],
            department=dept,
            storage_location=location,
        ).exists():
            form.add_error(
                None,
                "This chemical already has an inventory record at that location. "
                "Use its Stock action to update the existing quantity.",
            )
        else:
            try:
                with transaction.atomic():
                    rec = form.save(commit=False)
                    rec.department = dept
                    rec.save()
                    StockTransaction.objects.create(
                        record=rec,
                        transaction_type=StockTransaction.Type.ADD,
                        quantity=rec.quantity,
                        previous_quantity=0,
                        new_quantity=rec.quantity,
                        performed_by=user,
                        note="Opening stock",
                    )
            except IntegrityError:
                form.add_error(
                    None,
                    "This chemical already has an inventory record at that location. "
                    "Use its Stock action to update the existing quantity.",
                )
            else:
                messages.success(request, "Inventory record created.")
                return redirect("inventory_list")

    return render(
        request,
        "inventory/form.html",
        {"form": form, "title": f"Add inventory — {dept.name}", "department": dept},
    )


@approved_required
def transact(request, pk):
    record = get_object_or_404(scoped_records(request.user), pk=pk)
    if not can_manage(request.user, record.department):
        return HttpResponseForbidden()

    form = TransactionForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        with transaction.atomic():
            locked = get_object_or_404(
                scoped_records(request.user).select_for_update(of=("self",)), pk=pk
            )
            old = locked.quantity
            amount = data["quantity"]
            if data["transaction_type"] == StockTransaction.Type.ADD:
                new = old + amount
            elif data["transaction_type"] == StockTransaction.Type.REMOVE:
                new = old - amount
            else:
                new = amount

            if new < 0:
                form.add_error("quantity", "Insufficient stock for this removal.")
            else:
                locked.quantity = new
                locked.save(update_fields=["quantity", "updated_at"])
                StockTransaction.objects.create(
                    record=locked,
                    transaction_type=data["transaction_type"],
                    quantity=amount,
                    previous_quantity=old,
                    new_quantity=new,
                    performed_by=request.user,
                    note=data["note"],
                )
                messages.success(request, "Stock transaction recorded.")
                return redirect("inventory_list")

    return render(request, "inventory/transaction.html", {"form": form, "record": record})


@approved_required
def history(request, pk):
    record = get_object_or_404(scoped_records(request.user), pk=pk)
    transactions = record.transactions.select_related("performed_by").order_by("-created_at")
    return render(
        request,
        "inventory/history.html",
        {"record": record, "transactions": transactions},
    )
