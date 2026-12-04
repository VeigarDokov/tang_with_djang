"""Korisnicko sucelje za prijavu i upravljanje sadrzajem pocetne stranice."""
import io
from decimal import Decimal
from functools import wraps

from django.contrib import messages
from django.contrib.auth import get_user_model, login, logout
from django.contrib.auth.forms import AuthenticationForm
from django.core.management import call_command
from django.db import transaction
from django.db.models import Count, Sum
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import (DatotekaForm, FinancijskaGodinaForm, NovaLozinkaForm, NoviKorisnikForm, NovostForm, OglasForm, OvlastiForm,
                    RacunZaposlenikaForm, UrediKorisnikaForm, ZaposlenikForm)
from django.utils import timezone

from rango import zastita

from . import posjeti
from rango.models import ContactMessage, PostavkeObrasca

from .models import (CijenaGoriva, CijenaStruje, Datoteka, FinancijskaGodina, Novost, OglasPosao, Ovlasti, PrijavaPosao,
                     Zaposlenik,
                     je_administrator, opis_ovlasti, prava, razina)

User = get_user_model()
from .pocetna import broj, postotak


def _na_prijavu(request):
    return redirect(f"/prijava/?next={request.path}")


def samo_osoblje(view):
    """Pristup upravljanju: barem jedan dio upravljanja (ili administrator)."""
    @wraps(view)
    def omotac(request, *args, **kwargs):
        u = request.user
        if not (u.is_authenticated and u.is_active):
            return _na_prijavu(request)
        if not prava(u)["ikakav_pristup"]:
            return redirect("sadrzaj:moje_datoteke") if u.is_staff else _na_prijavu(request)
        return view(request, *args, **kwargs)
    return omotac


def treba(dio, najmanje=Ovlasti.UREDIVANJE):
    """Pogled je dostupan samo uz zadanu razinu pristupa za dio upravljanja."""
    def dekorator(view):
        @wraps(view)
        def omotac(request, *args, **kwargs):
            u = request.user
            if not (u.is_authenticated and u.is_active):
                return _na_prijavu(request)
            if razina(u, dio) < najmanje:
                messages.error(request, "Za to nemate ovlasti. Obratite se administratoru.")
                return redirect("sadrzaj:nadzorna") if prava(u)["ikakav_pristup"] else _na_prijavu(request)
            return view(request, *args, **kwargs)
        return omotac
    return dekorator


def _odbij(request, poruka="Za to nemate ovlasti. Obratite se administratoru."):
    messages.error(request, poruka)
    return redirect("sadrzaj:nadzorna")


def _dio_za_korisnika(u):
    """Zaposlenici se vode u dijelu „Zaposleni”, ostali u „Korisnici i datoteke”."""
    return "zaposleni" if hasattr(u, "zaposlenik") else "korisnici"


def _smije_upravljati(request, cilj):
    """Smije li prijavljeni mijenjati racun cilj: nikad glavnog administratora ni sebe;
    racune s pristupom upravljanju samo administrator."""
    ja = request.user
    if cilj.is_superuser or cilj.pk == ja.pk:
        return False
    if cilj.is_staff and not je_administrator(ja):
        return False
    return True


def samo_prijavljeni(view):
    @wraps(view)
    def omotac(request, *args, **kwargs):
        if not (request.user.is_authenticated and request.user.is_active):
            return redirect(f"/prijava/?next={request.path}")
        return view(request, *args, **kwargs)
    return omotac


def _pocetna_za(korisnik):
    return "sadrzaj:nadzorna" if prava(korisnik)["ikakav_pristup"] else "sadrzaj:moje_datoteke"


def prijava(request):
    if request.user.is_authenticated and request.user.is_active:
        return redirect(_pocetna_za(request.user))
    form = AuthenticationForm(request, data=request.POST or None)
    form.fields["username"].label = "Korisničko ime"
    form.fields["password"].label = "Lozinka"
    greska = None
    if request.method == "POST":
        if form.is_valid():
            korisnik = form.get_user()
            login(request, korisnik)
            sljedeca = request.POST.get("next") or ""
            if (sljedeca and url_has_allowed_host_and_scheme(sljedeca, {request.get_host()})
                    and (prava(korisnik)["ikakav_pristup"] or not sljedeca.startswith("/upravljanje"))):
                return redirect(sljedeca)
            return redirect(_pocetna_za(korisnik))
        else:
            greska = "Pogrešno korisničko ime ili lozinka."
    return render(request, "sadrzaj/prijava.html",
                  {"form": form, "greska": greska, "next": request.GET.get("next", "")})


@require_POST
def odjava(request):
    logout(request)
    return redirect("/")


