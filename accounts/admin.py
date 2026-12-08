from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User, Institution, Department
@admin.register(User)
class ReAgentUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (("ReAgent access", {"fields": ("institution","department","role","approval_status","phone")}),)
    list_display = ("username","email","institution","department","role","approval_status","is_active")
admin.site.register(Institution)
admin.site.register(Department)
