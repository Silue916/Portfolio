import re

from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve as static_serve
from django_otp.admin import OTPAdminSite

# L'admin exige un second facteur (2FA) en plus du mot de passe.
admin.site.__class__ = OTPAdminSite


def media(request, path):
    """Sert les fichiers téléversés, même hors DEBUG (ex. photo de profil sur Render)."""
    return static_serve(request, path, document_root=settings.MEDIA_ROOT)


def app_icon(name):
    """Sert une icône de l'app à la racine, même hors DEBUG (ex. favicon)."""

    def view(request):
        return static_serve(
            request, name, document_root=settings.BASE_DIR / "static" / "portfolio"
        )

    return view


urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("portfolio.urls")),
]

urlpatterns += [
    path("favicon.ico", app_icon("favicon.ico")),
    path("apple-touch-icon.png", app_icon("apple-touch-icon.png")),
    path("apple-touch-icon-precomposed.png", app_icon("apple-touch-icon-precomposed.png")),
]

if settings.MEDIA_URL:
    urlpatterns += [
        re_path(
            rf"^{re.escape(settings.MEDIA_URL.lstrip('/'))}(?P<path>.*)$",
            media,
        ),
    ]
