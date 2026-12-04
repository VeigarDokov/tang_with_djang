"""Brojanje posjeta javnih stranica (vidi samo administrator u portalu).

Ne broje se: prijavljeni korisnici portala (preglednik dobiva trajnu oznaku sr_interno i nakon
odjave), uredaji oznaceni tajnom poveznicom, roboti i podatkovni centri.
IP adresa se ne sprema: iz nje se odmah odredi mjesto i drzava (lokalna baza DB-IP Lite na
posluzitelju), a za brojanje razlicitih posjetitelja u jednom danu koristi se jednosmjerni
otisak koji se brise nakon dva dana. Ostaju samo zbirni podaci (dan, stranica, mjesto, izvor,
vrsta uredaja i preglednika).
"""
import datetime
import hashlib
import hmac
import logging
import os
import re
import sys
from urllib.parse import urlparse

from django.conf import settings
from django.db.models import Count, F, Sum
from django.http import HttpResponseRedirect
from django.utils import timezone

log = logging.getLogger(__name__)

# brojanje pocinje 4. 12. 2026. u 10.04 (po hrvatskom vremenu)
POCETAK = datetime.datetime(2026, 12, 4, 10, 4)
KOLACIC = "sr_interno"
KOLACIC_TRAJANJE = 5 * 365 * 24 * 3600

# javne stranice koje se broje i njihovi nazivi u portalu
STRANICE = {"/": "Početna", "/elektroinstalacije/": "Elektroinstalacije",
            "/politika-privatnosti/": "Politika privatnosti"}

ROBOT = re.compile(
    r"bot|crawl|spider|slurp|preview|facebookexternalhit|curl|wget|python|go-http|scan|headless|monitor|"
    r"uptime|zgrab|httpclient|java/|okhttp|axios|semrush|ahrefs|petal|yandex|baidu|bytespider|gpt|claude|"
    r"censys|expanse|nmap|masscan|lighthouse|pingdom|whatsapp|telegram|skype|slack|discord|linkedinbot", re.I)
PODATKOVNI_CENTAR = re.compile(
    r"amazon|google|microsoft|digitalocean|ovh|hetzner|linode|akamai|cloudflare|oracle|alibaba|tencent|"
    r"contabo|scaleway|leaseweb|m247|choopa|vultr|datacamp|cdn77|fastly|hostinger|ionos|online s|server|"
    r"hosting|data ?cent|colocrossing|psychz|quadranet|zenlayer|packet|g-core|gcore|hurricane|cogent|"
    r"level3|limestone|netcup|stark|aeza|pfcloud|clouvider|kamatera|serverius|worldstream|ponynet|"
    r"frantech|buyvm|tzulo|ipxo|vpn|proxy|pythonanywhere", re.I)

TRAZILICE = {"google": "Google", "bing": "Bing", "duckduckgo": "DuckDuckGo", "yahoo": "Yahoo",
             "ecosia": "Ecosia", "yandex": "Yandex", "startpage": "Startpage", "brave": "Brave"}
DRUSTVENE = {"facebook": "Facebook", "fb.": "Facebook", "instagram": "Instagram", "linkedin": "LinkedIn",
             "lnkd.in": "LinkedIn", "t.co": "X (Twitter)", "twitter": "X (Twitter)", "x.com": "X (Twitter)",
             "youtube": "YouTube", "tiktok": "TikTok", "whatsapp": "WhatsApp"}
IZRAVNO = "Izravno (upisana adresa)"

