from django.contrib.auth.models import AbstractUser
from django.db import models

class Institution(models.Model):
    class Status(models.TextChoices): PENDING="pending","Pending"; APPROVED="approved","Approved"; REJECTED="rejected","Rejected"
    name = models.CharField(max_length=200, unique=True)
    institution_type = models.CharField(max_length=100, blank=True)
    address = models.TextField(blank=True)
    contact_email = models.EmailField(blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    def __str__(self): return self.name

class Department(models.Model):
    institution = models.ForeignKey(Institution, on_delete=models.CASCADE, related_name="departments")
    name = models.CharField(max_length=150)
    def __str__(self): return f"{self.name} — {self.institution.name}"
    class Meta: unique_together = ("institution", "name")

class User(AbstractUser):
    class Role(models.TextChoices):
        WEBSITE_ADMIN="website_admin","Website Admin"
        ADMIN="admin","Admin"
        HEAD="institution_head","Institution Head"
        STAFF="inventory_staff","Inventory Staff"
        STUDENT="student","Student"
    class Approval(models.TextChoices): PENDING="pending","Pending"; APPROVED="approved","Approved"; REJECTED="rejected","Rejected"
    institution = models.ForeignKey(Institution, null=True, blank=True, on_delete=models.PROTECT, related_name="users")
    department = models.ForeignKey(Department, null=True, blank=True, on_delete=models.PROTECT, related_name="users")
    role = models.CharField(max_length=24, choices=Role.choices, default=Role.STUDENT)
    approval_status = models.CharField(max_length=12, choices=Approval.choices, default=Approval.PENDING)
    phone = models.CharField(max_length=30, blank=True)
    def save(self, *args, **kwargs):
        if self.is_superuser:
            self.role = self.Role.WEBSITE_ADMIN
            self.approval_status = self.Approval.APPROVED
        super().save(*args, **kwargs)
    def __str__(self): return self.get_full_name() or self.username
