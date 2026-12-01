"""Pocetna stranica Smart Relay d.o.o. s kontakt obrascem."""
from django.shortcuts import redirect, render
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


def politika_privatnosti(request):
    """Politika privatnosti (hrvatski i engleski, isti prekidac jezika kao na pocetnoj)."""
    return render(request, "rango/politika_privatnosti.html")
