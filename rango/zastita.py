"""Zastita kontakt obrasca od automatiziranog slanja (spama).

Ista pravila vrijede i za spremanje u bazu i za slanje e-poste: upit koji ne prode provjere
ne sprema se i ne salje, pa se baza ne moze tiho napuniti, a e-posta ne moze zagusiti.

Pravila:
  * prekidac u /upravljanje/ – kad je obrazac iskljucen, nista se ne prima;
  * skriveno polje (zamka za botove) i najkrace vrijeme ispunjavanja obrasca;
  * najvise PO_IP_10_MIN upita u 10 minuta i PO_IP_DAN upita dnevno s iste IP adrese;
  * najvise UKUPNO_SAT upita na sat i UKUPNO_DAN upita dnevno sa svih adresa – kad se dosegne,
    obrazac privremeno odbija upite i jednom dnevno salje upozorenje na e-postu tvrtke.
"""
import datetime
import hashlib
import logging
import time

from django.conf import settings
from django.core import signing
from django.utils import timezone

from rango.models import PokusajSlanja, PostavkeObrasca

log = logging.getLogger(__name__)

NAJMANJE_SEKUNDI = 3            # brze od ovoga obrazac ispunjava samo program
NAJDULJE_SATI = 24              # obrazac otvoren dulje od ovoga treba osvjeziti
PO_IP_10_MIN = 3
PO_IP_DAN = 10
UKUPNO_SAT = 15
UKUPNO_DAN = 40
CUVANJE_POKUSAJA_DANA = 2
SOL = "smart-relay-obrazac"

PORUKE = {
    "iskljucen": {
        "hr": "Obrazac je privremeno isključen. Upit nam pošaljite e-poštom na office@smart-relay.hr.",
        "en": "The form is temporarily disabled. Please send your enquiry by e-mail to office@smart-relay.hr.",
    },
    "ip": {
        "hr": "S vaše adrese poslano je previše upita u kratkom vremenu. Pokušajte ponovno kasnije ili nam pišite na office@smart-relay.hr.",
        "en": "Too many enquiries have been sent from your address in a short time. Please try again later or e-mail us at office@smart-relay.hr.",
    },
    "ukupno": {
        "hr": "Obrazac trenutno prima previše upita. Pokušajte ponovno kasnije ili nam pišite na office@smart-relay.hr.",
        "en": "The form is currently receiving too many enquiries. Please try again later or e-mail us at office@smart-relay.hr.",
    },
    "istek": {
        "hr": "Obrazac je predugo bio otvoren. Osvježite stranicu i pošaljite upit ponovno.",
        "en": "The form has been open for too long. Please refresh the page and send your enquiry again.",
    },
}


def token():
    """Potpisano vrijeme otvaranja obrasca (skriveno polje 't')."""
    return signing.dumps(int(time.time()), salt=SOL)


def ip_sazetak(request):
    """Sazetak IP adrese posjetitelja (PythonAnywhere salje stvarnu adresu u X-Real-IP)."""
    ip = (request.META.get("HTTP_X_REAL_IP")
          or request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip()
          or request.META.get("REMOTE_ADDR", ""))
    return hashlib.sha256((settings.SECRET_KEY + "|" + ip).encode()).hexdigest()


def je_bot(post):
    """True ako je obrazac ispunio program: popunjeno skriveno polje ili poslano prebrzo. 'istek' ako je token star."""
    if post.get("web_adresa", "").strip():
        return "zamka"
    try:
        otvoren = signing.loads(post.get("t", ""), salt=SOL)
    except signing.BadSignature:
        return "token"
    proslo = time.time() - int(otvoren)
    if proslo < NAJMANJE_SEKUNDI:
        return "prebrzo"
    if proslo > NAJDULJE_SATI * 3600:
        return "istek"
    return ""


def _zabiljezi(sazetak, ishod, razlog=""):
    PokusajSlanja.objects.create(ip_sazetak=sazetak, ishod=ishod, razlog=razlog)


def ocisti_stare():
    granica = timezone.now() - datetime.timedelta(days=CUVANJE_POKUSAJA_DANA)
    PokusajSlanja.objects.filter(vrijeme__lt=granica).delete()


def provjeri(request):
    """Provjeri smije li se upit primiti. Vraca (dopusteno, kljuc_poruke, tiho).

    tiho=True znaci da je posiljatelj program: posjetitelju se prikaze uobicajena potvrda,
    ali upit se ne sprema i ne salje."""
    ocisti_stare()
    sazetak = ip_sazetak(request)
    if not PostavkeObrasca.trenutne().ukljucen:
        _zabiljezi(sazetak, PokusajSlanja.ODBIJEN, "iskljucen")
        return False, "iskljucen", False
    bot = je_bot(request.POST)
    if bot == "istek":
        _zabiljezi(sazetak, PokusajSlanja.ODBIJEN, "istek")
        return False, "istek", False
    if bot:
        _zabiljezi(sazetak, PokusajSlanja.BOT, bot)
        log.info("Obrazac: odbacen automatski upit (%s).", bot)
        return False, "", True
    sada = timezone.now()
    moji = PokusajSlanja.objects.filter(ip_sazetak=sazetak, ishod=PokusajSlanja.PRIHVACEN)
    if (moji.filter(vrijeme__gte=sada - datetime.timedelta(minutes=10)).count() >= PO_IP_10_MIN
            or moji.filter(vrijeme__gte=sada - datetime.timedelta(days=1)).count() >= PO_IP_DAN):
        _zabiljezi(sazetak, PokusajSlanja.ODBIJEN, "ip")
        return False, "ip", False
    svi = PokusajSlanja.objects.filter(ishod=PokusajSlanja.PRIHVACEN)
    if (svi.filter(vrijeme__gte=sada - datetime.timedelta(hours=1)).count() >= UKUPNO_SAT
            or svi.filter(vrijeme__gte=sada - datetime.timedelta(days=1)).count() >= UKUPNO_DAN):
        _zabiljezi(sazetak, PokusajSlanja.ODBIJEN, "ukupno")
        upozori_o_limitu()
        return False, "ukupno", False
    return True, "", False


def zabiljezi_prihvacen(request):
    _zabiljezi(ip_sazetak(request), PokusajSlanja.PRIHVACEN)


def upozori_o_limitu():
    """Jednom dnevno posalji upozorenje da je obrazac dosegnuo ograničenje."""
    from rango.obavijesti import posalji_upozorenje_o_limitu
    p = PostavkeObrasca.trenutne()
    danas = timezone.localdate()
    if p.upozorenje_poslano == danas:
        return
    p.upozorenje_poslano = danas
    p.save(update_fields=["upozorenje_poslano"])
    posalji_upozorenje_o_limitu()


def pregled():
    """Brojke za /upravljanje/: zadnjih 24 sata."""
    od = timezone.now() - datetime.timedelta(days=1)
    q = PokusajSlanja.objects.filter(vrijeme__gte=od)
    return {
        "ukljucen": PostavkeObrasca.trenutne().ukljucen,
        "postavke": PostavkeObrasca.trenutne(),
        "prihvaceno": q.filter(ishod=PokusajSlanja.PRIHVACEN).count(),
        "odbijeno": q.filter(ishod=PokusajSlanja.ODBIJEN).count(),
        "botovi": q.filter(ishod=PokusajSlanja.BOT).count(),
        "ukupno_dan": UKUPNO_DAN, "ukupno_sat": UKUPNO_SAT, "po_ip_10_min": PO_IP_10_MIN, "po_ip_dan": PO_IP_DAN,
    }
