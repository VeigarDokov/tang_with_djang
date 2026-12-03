"""Pocetna stranica Smart Relay d.o.o. s kontakt obrascem."""
import os

from django.conf import settings
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.cache import cache_page
from django.views.decorators.http import require_POST

from rango.forms import ContactForm, PrijavaPosaoForm
from rango import zastita
from rango.models import ContactMessage, PostavkeObrasca
from rango.obavijesti import posalji_obavijest_o_prijavi, posalji_obavijest_o_upitu
from sadrzaj import pocetna
from sadrzaj.models import PrijavaPosao


def index(request):
    """Pocetna stranica; POST sprema upit s kontakt obrasca (uz zastitu od spama, rango/zastita.py)."""
    odbijeno = None
    if request.method == "POST":
        form = ContactForm(request.POST)
        dopusteno, kljuc, tiho = zastita.provjeri(request)
        if tiho:
            # program (bot): uobicajena potvrda, ali nista se ne sprema i ne salje
            return redirect("/?poslano=1#kontakt")
        if not dopusteno:
            odbijeno = zastita.PORUKE[kljuc]
        elif form.is_valid():
            upit = form.save()
            zastita.zabiljezi_prihvacen(request)
            posalji_obavijest_o_upitu(upit)
            # upiti stariji od 2 godine brisu se sami (politika privatnosti)
            ContactMessage.obrisi_stare()
            # PRG: nakon slanja preusmjeri, da osvjezavanje stranice ne posalje upit ponovno
            return redirect("/?poslano=1#kontakt")
    else:
        form = ContactForm()

    return _prikazi(request, {"form": form, "odbijeno": odbijeno})


def _prikazi(request, ctx):
    """Pocetna stranica s kontekstom za oba obrasca (upit i prijava za posao)."""
    context = {"form": ContactForm(), "poslano": request.GET.get("poslano") == "1",
               "prijava_poslana": request.GET.get("prijava") == "1", "prijava_form": None,
               "obrazac_token": zastita.token(), "obrazac_iskljucen": not PostavkeObrasca.trenutne().ukljucen}
    context.update(ctx)
    # cijene goriva i struje, financije, novosti i oglasi iz baze (aplikacija sadrzaj)
    context.update(pocetna.kontekst())
    return render(request, "rango/index.html", context)


@require_POST
def prijava_posao(request):
    """Prijava za posao iz sekcije Karijera – ista zastita od spama i isti prekidac kao kontakt obrazac."""
    sidro = "#karijera-en" if request.POST.get("jezik") == "en" else "#karijera"
    form = PrijavaPosaoForm(request.POST)
    dopusteno, kljuc, tiho = zastita.provjeri(request)
    if tiho:
        return redirect("/?prijava=1" + sidro)
    if not dopusteno:
        return _prikazi(request, {"prijava_form": form, "prijava_odbijeno": zastita.PORUKE[kljuc], "prijava_otvori": True})
    if not form.is_valid():
        return _prikazi(request, {"prijava_form": form, "prijava_otvori": True})
    prijava = form.save()
    zastita.zabiljezi_prihvacen(request)
    posalji_obavijest_o_prijavi(prijava)
    PrijavaPosao.obrisi_stare()  # prijave starije od 6 mjeseci (politika privatnosti)
    return redirect("/?prijava=1" + sidro)


def elektroinstalacije(request):
    """Podstranica Elektroinstalacije: isto zaglavlje, traka s cijenama i podnozje kao pocetna."""
    return render(request, "rango/elektroinstalacije.html", pocetna.kontekst())


def politika_privatnosti(request):
    """Politika privatnosti (hrvatski i engleski, isti prekidac jezika kao na pocetnoj)."""
    return render(request, "rango/politika_privatnosti.html")


# Stranice koje trazilice ne trebaju indeksirati (prijava, portal, administracija)
ZABRANJENO_TRAZILICAMA = ["/admin/", "/prijava/", "/odjava/", "/upravljanje/", "/moje-datoteke/", "/prijava-posao/"]
# Javne stranice za kartu stranice (sitemap.xml): adresa, ucestalost promjena, prioritet
JAVNE_STRANICE = [("/", "weekly", "1.0"), ("/elektroinstalacije/", "monthly", "0.9"), ("/politika-privatnosti/", "yearly", "0.3")]


@cache_page(60 * 60)
def robots_txt(request):
    """Upute trazilicama: sto smiju indeksirati i gdje je karta stranice."""
    redovi = ["User-agent: *"] + [f"Disallow: {p}" for p in ZABRANJENO_TRAZILICAMA]
    redovi += ["", f"Sitemap: {settings.SR_SITE_URL}/sitemap.xml", ""]
    return HttpResponse("\n".join(redovi), content_type="text/plain; charset=utf-8")


@cache_page(60 * 60)
def sitemap_xml(request):
    """Karta stranice za Google i druge trazilice."""
    stavke = "".join(
        f"<url><loc>{settings.SR_SITE_URL}{p}</loc><changefreq>{f}</changefreq><priority>{pr}</priority></url>"
        for p, f, pr in JAVNE_STRANICE)
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n'
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + stavke + "</urlset>\n")
    return HttpResponse(xml, content_type="application/xml; charset=utf-8")


@cache_page(60 * 60 * 24)
def favicon(request):
    """Ikona stranice na /favicon.ico (Google je prikazuje uz naziv u rezultatima pretrage)."""
    from django.contrib.staticfiles import finders
    from django.http import FileResponse, Http404
    put = finders.find("smart_relay/ikone/favicon.ico")
    if not put:
        put = os.path.join(settings.STATIC_ROOT or "", "smart_relay", "ikone", "favicon.ico")
        if not os.path.exists(put):
            raise Http404
    return FileResponse(open(put, "rb"), content_type="image/x-icon")