DRZAVE_HR = {
    "Croatia": "Hrvatska", "Bosnia and Herzegovina": "Bosna i Hercegovina", "Slovenia": "Slovenija",
    "Serbia": "Srbija", "Montenegro": "Crna Gora", "North Macedonia": "Sjeverna Makedonija", "Germany": "Njemačka",
    "Austria": "Austrija", "Italy": "Italija", "Hungary": "Mađarska", "Switzerland": "Švicarska",
    "France": "Francuska", "The Netherlands": "Nizozemska", "Netherlands": "Nizozemska", "Belgium": "Belgija",
    "Ireland": "Irska", "United Kingdom": "Ujedinjeno Kraljevstvo", "United States": "SAD", "Canada": "Kanada",
    "Sweden": "Švedska", "Norway": "Norveška", "Denmark": "Danska", "Finland": "Finska", "Poland": "Poljska",
    "Czechia": "Češka", "Slovakia": "Slovačka", "Spain": "Španjolska", "Portugal": "Portugal",
    "Australia": "Australija", "Romania": "Rumunjska", "Bulgaria": "Bugarska", "Greece": "Grčka",
    "Turkey": "Turska", "Ukraine": "Ukrajina", "Russia": "Rusija", "Albania": "Albanija", "Kosovo": "Kosovo",
}
DANI = ["ponedjeljak", "utorak", "srijeda", "četvrtak", "petak", "subota", "nedjelja"]
MJESECI_PUNI = ["siječanj", "veljača", "ožujak", "travanj", "svibanj", "lipanj", "srpanj", "kolovoz",
                "rujan", "listopad", "studeni", "prosinac"]
MJESECI = ["sij", "velj", "ožu", "tra", "svi", "lip", "srp", "kol", "ruj", "lis", "stu", "pro"]


# ---------------------------------------------------------------- lokacija (lokalna baza, bez slanja IP-a)

_baze = {}


def _baza(ime):
    """Otvara lokalnu bazu DB-IP Lite (city.mmdb, asn.mmdb); bez baze ili paketa vraca None."""
    if ime in _baze:
        return _baze[ime]
    baza = None
    mapa = getattr(settings, "SR_GEO_DIR", "")
    put = os.path.join(mapa, ime)
    if mapa and os.path.exists(put):
        try:
            try:
                import maxminddb
            except ImportError:
                sys.path.append(os.path.join(mapa, "lib"))
                import maxminddb
            baza = maxminddb.open_database(put)
        except Exception:  # baza je pomocna: bez nje se posjet i dalje broji
            log.warning("Baza lokacija %s se ne moze otvoriti.", put, exc_info=True)
    _baze[ime] = baza
    return baza


def lokacija(ip):
    """(mjesto, drzava) na hrvatskom gdje postoji prijevod; prazno ako baze nema."""
    b = _baza("city.mmdb")
    if not b or not ip:
        return "", ""
    try:
        g = b.get(ip) or {}
    except ValueError:
        return "", ""
    drzava = (g.get("country") or {}).get("names", {}).get("en", "")
    grad = (g.get("city") or {}).get("names", {}).get("en", "")
    return grad, DRZAVE_HR.get(drzava, drzava)


def je_podatkovni_centar(ip):
    b = _baza("asn.mmdb")
    if not b or not ip:
        return False
    try:
        org = (b.get(ip) or {}).get("autonomous_system_organization", "")
    except ValueError:
        return False
    return bool(org and PODATKOVNI_CENTAR.search(org))


# ---------------------------------------------------------------- opis posjeta

def je_robot(ua):
    return not ua or "Mozilla" not in ua or bool(ROBOT.search(ua))


def uredaj(ua):
    if re.search(r"iPad|Tablet|PlayBook|Silk|Android(?!.*Mobile)", ua):
        return "Tablet"
    if re.search(r"Mobi|iPhone|iPod|Android|Windows Phone", ua):
        return "Mobitel"
    return "Računalo"


def preglednik(ua):
    for uzorak, naziv in ((r"Edg/|EdgA/|EdgiOS/", "Edge"), (r"SamsungBrowser", "Samsung Internet"),
                          (r"OPR/|Opera", "Opera"), (r"Firefox/|FxiOS/", "Firefox"),
                          (r"CriOS/|Chrome/", "Chrome"), (r"Safari/", "Safari")):
        if re.search(uzorak, ua):
            return naziv
    return "Ostali"


def izvor(referer, domacin=""):
    """Odakle je posjetitelj dosao: trazilica, drustvena mreza, druga stranica ili izravno."""
    if not referer:
        return IZRAVNO
    host = (urlparse(referer).hostname or "").lower()
    if not host:
        return IZRAVNO
    if host.endswith("smart-relay.hr") or (domacin and host == domacin.split(":")[0].lower()):
        return IZRAVNO  # prelazak s vlastite stranice nije novi izvor
    for k, naziv in TRAZILICE.items():
        if k in host:
            return naziv
    for k, naziv in DRUSTVENE.items():
        if k in host:
            return naziv
    return host[4:] if host.startswith("www.") else host


