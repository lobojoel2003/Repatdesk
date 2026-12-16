from django.urls import path

from repatdesk.letters import views

app_name = "letters"

urlpatterns = [
    path("compose/", views.compose, name="compose"),
    path("templates/", views.TemplateListView.as_view(), name="template_list"),
    path("templates/new/", views.TemplateCreateView.as_view(), name="template_create"),
    path("templates/<slug:slug>/edit/", views.TemplateUpdateView.as_view(), name="template_update"),
]
