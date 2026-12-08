from django.urls import path
from . import views
urlpatterns=[path("",views.inventory_list,name="inventory_list"),path("chemicals/add/",views.add_chemical,name="add_chemical"),path("add/",views.add_record,name="add_record"),path("<int:pk>/transaction/",views.transact,name="transact"),path("<int:pk>/history/",views.history,name="history")]
