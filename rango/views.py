"""Pocetna stranica Smart Relay d.o.o. s kontakt obrascem."""
from django.shortcuts import redirect, render

from rango.forms import ContactForm
from rango.models import ContactMessage
from rango.obavijesti import posalji_obavijest_o_upitu
from sadrzaj import pocetna


def index(request):
    """Pocetna stranica; POST sprema upit s kontakt obrasca."""
    if request.method == "POST":
        form = ContactForm(request.POST)
        if form.is_valid():
            upit = form.save()
            posalji_obavijest_o_upitu(upit)
            # upiti stariji od 2 godine brisu se sami (politika privatnosti)
            ContactMessage.obrisi_stare()
            # PRG: nakon slanja preusmjeri, da osvjezavanje stranice ne posalje upit ponovno
            return redirect("/?poslano=1#kontakt")
    else:
        form = ContactForm()

    context = {"form": form, "poslano": request.GET.get("poslano") == "1"}
    # cijene goriva i struje, financije i novosti iz baze (aplikacija sadrzaj)
    context.update(pocetna.kontekst())
    return render(request, "rango/index.html", context)


def politika_privatnosti(request):
    """Politika privatnosti (hrvatski i engleski, isti prekidac jezika kao na pocetnoj)."""
    return render(request, "rango/politika_privatnosti.html")