def _eur(v):
    return f"{broj(v, 2, 'hr')} €"


@samo_osoblje
def nadzorna(request):
    ContactMessage.obrisi_stare()  # rok cuvanja upita iz politike privatnosti
    PrijavaPosao.obrisi_stare()  # prijave za posao cuvaju se najdulje 6 mjeseci
    p = prava(request.user)
    godine = list(FinancijskaGodina.objects.order_by("godina"))
    redovi = []
    for i, g in enumerate(godine):
        pr = godine[i - 1] if i else None
        rast = None
        if pr and pr.prihodi > 0:
            rast = (g.prihodi - pr.prihodi) / pr.prihodi * 100
        redovi.append({"o": g, "prihodi": _eur(g.prihodi), "rashodi": _eur(g.rashodi), "dobit": _eur(g.dobit),
                       "gubitak": g.dobit < 0,
                       "marza": "–" if g.marza is None else f"{broj(g.marza, 1, 'hr')} %",
                       "rast": "–" if rast is None else postotak(rast, "hr"), "pad": rast is not None and rast < 0})
    redovi.reverse()
    gorivo = [CijenaGoriva.objects.filter(vrsta=v).first() for v, _ in CijenaGoriva.VRSTE]
    korisnici = []
    if p["korisnici"]:
        korisnici = list(User.objects.filter(zaposlenik__isnull=True).select_related("ovlasti").annotate(
            br_datoteka=Count("datoteke")).order_by("-is_superuser", "-is_staff", "username"))
        for k in korisnici:
            k.ovl_oznaka, k.ovl_klasa, k.ovl_detalj = opis_ovlasti(k)
            k.smije_urediti = _smije_upravljati(request, k)
    return render(request, "sadrzaj/nadzorna.html", {
        "p": p,
        "financije": redovi if p["financije"] else [],
        "novosti": Novost.objects.all() if p["novosti"] else [],
        "gorivo": [g for g in gorivo if g] if p["cijene"] else [],
        "struja": CijenaStruje.objects.first() if p["cijene"] else None,
        "upiti": ContactMessage.objects.all()[:100] if p["upiti"] else [],
        "obrazac": zastita.pregled() if p["upiti"] else None,
        "oglasi": OglasPosao.objects.annotate(br_prijava=Count("prijave")) if p["karijera"] else [],
        "prijave": PrijavaPosao.objects.select_related("oglas")[:200] if p["karijera"] else [],
        "zaposleni": _zaposleni_pregled() if p["zaposleni"] else None,
        "korisnici": korisnici,
        "posjeti": posjeti.statistika(request.GET.get("posjeti")) if p["posjeti"] else None,
    })


def _uredi(request, form_class, instanca, predlozak, poruka):
    form = form_class(request.POST or None, instance=instanca)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, poruka)
        return redirect("sadrzaj:nadzorna")
    return render(request, predlozak, {"form": form, "objekt": instanca})


def _zaposleni_pregled():
    svi = list(Zaposlenik.objects.select_related("korisnik").annotate(br_datoteka=Count("korisnik__datoteke")))
    aktivni = [z for z in svi if z.aktivan()]
    for z in svi:
        z.placa_tekst = _eur(z.bruto_placa)
        z.neto_tekst = _eur(z.neto_placa) if z.neto_placa is not None else "–"
        z.trosak_tekst = _eur(z.trosak_poslodavca) if z.trosak_poslodavca is not None else "–"
    nepuno = sum(1 for z in aktivni if z.nepuno)
    zbroj = {}
    for polje in ("neto_placa", "bruto_placa", "trosak_poslodavca"):
        vrijednosti = [getattr(z, polje) for z in aktivni]
        zbroj[polje] = _eur(sum((v for v in vrijednosti if v is not None), Decimal("0")))
        zbroj[polje + "_nedostaje"] = sum(1 for v in vrijednosti if v is None)
    return {"aktivni": aktivni, "bivsi": [z for z in svi if not z.aktivan()],
            "puno": len(aktivni) - nepuno, "nepuno": nepuno, "ukupno": len(aktivni), "zbroj": zbroj}


@treba("financije")
def financije_uredi(request, pk=None):
    g = get_object_or_404(FinancijskaGodina, pk=pk) if pk else None
    return _uredi(request, FinancijskaGodinaForm, g, "sadrzaj/financije_form.html",
                  "Financijska godina je spremljena. Stranica je odmah ažurirana.")


