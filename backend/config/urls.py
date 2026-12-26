from django.contrib import admin
from django.urls import path

from accounts import views as accounts_views
from core import views as core_views

urlpatterns = [
    path("api/health", core_views.health),
    path("api/auth/signup", accounts_views.signup),
    path("api/auth/login", accounts_views.login),
    path("api/auth/me", accounts_views.me),
    path("django-admin/", admin.site.urls),
]
