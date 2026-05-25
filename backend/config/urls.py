from django.contrib import admin
from django.urls import path, include, re_path
from django.views.generic import TemplateView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("tournament.urls")),
    re_path(
        r"^(?!api/|admin/|static/|media/|ws/).*$",
        TemplateView.as_view(template_name="index.html"),
        name="spa",
    ),
]
