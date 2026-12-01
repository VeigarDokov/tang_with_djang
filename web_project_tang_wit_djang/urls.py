"""URL-ovi projekta Smart Relay."""
from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

from rango import views

urlpatterns = [
    path("", views.index, name="index"),
    path("politika-privatnosti/", views.politika_privatnosti, name="politika_privatnosti"),
    path("prijava-posao/", views.prijava_posao, name="prijava_posao"),
    path("admin/", admin.site.urls),
    # prijava, upravljanje sadrzajem i korisnicke datoteke
    path("", include("sadrzaj.urls")),
    # stare adrese stare stranice vode na nove
    path("rango/login/", RedirectView.as_view(url="/prijava/", permanent=True)),
    path("rango/", RedirectView.as_view(url="/", permanent=True)),
    path("rango/index.html", RedirectView.as_view(url="/", permanent=True)),
]
