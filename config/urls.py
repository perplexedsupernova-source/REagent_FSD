from django.contrib import admin
from django.urls import path, include
from accounts import views as account_views
urlpatterns = [path("admin/", admin.site.urls), path("", account_views.home, name="home"), path("accounts/", include("django.contrib.auth.urls")), path("accounts/", include("accounts.urls")), path("inventory/", include("inventory.urls")), path("chatbot/", include("chatbot.urls"))]
