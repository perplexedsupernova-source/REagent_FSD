from django.contrib import admin
from .models import Chemical,StorageLocation,InventoryRecord,StockTransaction
admin.site.register(Chemical); admin.site.register(StorageLocation); admin.site.register(InventoryRecord); admin.site.register(StockTransaction)
