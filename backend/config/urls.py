from django.contrib import admin
from django.urls import path

from accounts import views as accounts_views
from ai import views as ai_views
from chat import views as chat_views
from core import views as core_views
from matches import views as match_views
from predictions import views as prediction_views

urlpatterns = [
    path("api/health", core_views.health),
    path("api/auth/signup", accounts_views.signup),
    path("api/auth/login", accounts_views.login),
    path("api/auth/me", accounts_views.me),
    path("api/matches", match_views.match_list),
    path("api/matches/<str:match_id>", match_views.match_detail),
    path("api/matches/<str:match_id>/balls", match_views.ball_list),
    path("api/matches/<str:match_id>/simulate", match_views.simulate),
    path("api/matches/<str:match_id>/predictions", prediction_views.predictions),
    path("api/matches/<str:match_id>/leaderboard", prediction_views.match_leaderboard),
    path("api/matches/<str:match_id>/chat", chat_views.chat),
    path("api/matches/<str:match_id>/ask", ai_views.ask),
    path("django-admin/", admin.site.urls),
]
