from django.urls import path

from repatdesk.notices import views

app_name = "notices"

urlpatterns = [
    path("", views.notice_list, name="list"),
    path("sync/", views.sync_history, name="sync"),
    path("<str:document_number>/", views.notice_detail, name="detail"),
    path("<str:document_number>/open-case/", views.notice_open_case, name="open_case"),
    path("<str:document_number>/link/", views.notice_link_case, name="link_case"),
    path("<str:document_number>/dismiss/", views.notice_dismiss, name="dismiss"),
    path("<str:document_number>/reopen/", views.notice_reopen, name="reopen"),
]