@treba("karijera")
def oglas_uredi(request, pk=None):
    o = get_object_or_404(OglasPosao, pk=pk) if pk else None
    form = OglasForm(request.POST or None, instance=o)
    if request.method == "POST" and form.is_valid():
        oglas = form.save()
        messages.success(request, "Oglas je spremljen." + (" Prikazuje se na stranici." if oglas.otvoren else
                                                           " Zatvoren je i ne prikazuje se na stranici."))
        return redirect(reverse("sadrzaj:nadzorna") + "#h-karijera")
    return render(request, "sadrzaj/oglas_form.html", {"form": form, "objekt": o})


@treba("novosti")
def novost_uredi(request, pk=None):
    n = get_object_or_404(Novost, pk=pk) if pk else None
    return _uredi(request, NovostForm, n, "sadrzaj/novost_form.html",
                  "Novost je spremljena." + (" Prikazuje se na stranici." if request.POST.get("objavljeno") else
                                             " Nije objavljena na stranici."))


@samo_osoblje
def obrisi(request, vrsta, pk):
    model = {"financije": FinancijskaGodina, "novost": Novost, "datoteka": Datoteka, "korisnik": User,
             "upit": ContactMessage, "oglas": OglasPosao, "prijava": PrijavaPosao}.get(vrsta)
    if model is None:
        raise Http404
    o = get_object_or_404(model, pk=pk)
    if vrsta == "korisnik":
        # glavnog administratora i vlastiti racun nije moguce obrisati; racune s pristupom samo administrator
        if not _smije_upravljati(request, o):
            raise Http404
        dio = _dio_za_korisnika(o)
    elif vrsta == "datoteka":
        dio = _dio_za_korisnika(o.korisnik)
    else:
        dio = {"financije": "financije", "novost": "novosti", "upit": "upiti", "oglas": "karijera",
               "prijava": "karijera"}[vrsta]
    if razina(request.user, dio) < Ovlasti.UREDIVANJE:
        return _odbij(request)
    natrag = (redirect("sadrzaj:korisnik", o.korisnik_id) if vrsta == "datoteka"
              else redirect(reverse("sadrzaj:nadzorna") + "#h-upiti") if vrsta == "upit"
              else redirect(reverse("sadrzaj:nadzorna") + "#h-karijera") if vrsta in ("oglas", "prijava")
              else redirect(reverse("sadrzaj:nadzorna") + "#h-zap") if vrsta == "korisnik" and hasattr(o, "zaposlenik")
              else redirect(reverse("sadrzaj:nadzorna") + "#h-kor") if vrsta == "korisnik"
              else redirect("sadrzaj:nadzorna"))
    if request.method == "POST":
        opis = o.get_username() if vrsta == "korisnik" else str(o)
        o.delete()
        messages.success(request, f"Obrisano: {opis}.")
        return natrag
    return render(request, "sadrzaj/potvrda_brisanja.html", {"objekt": o, "vrsta": vrsta, "natrag": natrag.url})


@treba("cijene")
@require_POST
def osvjezi(request):
    izlaz = io.StringIO()
    try:
        call_command("osvjezi_cijene", stdout=izlaz)
        messages.success(request, "Cijene su osvježene. " + izlaz.getvalue().replace("\n", " "))
    except Exception as exc:  # noqa: BLE001
        messages.error(request, f"Osvježavanje nije uspjelo: {exc}")
    return redirect("sadrzaj:nadzorna")



# ---------- korisnici i njihove datoteke (administrator) ----------

@treba("korisnici")
def korisnik_novi(request):
    form = NoviKorisnikForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        u = form.save()
        messages.success(request, f"Korisnik „{u.get_username()}” je dodan. Sada mu možete dodati datoteke.")
        return redirect("sadrzaj:korisnik", u.pk)
    return render(request, "sadrzaj/korisnik_novi.html", {"form": form})


def _ovlasti_form(request, u, akcija):
    """Obrazac „Ovlasti” – samo za administratora i nikad za sebe ni za glavnog administratora."""
    if not je_administrator(request.user) or u.is_superuser or u.pk == request.user.pk:
        return None
    o = Ovlasti.objects.filter(korisnik=u).first() or Ovlasti(
        korisnik=u, uloga=Ovlasti.ADMINISTRATOR if u.is_staff else Ovlasti.KORISNIK)
    return OvlastiForm(request.POST if akcija == "ovlasti" else None, instance=o, prefix="o")


def _spremi_ovlasti(request, form):
    o = form.save()
    poruka = {Ovlasti.KORISNIK: "Korisnik sada vidi samo svoje datoteke.",
              Ovlasti.ADMINISTRATOR: "Korisnik je sada administrator.",
              Ovlasti.PRILAGODENO: "Korisnik sada ima pristup odabranim dijelovima upravljanja."}[o.uloga]
    messages.success(request, "Ovlasti su spremljene. " + poruka)


