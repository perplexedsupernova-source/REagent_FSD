from django.urls import path
from . import views
urlpatterns=[path("signup/",views.signup,name="signup"),path("institution-signup/",views.institution_signup,name="institution_signup"),path("dashboard/",views.dashboard,name="dashboard"),path("approve-institution/<int:pk>/",views.approve_institution,name="approve_institution"),path("approve-user/<int:pk>/",views.approve_user,name="approve_user"),path("departments/add/",views.add_department,name="add_department"),path("users/",views.manage_users,name="manage_users"),path("users/<int:pk>/role/",views.change_user_role,name="change_user_role")]
