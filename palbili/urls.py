from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.shortcuts import redirect, render
from django.urls import include, path, re_path
from django.views.static import serve


def custom_403(request, exception=None):
    return render(request, "403.html", status=403)


def custom_404(request, exception=None):
    return render(request, "404.html", status=404)


def custom_500(request):
    return render(request, "500.html", status=500)


handler403 = "palbili.urls.custom_403"
handler404 = "palbili.urls.custom_404"
handler500 = "palbili.urls.custom_500"

urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("", lambda request: redirect("dashboard")),
    path("", include("accounts.urls")),
    path("", include("orders.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
else:
    # Serve local static and uploaded media files when DEBUG=False (for local demo)
    urlpatterns += [
        re_path(
            r"^static/(?P<path>.*)$",
            serve,
            {"document_root": settings.BASE_DIR / "static"},
        ),
        re_path(r"^media/(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT}),
    ]