def je_trazilica(naziv):
    return naziv in TRAZILICE.values()


def otisak(ip, ua, dan):
    """Jednosmjerni otisak za brojanje razlicitih posjetitelja u jednom danu (IP se ne sprema)."""
    tekst = f"{settings.SECRET_KEY}|{dan.isoformat()}|{ip}|{ua}"
    return hashlib.sha256(tekst.encode("utf-8")).hexdigest()[:24]


def token_interno():
    """Tajni dio poveznice za oznacavanje internih uredaja bez racuna u portalu."""
    return hmac.new(settings.SECRET_KEY.encode("utf-8"), b"sr-posjeti-interno", hashlib.sha256).hexdigest()[:20]


def ip_iz(request):
    return (request.META.get("HTTP_X_REAL_IP")
            or request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip()
            or request.META.get("REMOTE_ADDR", ""))


def normaliziraj(put):
    p = (put or "").split("?")[0].split("#")[0]
    return p if p in STRANICE else None


# ---------------------------------------------------------------- spremanje

def zabiljezi(ip, ua, referer, put, vrijeme, domacin=""):
    """Broji jedan pregled javne stranice. Vraca True ako je posjet ubrojen."""
    from .models import Posjetitelj, PregledStranice
    stranica = normaliziraj(put)
    if not stranica or je_robot(ua) or je_podatkovni_centar(ip):
        return False
    lok = timezone.localtime(vrijeme) if timezone.is_aware(vrijeme) else vrijeme
    if lok.replace(tzinfo=None) < POCETAK:
        return False
    dan = lok.date()
    oti = otisak(ip, ua, dan)
    if not Posjetitelj.objects.filter(datum=dan, otisak=oti).exists():
        grad, drzava = lokacija(ip)
        Posjetitelj.objects.create(datum=dan, sat=lok.hour, otisak=oti, grad=grad, drzava=drzava,
                                   izvor=izvor(referer, domacin), uredaj=uredaj(ua), preglednik=preglednik(ua))
        # otisci stariji od dva dana vise nisu potrebni
        Posjetitelj.objects.filter(datum__lt=dan - datetime.timedelta(days=1)).exclude(otisak="").update(otisak="")
    red, novi = PregledStranice.objects.get_or_create(datum=dan, stranica=stranica, defaults={"broj": 1})
    if not novi:
        PregledStranice.objects.filter(pk=red.pk).update(broj=F("broj") + 1)
    return True


