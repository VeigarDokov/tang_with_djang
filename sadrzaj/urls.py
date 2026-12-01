from django.urls import path

from . import portal

app_name = "sadrzaj"

urlpatterns = [
    path("prijava/", portal.prijava, name="prijava"),
    path("odjava/", portal.odjava, name="odjava"),
    path("upravljanje/", portal.nadzorna, name="nadzorna"),
    path("upravljanje/osvjezi-cijene/", portal.osvjezi, name="osvjezi"),
    path("upravljanje/obrazac/", portal.obrazac_prekidac, name="obrazac_prekidac"),
    path("upravljanje/zaposleni/novi/", portal.zaposlenik_novi, name="zaposlenik_novi"),
    path("upravljanje/zaposleni/<int:pk>/", portal.zaposlenik, name="zaposlenik"),
    path("upravljanje/financije/nova/", portal.financije_uredi, name="financije_nova"),
    path("upravljanje/financije/<int:pk>/", portal.financije_uredi, name="financije_uredi"),
    path("upravljanje/karijera/oglas/novi/", portal.oglas_uredi, name="oglas_novi"),
    path("upravljanje/karijera/oglas/<int:pk>/", portal.oglas_uredi, name="oglas_uredi"),
    path("upravljanje/novosti/nova/", portal.novost_uredi, name="novost_nova"),
    path("upravljanje/novosti/<int:pk>/", portal.novost_uredi, name="novost_uredi"),
    path("upravljanje/korisnici/novi/", portal.korisnik_novi, name="korisnik_novi"),
    path("upravljanje/korisnici/<int:pk>/", portal.korisnik, name="korisnik"),
    path("moje-datoteke/", portal.moje_datoteke, name="moje_datoteke"),
    path("moje-datoteke/<int:pk>/preuzmi/", portal.preuzmi, name="preuzmi"),
    path("upravljanje/<str:vrsta>/<int:pk>/obrisi/", portal.obrisi, name="obrisi"),
]
