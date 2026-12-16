"""Top-level URL configuration."""

from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

from repatdesk.core import views as core_views

admin.site.site_header = "Repatdesk administration"
admin.site.site_title = "Repatdesk"
admin.site.index_title = "Administration"

urlpatterns = [
    path(
        "login/",
        auth_views.LoginView.as_view(template_name="registration/login.html"),
        name="login",
    ),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path(
        "account/password/",
        auth_views.PasswordChangeView.as_view(
            template_name="registration/password_change.html",
            success_url="/account/password/done/",
        ),
        name="password_change",
    ),
    path(
        "account/password/done/",
        auth_views.PasswordChangeDoneView.as_view(
            template_name="registration/password_change_done.html"
        ),
        name="password_change_done",
    ),
    path("healthz", core_views.healthz, name="healthz"),
    path("admin/", admin.site.urls),
    path("notices/", include("repatdesk.notices.urls")),
    path("", include("repatdesk.cases.urls")),
    path("letters/", include("repatdesk.letters.urls")),
    path("calendar/", include("repatdesk.feeds.urls")),
    path("", include("repatdesk.core.urls")),
]
