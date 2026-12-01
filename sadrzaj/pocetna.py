"""Priprema podataka iz baze za pocetnu stranicu (HR i EN)."""
import datetime
from decimal import Decimal, ROUND_HALF_UP

from django.utils import timezone

from .models import CijenaGoriva, CijenaStruje, FinancijskaGodina, Novost, Zaposlenik

STARO_GORIVO_DANA = 10  # starije cijene goriva se ne prikazuju


def _zaokruzi(v, mjesta=0):
    q = Decimal(1).scaleb(-mjesta)
    return Decimal(v).quantize(q, rounding=ROUND_HALF_UP)


def broj(v, mjesta, lang):
    """Hrvatski: 1.234,56  Engleski: 1,234.56"""
    s = f"{_zaokruzi(v, mjesta):,.{mjesta}f}"
    if lang == "hr":
        s = s.replace(",", " ").replace(".", ",").replace(" ", ".")
    return s


def eur(v, lang):
    """Iznos u eurima zaokruzen na tisuce: '723 tis. €' / '€723k'; milijuni s dvije decimale."""
    v = Decimal(v)
    znak = "−" if v < 0 else ""
    a = abs(v)
    if a >= 1_000_000:
        t = broj(a / 1_000_000, 2, lang)
        return f"{znak}{t} mil. €" if lang == "hr" else f"{znak}€{t}M"
    if a == 0:
        return "0 €" if lang == "hr" else "€0"
    t = broj(a / 1000, 0, lang)
    return f"{znak}{t} tis. €" if lang == "hr" else f"{znak}€{t}k"


def eur_kratko(v, lang):
    """Samo broj u tisucama eura, za oznake iznad stupaca na mobitelu: '723', '−3', '1.234'."""
    v = Decimal(v)
    znak = "−" if v < 0 else ""
    return znak + broj(abs(v) / 1000, 0, lang)


def postotak(v, lang, predznak=True):
    t = broj(abs(v), 0, lang)
    z = ("+" if v >= 0 else "−") if predznak else ""
    # nelomljivi razmak: "+135 %" nikad ne prelazi u dva reda
    return f"{z}{t}\u00a0%" if lang == "hr" else f"{z}{t}%"


def datum(d, lang):
    if lang == "hr":
        return f"{d.day}. {d.month}. {d.year}."
    mj = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")[d.month - 1]
    return f"{d.day} {mj} {d.year}"


def _gorivo(lang, danas):
    stavke = []
    for vrsta, naziv in CijenaGoriva.VRSTE:
        z = CijenaGoriva.objects.filter(vrsta=vrsta).first()
        if not z or (danas - z.datum).days > STARO_GORIVO_DANA:
            continue
        if lang == "en":
            naziv = {"ina_ed": "Eurodiesel Class Plus", "ina_ed_premium": "Eurodiesel Class Plus Premium",
                     "ina_plavi": "Blue diesel (agri)"}.get(vrsta, naziv)
        naziv = "INA " + naziv
        promjena = Decimal(z.promjena)
        stavke.append({
            "naziv": naziv,
            "cijena": (f"{broj(z.cijena, 2, 'hr')} €/l" if lang == "hr" else f"€{broj(z.cijena, 2, 'en')}/l"),
            "promjena": "" if promjena == 0 else ("▼ " if promjena < 0 else "▲ ") + broj(abs(promjena), 2, lang),
            "pada": promjena < 0,
            "datum": z.datum,
        })
    if not stavke:
        return None
    zadnji = max(s["datum"] for s in stavke)
    napomena = (f"· stanje {datum(zadnji, 'hr')}" if lang == "hr"
                else f"· as of {datum(zadnji, 'en')}")
    return {"stavke": stavke, "napomena": napomena}


def _struja(lang, danas):
    s = CijenaStruje.objects.first()
    if not s or (s.vrijedi_do and s.vrijedi_do < danas):
        return None
    return {
        "jt": (f"{broj(s.jedinstvena_tarifa, 4, 'hr')} €/kWh" if lang == "hr"
               else f"€{broj(s.jedinstvena_tarifa, 4, 'en')}/kWh"),
        "vt": broj(s.visa_tarifa, 4, lang),
        "nt": broj(s.niza_tarifa, 4, lang),
    }


