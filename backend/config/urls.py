from django.contrib import admin
from django.urls import include, path, re_path
from django.views.generic import TemplateView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v2/", include("competition.urls")),
    path("api/", include("tournament.urls")),
    re_path(
        r"^(?!api/|admin/|static/|media/|ws/).*$",
        TemplateView.as_view(template_name="index.html"),
        name="spa",
    ),
]

handler404 = "config.errors.not_found"
handler500 = "config.errors.internal_error"
