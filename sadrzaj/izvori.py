"""Preuzimanje cijena goriva (mzoe-gor.hr) i struje (hep.hr).

Gorivo: Ministarstvo gospodarstva objavljuje cijene sa svih benzinskih postaja
u datoteci data.gz (JSON). Uzimamo najcescu cijenu pojedinog INA-inog goriva
na INA-inim postajama (tvrtka koristi INA karticu).

Struja: HEP Elektra na stranici s tarifnim stavkama za poduzetnistvo objavljuje
cijenu radne energije prema vazecoj uredbi Vlade.
"""
import datetime
import gzip
import json
import re
from collections import Counter
from decimal import Decimal

import requests

MZOE_URL = "https://webservis.mzoe-gor.hr/data.gz"
HEP_URL = "https://www.hep.hr/elektra/poduzetnistvo/tarifne-stavke-cijene/1578"
HEADERS = {"User-Agent": "SmartRelay-web/1.0 (+https://www.smart-relay.hr)"}
TIMEOUT = 60

# INA-ini proizvodi (naziv goriva u podacima Ministarstva) -> nasa vrsta
INA_GORIVA = {
    "ina_es95": "EUROSUPER 95 CLASS PLUS",
    "ina_ed": "EURODIZEL CLASS PLUS",
    "ina_es95_premium": "EUROSUPER 95 CLASS PLUS PREMIUM",
    "ina_ed_premium": "EURODIZEL CLASS PLUS PREMIUM",
    "ina_plavi": "EURODIZEL PLAVI",
}

MJESECI = {
    "siječnja": 1, "veljače": 2, "ožujka": 3, "travnja": 4, "svibnja": 5, "lipnja": 6,
    "srpnja": 7, "kolovoza": 8, "rujna": 9, "listopada": 10, "studenoga": 11, "studenog": 11, "prosinca": 12,
}


class GreskaIzvora(Exception):
    """Izvor nije dostupan ili je promijenio oblik podataka."""


def _broj(tekst):
    return Decimal(tekst.replace(".", "").replace(",", ".")) if "," in tekst else Decimal(tekst)


def obradi_mzoe(podaci):
    """Iz JSON-a Ministarstva vrati {vrsta: (cijena, broj_postaja)} za INA-ine postaje.

    Uzima se najcesca cijena na INA-inim postajama; postaje na autocestama
    imaju vise cijene, pa ne utjecu na rezultat.
    """
    try:
        ina = {o["id"] for o in podaci["obvezniks"]
               if re.search(r"\bINA\b|INDUSTRIJA NAFTE", o.get("naziv") or "", re.I)}
        naziv_goriva = {g["id"]: (g.get("naziv") or "").strip().upper()
                        for g in podaci["gorivos"] if g.get("obveznik_id") in ina}
        postaje = [p for p in podaci["postajas"] if p.get("obveznik_id") in ina]
    except (KeyError, TypeError) as exc:
        raise GreskaIzvora(f"Neočekivan oblik podataka Ministarstva: {exc}") from exc
    if not ina or len(postaje) < 50:
        raise GreskaIzvora("U podacima Ministarstva nisu pronađene INA-ine postaje.")
    rezultat = {}
    for vrsta, trazeni_naziv in INA_GORIVA.items():
        brojac = Counter()
        for postaja in postaje:
            for stavka in postaja.get("cjenici") or []:
                cijena = stavka.get("cijena")
                if naziv_goriva.get(stavka.get("gorivo_id")) == trazeni_naziv and cijena and 0.3 < float(cijena) < 5:
                    brojac[Decimal(str(cijena)).quantize(Decimal("0.01"))] += 1
        if not brojac:
            raise GreskaIzvora(f"Nema INA-inih cijena za {trazeni_naziv}.")
        cijena, broj = brojac.most_common(1)[0]
        ukupno = sum(brojac.values())
        if broj < max(10, ukupno * 0.4):
            raise GreskaIzvora(f"Cijena za {trazeni_naziv} nije jednoznačna ({broj} od {ukupno} postaja).")
        rezultat[vrsta] = (cijena, broj)
    return rezultat


def preuzmi_gorivo():
    odgovor = requests.get(MZOE_URL, headers=HEADERS, timeout=TIMEOUT)
    odgovor.raise_for_status()
    sirovo = odgovor.content
    try:
        sirovo = gzip.decompress(sirovo)
    except OSError:
        pass  # posluzitelj je mozda vec raspakirao
    try:
        podaci = json.loads(sirovo.decode("utf-8"))
    except ValueError as exc:
        raise GreskaIzvora("Podaci Ministarstva nisu ispravan JSON.") from exc
    return obradi_mzoe(podaci)


def _datum(tekst):
    m = re.match(r"(\d{1,2})\.\s*([a-zčćšžđ]+)\s+(\d{4})", tekst.strip(), re.I)
    if not m or m.group(2).lower() not in MJESECI:
        return None
    return datetime.date(int(m.group(3)), MJESECI[m.group(2).lower()], int(m.group(1)))


def obradi_hep(html):
    """Iz HTML-a HEP-ove stranice vrati dict s tarifama i razdobljem."""
    tekst = re.sub(r"<script.*?</script>|<style.*?</style>", " ", html, flags=re.S | re.I)
    tekst = re.sub(r"<[^>]+>", " ", tekst)
    tekst = re.sub(r"&nbsp;|&#160;", " ", tekst)
    tekst = re.sub(r"\s+", " ", tekst)
    jt = re.search(r"radne energije u iznosu od ([\d.,]+) EUR/kWh[^.]{0,160}?jedinstvenoj tarifi", tekst)
    vt = re.search(r"([\d.,]+) EUR/kWh u višoj tarifi", tekst)
    nt = re.search(r"([\d.,]+) EUR/kWh u nižoj tarifi", tekst)
    if not (jt and vt and nt):
        raise GreskaIzvora("Na HEP-ovoj stranici nisu pronađene cijene radne energije.")
    razdoblje = re.search(r"u razdoblju od (\d{1,2}\. [^\s]+ \d{4})\.? do (\d{1,2}\. [^\s]+ \d{4})", tekst, re.I)
    rezultat = {
        "jedinstvena_tarifa": _broj(jt.group(1)),
        "visa_tarifa": _broj(vt.group(1)),
        "niza_tarifa": _broj(nt.group(1)),
        "vrijedi_od": _datum(razdoblje.group(1)) if razdoblje else None,
        "vrijedi_do": _datum(razdoblje.group(2)) if razdoblje else None,
    }
    for kljuc in ("jedinstvena_tarifa", "visa_tarifa", "niza_tarifa"):
        if not Decimal("0.01") < rezultat[kljuc] < Decimal("1"):
            raise GreskaIzvora(f"Nevjerojatna vrijednost {kljuc}: {rezultat[kljuc]}")
    return rezultat


def preuzmi_struju():
    odgovor = requests.get(HEP_URL, headers=HEADERS, timeout=TIMEOUT)
    odgovor.raise_for_status()
    odgovor.encoding = odgovor.encoding or "utf-8"
    return obradi_hep(odgovor.text)
