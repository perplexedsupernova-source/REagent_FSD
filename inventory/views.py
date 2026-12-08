from decimal import Decimal
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Q
from django.shortcuts import render,redirect,get_object_or_404
from django.http import HttpResponseForbidden
from accounts.models import User
from .models import Chemical,InventoryRecord,StockTransaction,StorageLocation
from .forms import ChemicalForm,InventoryForm,TransactionForm

def allowed_departments(user):
    if user.role==User.Role.WEBSITE_ADMIN: return None
    if user.role in (User.Role.ADMIN,User.Role.HEAD): return user.institution.departments.all()
    return user.department

def can_manage(user, department):
    if user.role==User.Role.WEBSITE_ADMIN: return True
    if user.role==User.Role.ADMIN: return department.institution_id==user.institution_id
    if user.role==User.Role.STAFF: return department_id_matches(user,department)
    return False
def department_id_matches(user,department): return bool(user.department_id and user.department_id==department.id)
def scoped_records(user):
    qs=InventoryRecord.objects.select_related("chemical","department","storage_location")
    if user.role==User.Role.WEBSITE_ADMIN: return qs
    if user.role in (User.Role.ADMIN,User.Role.HEAD): return qs.filter(department__institution=user.institution)
    return qs.filter(department=user.department)
@login_required
def inventory_list(request):
    if request.user.approval_status!=User.Approval.APPROVED: return redirect("dashboard")
    q=request.GET.get("q","")
    records=scoped_records(request.user)
    if q: records=records.filter(Q(chemical__name__icontains=q)|Q(chemical__cas_number__icontains=q)|Q(department__name__icontains=q))
    return render(request,"inventory/list.html",{"records":records,"query":q,"can_add":request.user.role in (User.Role.WEBSITE_ADMIN,User.Role.ADMIN,User.Role.STAFF)})
@login_required
def add_chemical(request):
    if request.user.role not in (User.Role.WEBSITE_ADMIN,User.Role.ADMIN,User.Role.STAFF): return HttpResponseForbidden()
    form=ChemicalForm(request.POST or None)
    if request.method=="POST" and form.is_valid(): form.save(); messages.success(request,"Chemical saved to the central catalogue."); return redirect("inventory_list")
    return render(request,"inventory/form.html",{"form":form,"title":"Add chemical to catalogue"})

@login_required
def add_record(request):
    user = request.user

    if user.role not in (
        User.Role.WEBSITE_ADMIN,
        User.Role.ADMIN,
        User.Role.STAFF
    ):
        return HttpResponseForbidden()

    dept_id = request.GET.get("department") or request.POST.get("department")

    if user.role == User.Role.STAFF:
        dept = user.department

    elif user.role == User.Role.ADMIN:
        dept = (
            user.institution.departments.filter(pk=dept_id).first()
            if dept_id else None
        )

    else:
        from accounts.models import Department
        dept = Department.objects.filter(pk=dept_id).first() if dept_id else None

    if not dept:
        from accounts.models import Department

        departments = (
            user.institution.departments.all()
            if user.institution_id
            else Department.objects.all()
        )

        return render(
            request,
            "inventory/select_department.html",
            {"departments": departments}
        )

    form = InventoryForm(request.POST or None, department=dept)

    if request.method == "POST" and form.is_valid():
        rec = form.save(commit=False)
        rec.department = dept
        rec.save()

        StockTransaction.objects.create(
            record=rec,
            transaction_type="add",
            quantity=rec.quantity,
            previous_quantity=0,
            new_quantity=rec.quantity,
            performed_by=user,
            note="Opening stock"
        )

        messages.success(request, "Inventory record created.")
        return redirect("inventory_list")

    return render(
        request,
        "inventory/form.html",
        {
            "form": form,
            "title": f"Add inventory — {dept.name}",
            "department": dept
        }
    )

@login_required
def transact(request,pk):
    record=get_object_or_404(scoped_records(request.user),pk=pk)
    if not can_manage(request.user,record.department): return HttpResponseForbidden()
    form=TransactionForm(request.POST or None)
    if request.method=="POST" and form.is_valid():
        d=form.cleaned_data
        with transaction.atomic():
            record=InventoryRecord.objects.select_for_update().get(pk=record.pk)
            old=record.quantity; amount=d["quantity"]
            if d["transaction_type"]=="add": new=old+amount
            elif d["transaction_type"]=="remove": new=old-amount
            else: new=amount
            if new<0: form.add_error("quantity","Insufficient stock for this removal.")
            else:
                record.quantity=new; record.save()
                StockTransaction.objects.create(record=record,transaction_type=d["transaction_type"],quantity=amount,previous_quantity=old,new_quantity=new,performed_by=request.user,note=d["note"])
                messages.success(request,"Stock transaction recorded."); return redirect("inventory_list")
    return render(request,"inventory/transaction.html",{"form":form,"record":record})
@login_required
def history(request,pk):
    record=get_object_or_404(scoped_records(request.user),pk=pk)
    tx=record.transactions.select_related("performed_by").order_by("-created_at")
    return render(request,"inventory/history.html",{"record":record,"transactions":tx})
