from django.conf import settings
from django.db import models
from django.core.validators import MinValueValidator
class Chemical(models.Model):
    name=models.CharField(max_length=200, db_index=True)
        cas_number=models.CharField(max_length=30, unique=True, null=True, blank=True)
            formula=models.CharField(max_length=100, blank=True)
                molecular_weight=models.DecimalField(max_digits=12,decimal_places=4,null=True,blank=True)
                    hazard_information=models.TextField(blank=True)
                        def __str__(self): return f"{self.name} ({self.cas_number or 'No CAS'})"
                        class StorageLocation(models.Model):
                            institution=models.ForeignKey("accounts.Institution",on_delete=models.CASCADE,related_name="storage_locations")
                                department=models.ForeignKey("accounts.Department",on_delete=models.CASCADE,related_name="storage_locations")
                                    name=models.CharField(max_length=150)
                                        details=models.CharField(max_length=255,blank=True)
                                            def __str__(self): return f"{self.name} — {self.department.name}"
                                                class Meta: unique_together=("department","name")
                                                class InventoryRecord(models.Model):
                                                    chemical=models.ForeignKey(Chemical,on_delete=models.PROTECT,related_name="inventory_records")
                                                        department=models.ForeignKey("accounts.Department",on_delete=models.CASCADE,related_name="inventory_records")
                                                            storage_location=models.ForeignKey(StorageLocation,on_delete=models.SET_NULL,null=True,blank=True,related_name="inventory_records")
                                                                quantity=models.DecimalField(max_digits=14,decimal_places=3,default=0,validators=[MinValueValidator(0)])
                                                                    unit=models.CharField(max_length=30,default="g")
                                                                        updated_at=models.DateTimeField(auto_now=True)
                                                                            class Meta: constraints=[models.UniqueConstraint(fields=["chemical","department","storage_location"],name="unique_chemical_dept_location")]
                                                                                def __str__(self): return f"{self.chemical.name} — {self.quantity} {self.unit}"
                                                                                class StockTransaction(models.Model):
                                                                                    class Type(models.TextChoices): ADD="add","Addition"; REMOVE="remove","Removal"; ADJUST="adjust","Adjustment"
                                                                                        record=models.ForeignKey(InventoryRecord,on_delete=models.PROTECT,related_name="transactions")
                                                                                            transaction_type=models.CharField(max_length=10,choices=Type.choices)
                                                                                                quantity=models.DecimalField(max_digits=14,decimal_places=3,validators=[MinValueValidator(0)])
                                                                                                    previous_quantity=models.DecimalField(max_digits=14,decimal_places=3)
                                                                                                        new_quantity=models.DecimalField(max_digits=14,decimal_places=3)
                                                                                                            performed_by=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,related_name="stock_transactions")
                                                                                                                note=models.TextField(blank=True)
                                                                                                                    created_at=models.DateTimeField(auto_now_add=True)
                                                                                                                        def __str__(self): return f"{self.get_transaction_type_display()} {self.quantity} {self.record.unit} — {self.record.chemical.name}"
                                                                                                                        