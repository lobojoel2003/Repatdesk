from django.urls import path

from repatdesk.feeds import views

app_name = "feeds"

urlpatterns = [
    path("", views.feed_settings, name="settings"),
    path("regenerate/", views.feed_regenerate, name="regenerate"),
    path("<str:token>.ics", views.feed_ics, name="ics"),
]
