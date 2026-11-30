"""Pocetna stranica Smart Relay d.o.o. s kontakt obrascem."""
from django.shortcuts import redirect, render

from rango.forms import ContactForm
from rango import zastita
from rango.models import ContactMessage, PostavkeObrasca
from rango.obavijesti import posalji_obavijest_o_upitu
from sadrzaj import pocetna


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

    context = {"form": form, "poslano": request.GET.get("poslano") == "1", "odbijeno": odbijeno,
               "obrazac_token": zastita.token(), "obrazac_iskljucen": not PostavkeObrasca.trenutne().ukljucen}
    # cijene goriva i struje, financije i novosti iz baze (aplikacija sadrzaj)
    context.update(pocetna.kontekst())
    return render(request, "rango/index.html", context)


def politika_privatnosti(request):
    """Politika privatnosti (hrvatski i engleski, isti prekidac jezika kao na pocetnoj)."""
    return render(request, "rango/politika_privatnosti.html")