class BrojacPosjeta:
    """Middleware: broji posjete javnim stranicama i oznacava interne preglednike."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        token = request.GET.get("interno")
        if token and request.method == "GET" and hmac.compare_digest(token, token_interno()):
            odgovor = HttpResponseRedirect(request.path)
            self._oznaci(odgovor)
            return odgovor
        odgovor = self.get_response(request)
        try:
            prijavljen = getattr(request, "user", None) is not None and request.user.is_authenticated
            if prijavljen and request.COOKIES.get(KOLACIC) != "1":
                self._oznaci(odgovor)
            elif (not prijavljen and request.COOKIES.get(KOLACIC) != "1" and request.method == "GET"
                  and odgovor.status_code == 200 and normaliziraj(request.path)
                  and "text/html" in odgovor.get("Content-Type", "")
                  and request.headers.get("Sec-Purpose", "") != "prefetch"):
                zabiljezi(ip_iz(request), request.META.get("HTTP_USER_AGENT", ""),
                          request.META.get("HTTP_REFERER", ""), request.path, timezone.now(), request.get_host())
        except Exception:  # brojanje nikad ne smije srusiti stranicu
            log.warning("Posjet nije zabiljezen.", exc_info=True)
        return odgovor

    @staticmethod
    def _oznaci(odgovor):
        odgovor.set_cookie(KOLACIC, "1", max_age=KOLACIC_TRAJANJE, httponly=True, samesite="Lax",
                           secure=not settings.DEBUG)


# ---------------------------------------------------------------- pregled u portalu

RAZDOBLJA = [("danas", "Danas"), ("7", "7 dana"), ("30", "30 dana"), ("12", "12 mjeseci"),
             ("pocetak", "Od 4. 12. 2026.")]


def _datum(d):
    return f"{d.day}. {d.month}. {d.year}."


def _red(parovi, najvise=None, ostalo="Ostalo"):
    parovi = sorted(parovi, key=lambda x: (-x[1], x[0]))
    if najvise and len(parovi) > najvise:
        parovi = parovi[:najvise - 1] + [(ostalo, sum(b for _, b in parovi[najvise - 1:]))]
    m = max([b for _, b in parovi] or [1]) or 1
    return [{"naziv": n, "broj": b, "posto": round(b / m * 100)} for n, b in parovi]


def _posjetitelji(n):
    """1 posjetitelj, 2 posjetitelja, 21 posjetitelj, 11 posjetitelja."""
    return f"{n} posjetitelj" if n % 10 == 1 and n % 100 != 11 else f"{n} posjetitelja"


def danas_prikaz():
    """Danasnji dan za prikaz statistike. Samo lokalno (SR_DEBUG=1) se moze zadati drugi dan
    postavkom SR_POSJETI_DANAS=2028-12-04, da se isproba izgled nakon dvije godine."""
    zadano = getattr(settings, "SR_POSJETI_DANAS", "")
    if settings.DEBUG and zadano:
        try:
            return datetime.date.fromisoformat(zadano)
        except ValueError:
            log.warning("SR_POSJETI_DANAS nije datum: %s", zadano)
    return timezone.localdate()


def statistika(kljuc):
    from .models import Posjetitelj, PregledStranice
    kljuc = kljuc if kljuc in dict(RAZDOBLJA) else "pocetak"
    danas = danas_prikaz()
    pocetak = POCETAK.date()
    kraj = danas  # zadnji stupac grafa (tjedan i godina idu do kraja, buduci dani su prazni)
    if kljuc == "danas":
        od = danas
    elif kljuc == "7":  # tekuci tjedan: od ponedjeljka do nedjelje
        od = danas - datetime.timedelta(days=danas.weekday())
        kraj = od + datetime.timedelta(days=6)
    elif kljuc == "30":
        od = danas - datetime.timedelta(days=29)
    elif kljuc == "12":  # tekuca godina: od sijecnja do prosinca
        od, kraj = datetime.date(danas.year, 1, 1), datetime.date(danas.year, 12, 31)
    else:
        od = pocetak
    od = max(od, pocetak) if kljuc == "pocetak" else od
    posj = Posjetitelj.objects.filter(datum__gte=od, datum__lte=danas)
    preg = PregledStranice.objects.filter(datum__gte=od, datum__lte=danas)
    ukupno = posj.count()
    pregledi = preg.aggregate(s=Sum("broj"))["s"] or 0
    dana = max(1, (danas - max(od, pocetak)).days + 1)
    trazilice = posj.filter(izvor__in=list(TRAZILICE.values())).count()

    # stupci grafa: po satu (danas), po danu (do 2 mjeseca) ili po mjesecu
    # svaki stupac: (oznaka ispod grafa, broj, opis kod prelaska misem, pocetak nove godine)
    if kljuc == "danas":
        po = dict(posj.values_list("sat").annotate(n=Count("id")))
        stupci = [(f"{h}h", po.get(h, 0), f"{h} – {h + 1} h", False) for h in range(24)]
        graf, oznake = "Posjetitelji po satu", False
    elif kljuc in ("7", "30") or (danas - od).days < 62:
        po = dict(posj.values_list("datum").annotate(n=Count("id")))
        # kod 7 dana opis je ime dana, inace datum dd. mm. gggg.
        opis = (lambda d: f"{DANI[d.weekday()]}, {d.day}. {d.month}.") if kljuc == "7" else (lambda d: f"{d:%d. %m. %Y.}")
        stupci = [(f"{d.day}. {d.month}.", po.get(d, 0), opis(d), False)
                  for d in (od + datetime.timedelta(days=i) for i in range((kraj - od).days + 1))]
        graf, oznake = "Posjetitelji po danu", False
    else:
        po = {}
        for d, n in posj.values_list("datum").annotate(n=Count("id")):
            po[(d.year, d.month)] = po.get((d.year, d.month), 0) + n
        mj, mjeseci = (od.year, od.month), []
        while mj <= (kraj.year, kraj.month):
            mjeseci.append(mj)
            mj = (mj[0] + (mj[1] == 12), mj[1] % 12 + 1)
        dugo = len(mjeseci) > 13  # vise od 13 mjeseci: ispod grafa samo godine, da se nazivi ne preklapaju
        prvi_sij = next((i for i, (_, m) in enumerate(mjeseci) if m == 1), len(mjeseci))
        stupci = []
        for i, (g, m) in enumerate(mjeseci):
            if not dugo:
                oznaka = MJESECI[m - 1] + ("" if m != 1 or kljuc == "12" else f" {str(g)[2:]}.")
            elif m == 1 or (i == 0 and prvi_sij >= 3):
                oznaka = f"{g}."
            else:
                oznaka = ""
            stupci.append((oznaka, po.get((g, m), 0), f"{m:02d}. {g}.", dugo and m == 1))
        graf, oznake = "Posjetitelji po mjesecu", True
    m = max([c[1] for c in stupci] or [0]) or 1
    if kljuc == "danas":
        os_od, os_do = "0 h", "24 h"
    elif kljuc == "7":
        os_od, os_do = f"pon {od.day}. {od.month}.", f"ned {kraj.day}. {kraj.month}."
    elif kljuc == "12":
        os_od, os_do = f"siječanj {od.year}.", f"prosinac {od.year}."
    else:
        os_od, os_do = _datum(od), "danas"

    def mjesto(g, d):
        if not g and not d:
            return "Nepoznato"
        if d == "Hrvatska" or not d:
            return g or d
        return f"{g}, {d}" if g else d

    mjesta = {}
    for g, d, n in posj.values_list("grad", "drzava").annotate(n=Count("id")):
        k = mjesto(g, d)
        mjesta[k] = mjesta.get(k, 0) + n
    drzave = {}
    for d, n in posj.values_list("drzava").annotate(n=Count("id")):
        drzave[d or "Nepoznato"] = drzave.get(d or "Nepoznato", 0) + n
    return {
        "kljuc": kljuc,
        "razdoblja": [{"kljuc": k, "naziv": n, "aktivno": k == kljuc} for k, n in RAZDOBLJA],
        "posjetitelji": ukupno, "pregledi": pregledi,
        "dnevno": f"{ukupno / dana:.1f}".replace(".", ","),
        "trazilice": f"{round(trazilice / ukupno * 100)} %" if ukupno else "–",
        "graf": graf, "oznake": oznake,
        "stupci": [{"oznaka": o, "broj": n, "visina": max(3, round(n / m * 100)) if n else 0,
                    "opis": f"{opis}: {_posjetitelji(n)}", "nova": nova,
                    "rub": "l" if i < 2 else ("d" if i >= len(stupci) - 2 else "")}
                   for i, (o, n, opis, nova) in enumerate(stupci)],
        "od": os_od, "do": os_do,
        "stranice": _red([(STRANICE.get(s, s), n) for s, n in preg.values_list("stranica").annotate(n=Sum("broj"))]),
        "izvori": _red(list(posj.values_list("izvor").annotate(n=Count("id"))), 7, "Ostali izvori"),
        "uredaji": _red(list(posj.values_list("uredaj").annotate(n=Count("id")))),
        "preglednici": _red(list(posj.values_list("preglednik").annotate(n=Count("id")))),
        "mjesta": _red(list(mjesta.items())),
        "drzave": _red(list(drzave.items())),
        "poveznica": f"{settings.SR_SITE_URL}/?interno={token_interno()}",
        "pocetak": "4. 12. 2026. u 10.04",
    }