@treba("korisnici", Ovlasti.PREGLED)
def korisnik(request, pk):
    u = get_object_or_404(User, pk=pk)
    if hasattr(u, "zaposlenik"):
        return redirect("sadrzaj:zaposlenik", u.zaposlenik.pk)
    if not _smije_upravljati(request, u):
        raise Http404
    akcija = request.POST.get("akcija") if request.method == "POST" else None
    ureduje = razina(request.user, "korisnici") >= Ovlasti.UREDIVANJE
    if akcija and akcija != "ovlasti" and not ureduje:
        return _odbij(request)
    podaci_form = UrediKorisnikaForm(request.POST if akcija == "podaci" else None, instance=u, prefix="p")
    lozinka_form = NovaLozinkaForm(u, request.POST if akcija == "lozinka" else None, prefix="l")
    datoteka_form = DatotekaForm(request.POST if akcija == "datoteka" else None,
                                 request.FILES if akcija == "datoteka" else None, prefix="d")
    ovlasti_form = _ovlasti_form(request, u, akcija)
    if akcija == "ovlasti":
        if ovlasti_form is None:
            return _odbij(request, "Ovlasti dodjeljuje samo administrator.")
        if ovlasti_form.is_valid():
            _spremi_ovlasti(request, ovlasti_form)
            return redirect("sadrzaj:korisnik", u.pk)
    if akcija == "podaci" and podaci_form.is_valid():
        podaci_form.save()
        messages.success(request, "Podaci korisnika su spremljeni.")
        return redirect("sadrzaj:korisnik", u.pk)
    if akcija == "lozinka" and lozinka_form.is_valid():
        lozinka_form.save()
        messages.success(request, "Lozinka je promijenjena. Javite korisniku novu lozinku osobno ili telefonom.")
        return redirect("sadrzaj:korisnik", u.pk)
    if akcija == "datoteka" and datoteka_form.is_valid():
        d = datoteka_form.save(commit=False)
        d.korisnik = u
        d.save()
        messages.success(request, f"Datoteka „{d.prikazni_naziv}” je dodana. Korisnik je vidi nakon prijave.")
        return redirect("sadrzaj:korisnik", u.pk)
    datoteke = u.datoteke.all()
    oznaka, klasa, detalj = opis_ovlasti(u)
    return render(request, "sadrzaj/korisnik.html", {
        "k": u, "podaci_form": podaci_form, "lozinka_form": lozinka_form, "datoteka_form": datoteka_form,
        "ovlasti_form": ovlasti_form, "ureduje": ureduje, "ovl": {"oznaka": oznaka, "klasa": klasa, "detalj": detalj},
        "datoteke": datoteke, "ukupno": datoteke.aggregate(s=Sum("velicina"))["s"] or 0,
    })


# ---------- zaposlenici (administrator) ----------

@treba("zaposleni_osjetljivo")
@treba("zaposleni")
def zaposlenik_novi(request):
    racun_form = RacunZaposlenikaForm(request.POST or None, prefix="r")
    podaci_form = ZaposlenikForm(request.POST or None, request.FILES or None, prefix="z")
    datoteka_form = DatotekaForm(request.POST or None, request.FILES or None, prefix="d") \
        if request.FILES.get("d-datoteka") else None
    if request.method == "POST":
        ok = racun_form.is_valid() & podaci_form.is_valid() & (datoteka_form is None or datoteka_form.is_valid())
        if ok:
            with transaction.atomic():
                u = racun_form.save(commit=False)
                z = podaci_form.spremi(u)
                if datoteka_form is not None:
                    d = datoteka_form.save(commit=False)
                    d.korisnik = u
                    d.save()
            messages.success(request, f"Zaposlenik {z.ime_prezime} je dodan (korisničko ime „{u.get_username()}”).")
            return redirect("sadrzaj:zaposlenik", z.pk)
    return render(request, "sadrzaj/zaposlenik_novi.html", {
        "racun_form": racun_form, "form": podaci_form,
        "datoteka_form": datoteka_form or DatotekaForm(prefix="d")})


