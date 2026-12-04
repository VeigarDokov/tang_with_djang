"""Alatna traka portala: odjeljci upravljanja koje prijavljeni korisnik smije vidjeti."""
from django.urls import reverse

from .models import prava

# (dio ovlasti, id naslova odjeljka u upravljanju, naziv u traci) – redoslijed kao na stranici
ODJELJCI = [
    ("posjeti", "h-posjeti", "Posjeti"),
    ("upiti", "h-upiti", "Upiti"),
    ("korisnici", "h-kor", "Korisnici"),
    ("zaposleni", "h-zap", "Zaposleni"),
    ("karijera", "h-karijera", "Karijera"),
    ("financije", "h-fin", "Financije"),
    ("novosti", "h-nov", "Novosti"),
    ("cijene", "h-cij", "Cijene"),
]


def alatna_traka(request):
    korisnik = getattr(request, "user", None)
    if not (korisnik and korisnik.is_authenticated and korisnik.is_staff):
        return {}
    p = prava(korisnik)
    nadzorna = reverse("sadrzaj:nadzorna")
    osnova = "" if request.path == nadzorna else nadzorna
    traka = [{"href": f"{osnova}#{sidro}", "sidro": sidro, "naziv": naziv} for dio, sidro, naziv in ODJELJCI if p.get(dio)]
    # s jednim odjeljkom traka nema smisla
    return {"sr_traka": traka if len(traka) > 1 else []}


def prijavljeni(request):
    """Ime prijavljenog korisnika za zaglavlje javnih stranica: ime i prezime bez tvrtke
    (tvrtka se sprema iza " · " u prezimenu); bez imena korisnicko ime."""
    korisnik = getattr(request, "user", None)
    if not (korisnik and korisnik.is_authenticated):
        return {}
    prezime = (korisnik.last_name or "").split("·")[0].strip()
    ime = " ".join(x for x in ((korisnik.first_name or "").strip(), prezime) if x)
    return {"sr_ime": ime or korisnik.get_username()}
