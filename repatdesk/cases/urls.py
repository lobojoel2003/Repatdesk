from django.urls import path

from repatdesk.cases import views

app_name = "cases"

urlpatterns = [
    path("cases/", views.CaseListView.as_view(), name="case_list"),
    path("cases/new/", views.CaseCreateView.as_view(), name="case_create"),
    path("cases/<str:reference>/", views.CaseDetailView.as_view(), name="case_detail"),
    path("cases/<str:reference>/edit/", views.CaseUpdateView.as_view(), name="case_update"),
    path("cases/<str:reference>/dates/add/", views.deadline_add, name="deadline_add"),
    path("dates/", views.deadline_list, name="deadline_list"),
    path("dates/<int:pk>/toggle/", views.deadline_toggle, name="deadline_toggle"),
    path("dates/<int:pk>/delete/", views.deadline_delete, name="deadline_delete"),
    path("institutions/", views.InstitutionListView.as_view(), name="institution_list"),
    path("institutions/new/", views.InstitutionCreateView.as_view(), name="institution_create"),
    path(
        "institutions/<int:pk>/", views.InstitutionDetailView.as_view(), name="institution_detail"
    ),
    path(
        "institutions/<int:pk>/edit/",
        views.InstitutionUpdateView.as_view(),
        name="institution_update",
    ),
    path(
        "institutions/<int:institution>/contacts/new/",
        views.ContactCreateView.as_view(),
        name="contact_create",
    ),
    path("contacts/<int:pk>/edit/", views.ContactUpdateView.as_view(), name="contact_update"),
    path("letters/new/", views.CorrespondenceCreateView.as_view(), name="correspondence_create"),
    path(
        "letters/<int:pk>/", views.CorrespondenceDetailView.as_view(), name="correspondence_detail"
    ),
    path(
        "letters/<int:pk>/edit/",
        views.CorrespondenceUpdateView.as_view(),
        name="correspondence_update",
    ),
    path("letters/<int:pk>/docx/", views.correspondence_docx, name="correspondence_docx"),
    path("meetings/new/", views.MeetingCreateView.as_view(), name="meeting_create"),
    path("meetings/<int:pk>/", views.MeetingDetailView.as_view(), name="meeting_detail"),
    path("meetings/<int:pk>/edit/", views.MeetingUpdateView.as_view(), name="meeting_update"),
    path("decisions/new/", views.DecisionCreateView.as_view(), name="decision_create"),
    path("decisions/<int:pk>/edit/", views.DecisionUpdateView.as_view(), name="decision_update"),
    path("documents/upload/", views.document_upload, name="document_upload"),
    path("documents/<int:pk>/download/", views.document_download, name="document_download"),
    path("documents/<int:pk>/delete/", views.document_delete, name="document_delete"),
]