@treba("zaposleni", Ovlasti.PREGLED)
def zaposlenik(request, pk):
    z = get_object_or_404(Zaposlenik.objects.select_related("korisnik"), pk=pk)
    u = z.korisnik
    ja = request.user
    akcija = request.POST.get("akcija") if request.method == "POST" else None
    ureduje = razina(ja, "zaposleni") >= Ovlasti.UREDIVANJE
    osjetljivo = razina(ja, "zaposleni_osjetljivo")
    # lozinku i racun zaposlenika s pristupom upravljanju (ili vlastiti) mijenja samo administrator
    racun_ok = _smije_upravljati(request, u)
    if akcija and akcija != "ovlasti" and (not ureduje or (akcija == "lozinka" and not racun_ok)):
        return _odbij(request)
    podaci_form = ZaposlenikForm(request.POST if akcija == "podaci" else None, instance=z, prefix="z",
                                 osjetljivo=osjetljivo >= Ovlasti.UREDIVANJE)
    lozinka_form = NovaLozinkaForm(u, request.POST if akcija == "lozinka" else None, prefix="l")
    datoteka_form = DatotekaForm(request.POST if akcija == "datoteka" else None,
                                 request.FILES if akcija == "datoteka" else None, prefix="d")
    ovlasti_form = _ovlasti_form(request, u, akcija)
    if akcija == "ovlasti":
        if ovlasti_form is None:
            return _odbij(request, "Ovlasti dodjeljuje samo administrator.")
        if ovlasti_form.is_valid():
            _spremi_ovlasti(request, ovlasti_form)
            return redirect("sadrzaj:zaposlenik", z.pk)
    if akcija == "podaci" and podaci_form.is_valid():
        if not racun_ok:
            # vlastiti racun ili administrator: podaci zaposlenika da, ali ne iskljucivanje racuna
            podaci_form.cleaned_data["racun_aktivan"] = u.is_active
        podaci_form.spremi(u)
        messages.success(request, "Podaci zaposlenika su spremljeni. Broj zaposlenih na stranici je ažuriran.")
        return redirect("sadrzaj:zaposlenik", z.pk)
    if akcija == "lozinka" and lozinka_form.is_valid():
        lozinka_form.save()
        messages.success(request, "Lozinka je postavljena. Javite je radniku osobno ili telefonom.")
        return redirect("sadrzaj:zaposlenik", z.pk)
    if akcija == "datoteka" and datoteka_form.is_valid():
        d = datoteka_form.save(commit=False)
        d.korisnik = u
        d.save()
        messages.success(request, f"Datoteka „{d.prikazni_naziv}” je dodana. Radnik je vidi nakon prijave.")
        return redirect("sadrzaj:zaposlenik", z.pk)
    datoteke = u.datoteke.all()
    oznaka, klasa, detalj = opis_ovlasti(u)
    return render(request, "sadrzaj/zaposlenik.html", {
        "z": z, "k": u, "form": podaci_form, "lozinka_form": lozinka_form, "datoteka_form": datoteka_form,
        "ovlasti_form": ovlasti_form, "ureduje": ureduje, "osjetljivo": osjetljivo, "racun_ok": racun_ok,
        "ovl": {"oznaka": oznaka, "klasa": klasa, "detalj": detalj},
        "datoteke": datoteke, "placa": _eur(z.bruto_placa),
        "neto": _eur(z.neto_placa) if z.neto_placa is not None else "",
        "trosak": _eur(z.trosak_poslodavca) if z.trosak_poslodavca is not None else "",
    })


# ---------- korisnicka strana ----------

@samo_prijavljeni
def moje_datoteke(request):
    return render(request, "sadrzaj/moje_datoteke.html", {"datoteke": request.user.datoteke.all()})


@samo_prijavljeni
def preuzmi(request, pk):
    d = get_object_or_404(Datoteka, pk=pk)
    if d.korisnik_id != request.user.pk and not razina(request.user, _dio_za_korisnika(d.korisnik)):
        raise Http404
    try:
        f = d.datoteka.open("rb")
    except (FileNotFoundError, OSError):
        raise Http404("Datoteka nije pronađena na poslužitelju.")
    return FileResponse(f, as_attachment=True, filename=d.ime_datoteke)


@treba("upiti")
@require_POST
def obrazac_prekidac(request):
    """Prekidac (kill switch) za kontakt obrazac na pocetnoj stranici."""
    postavke = PostavkeObrasca.trenutne()
    postavke.ukljucen = request.POST.get("ukljuci") == "1"
    postavke.promijenio = request.user.get_full_name() or request.user.get_username()
    postavke.promijenjeno = timezone.now()
    postavke.save(update_fields=["ukljucen", "promijenio", "promijenjeno"])
    if postavke.ukljucen:
        messages.success(request, "Kontakt obrazac je ponovno uključen – posjetitelji mogu slati upite.")
    else:
        messages.success(request, "Kontakt obrazac je isključen. Posjetitelji vide poruku da upit pošalju e-poštom.")
    return redirect(reverse("sadrzaj:nadzorna") + "#h-upiti")