def _financije(lang):
    godine = list(FinancijskaGodina.objects.order_by("godina"))[-5:]
    if not godine:
        return None
    mx = max(max(g.prihodi, g.rashodi) for g in godine) or Decimal(1)
    mxd = max((g.dobit for g in godine if g.dobit > 0), default=Decimal(1))
    redovi = []
    for i, g in enumerate(godine):
        pr = godine[i - 1] if i else None

        def rast(sad, prije):
            return None if (prije is None or prije <= 0) else (sad - prije) / prije * 100

        r = {
            "godina": g.godina,
            "prihodi": eur(g.prihodi, lang), "rashodi": eur(g.rashodi, lang), "dobit": eur(g.dobit, lang),
            "prihodi_k": eur_kratko(g.prihodi, lang), "rashodi_k": eur_kratko(g.rashodi, lang),
            "dobit_k": eur_kratko(g.dobit, lang),
            "h_prihodi": max(float(g.prihodi / mx * 86), 0.6) if g.prihodi > 0 else 0.6,
            "h_rashodi": max(float(g.rashodi / mx * 86), 0.6) if g.rashodi > 0 else 0.6,
            "h_dobit": float(g.dobit / mxd * 85) if g.dobit > 0 else 0.8,
            "gubitak": g.dobit < 0,
            "rast_prihoda": rast(g.prihodi, pr.prihodi if pr else None),
            "rast_rashoda": rast(g.rashodi, pr.rashodi if pr else None),
            "rast_dobiti": rast(g.dobit, pr.dobit if pr else None),
        }
        if i == 0:
            r["oznaka"] = "Godina osnivanja" if lang == "hr" else "Year founded"
        elif r["rast_prihoda"] is None:
            r["oznaka"] = "Prva puna godina" if lang == "hr" else "First full year"
        else:
            r["oznaka"] = None
            r["rast_prihoda_t"] = postotak(r["rast_prihoda"], lang)
            r["rast_rashoda_t"] = postotak(r["rast_rashoda"], lang) if r["rast_rashoda"] is not None else "–"
            r["prihodi_pad"] = r["rast_prihoda"] < 0
            r["rashodi_pad"] = r["rast_rashoda"] is not None and r["rast_rashoda"] < 0
        if r["rast_dobiti"] is not None:
            r["rast_dobiti_t"] = postotak(r["rast_dobiti"], lang)
            r["dobit_pad"] = r["rast_dobiti"] < 0
        # za pokretnu traku: trokut + iznos bez predznaka
        for kljuc in ("prihoda", "rashoda", "dobiti"):
            v = r.get("rast_" + kljuc)
            r["traka_" + kljuc] = None if v is None else ("▼ " if v < 0 else "▲ ") + postotak(v, lang, False)
        redovi.append(r)
    z = godine[-1]
    zr = redovi[-1]
    vs = f"u odnosu na {z.godina - 1}." if lang == "hr" else f"vs {z.godina - 1}"
    k = {
        "godina": z.godina,
        "prihodi": zr["prihodi"], "rashodi": zr["rashodi"], "dobit": zr["dobit"],
        "rast_prihoda": f"{postotak(zr['rast_prihoda'], lang)} {vs}" if zr["rast_prihoda"] is not None else "",
        "rast_rashoda": f"{postotak(zr['rast_rashoda'], lang)} {vs}" if zr["rast_rashoda"] is not None else "",
        "rast_dobiti": f"{postotak(zr['rast_dobiti'], lang)} {vs}" if zr["rast_dobiti"] is not None else "",
        "marza": "" if z.marza is None else (
            f"{broj(z.marza, 1, lang)} % prihoda" if lang == "hr" else f"{broj(z.marza, 1, lang)}% of revenue"),
    }
    if zr["rast_prihoda"] is not None:
        if lang == "hr":
            smjer = "porasli su za" if zr["rast_prihoda"] >= 0 else "pali su za"
            k["naslov"] = f"Prihodi u {z.godina}. {smjer} {postotak(zr['rast_prihoda'], lang, False)}"
        else:
            smjer = "grew" if zr["rast_prihoda"] >= 0 else "fell"
            k["naslov"] = f"Revenue {smjer} {postotak(zr['rast_prihoda'], lang, False)} in {z.godina}"
    else:
        k["naslov"] = f"Prihodi u {z.godina}." if lang == "hr" else f"Revenue in {z.godina}"
    k["kpi_tip"] = (zr["rast_prihoda"] is not None)
    return {"redovi": redovi, "zadnja": k}


def _novosti(lang):
    out = []
    for n in Novost.objects.filter(objavljeno=True)[:60]:
        out.append({
            "id": n.id,
            "naslov": (n.naslov_en or n.naslov) if lang == "en" else n.naslov,
            "kategorija": n.kategorija_en() if lang == "en" else n.get_kategorija_display(),
            "datum": datum(n.datum, lang),
            "odlomci": n.odlomci_en() if lang == "en" else n.odlomci(),
            "podaci": [p for p in [
                (n.podatak_1, (n.podatak_1_opis_en or n.podatak_1_opis) if lang == "en" else n.podatak_1_opis),
                (n.podatak_2, (n.podatak_2_opis_en or n.podatak_2_opis) if lang == "en" else n.podatak_2_opis),
            ] if p[0]],
            "poveznica": n.poveznica,
            "poveznica_naziv": n.poveznica_naziv,
            "na_traci": n.na_traci,
        })
    return out


def zaposlenik_oblik(n):
    """Hrvatski oblik uz broj: 1 zaposlenik, 2 zaposlenika, 5 zaposlenih (21 zaposlenik, 12 zaposlenih)."""
    if n % 10 == 1 and n % 100 != 11:
        return "zaposlenik"
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return "zaposlenika"
    return "zaposlenih"


def _zaposleni(lang):
    """Na stranici se prikazuju samo zaposleni na puno radno vrijeme; nepuno se ne uzima u obzir."""
    puno = Zaposlenik.objects.aktivni().filter(radno_vrijeme=Zaposlenik.PUNO).count()
    if lang == "hr":
        return {
            "puno": puno, "puno_opis": f"{zaposlenik_oblik(puno)} na puno radno vrijeme",
            # "Tim od 14 zaposlenih" / "Tim od 21 zaposlenog"
            "tim": f"{puno} " + ("zaposlenog" if puno % 10 == 1 and puno % 100 != 11 else "zaposlenih"),
        }
    s = "" if puno == 1 else "s"
    return {"puno": puno, "puno_opis": f"full-time employee{s}", "tim": f"{puno} employee{s}"}


def kontekst():
    danas = timezone.localdate()
    from .models import OglasPosao
    oglasi = list(OglasPosao.objects.filter(otvoren=True))
    out = {}
    for lang in ("hr", "en"):
        nov = _novosti(lang)
        out[lang] = {
            "gorivo": _gorivo(lang, danas),
            "struja": _struja(lang, danas),
            "fin": _financije(lang),
            "novosti": nov,
            "zaposleni": _zaposleni(lang),
            "novost_traka": next((n for n in nov if n["na_traci"]), None),
            "oglasi": [o.prikaz(lang) for o in oglasi],
        }
    return {"sr": out}
