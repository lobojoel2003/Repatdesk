from django.urls import path

from repatdesk.core import views

app_name = "core"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("search/", views.search, name="search"),
    path("settings/", views.office_settings, name="settings"),
    path("settings/terms/", views.watch_terms, name="watch_terms"),
    path("settings/terms/<int:pk>/delete/", views.watch_term_delete, name="watch_term_delete"),
    path("settings/terms/rematch/", views.rematch, name="rematch"),
    path("settings/protocols/", views.protocols, name="protocols"),
    path("settings/protocols/<int:pk>/", views.protocols, name="protocol_edit"),
    path("settings/audit/", views.audit_log, name="audit"),
]
