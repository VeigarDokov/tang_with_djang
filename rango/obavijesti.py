"""Slanje upita s kontakt obrasca na e-postu tvrtke (Zoho Mail, SMTP).

Podaci za prijavu na posluzitelj e-poste citaju se iz datoteke .env (ne ide na GitHub).
Upit je prije slanja vec spremljen u bazu, pa se ne gubi ni kad slanje ne uspije ili
podaci za e-postu nisu upisani: tada je vidljiv samo u /upravljanje/.
"""
import logging

from django.conf import settings
from django.core.mail import EmailMessage
from django.utils import timezone

log = logging.getLogger(__name__)

NASLOV = "Ovo je upit sa www.smart-relay.hr"


def tekst_poruke(upit):
    zaprimljeno = timezone.localtime(upit.datetime_submitted)
    return (
        f"{NASLOV}\n"
        f"{'=' * len(NASLOV)}\n\n"
        f"Tvrtka / predmet: {upit.subject}\n"
        f"Ime i prezime:    {upit.name}\n"
        f"E-pošta:          {upit.email}\n"
        f"Zaprimljeno:      {zaprimljeno:%d. %m. %Y. u %H:%M}\n\n"
        f"Poruka:\n{upit.message}\n\n"
        f"--\n"
        f"Na ovu poruku možete odgovoriti izravno – odgovor ide pošiljatelju upita ({upit.email}).\n"
        f"Svi upiti su i u sučelju za upravljanje: https://www.smart-relay.hr/upravljanje/#h-upiti\n"
    )


def posalji_obavijest_o_upitu(upit):
    """Posalji upit na adresu tvrtke. Vraca True ako je poslano."""
    primatelji = getattr(settings, "UPITI_PRIMATELJI", [])
    if not primatelji:
        return False
    if not getattr(settings, "EMAIL_HOST_PASSWORD", ""):
        log.warning("Upit %s nije poslan e-postom: u .env nije upisana SR_EMAIL_LOZINKA.", upit.pk)
        return False
    try:
        EmailMessage(subject=NASLOV, body=tekst_poruke(upit), from_email=settings.DEFAULT_FROM_EMAIL,
                     to=primatelji, reply_to=[upit.email]).send(fail_silently=False)
        log.info("Upit %s poslan e-poštom na %s.", upit.pk, ", ".join(primatelji))
        return True
    except Exception:  # noqa: BLE001 - posjetitelj ne smije vidjeti gresku posluzitelja e-poste
        log.exception("Obavijest o upitu %s nije poslana", upit.pk)
        return False


def posalji_upozorenje_o_limitu():
    """Jedno upozorenje dnevno kad obrazac dosegne ograničenje broja upita."""
    from rango.zastita import UKUPNO_DAN, UKUPNO_SAT
    primatelji = getattr(settings, "UPITI_PRIMATELJI", [])
    if not primatelji or not getattr(settings, "EMAIL_HOST_PASSWORD", ""):
        log.warning("Obrazac je dosegnuo ograničenje upita (upozorenje nije poslano e-poštom).")
        return False
    tekst = (
        "Kontakt obrazac na www.smart-relay.hr dosegnuo je ograničenje broja upita "
        f"({UKUPNO_SAT} na sat ili {UKUPNO_DAN} u 24 sata).\n\n"
        "Novi upiti se trenutno odbijaju – ne spremaju se i ne šalju e-poštom – dok broj ne padne.\n"
        "Ako sumnjate na napad, obrazac možete potpuno isključiti u upravljanju:\n"
        "https://www.smart-relay.hr/upravljanje/#h-upiti\n\n"
        "Ovo upozorenje šalje se najviše jednom dnevno."
    )
    try:
        EmailMessage(subject="Upozorenje: kontakt obrazac prima previše upita", body=tekst,
                     from_email=settings.DEFAULT_FROM_EMAIL, to=primatelji).send(fail_silently=False)
        log.warning("Obrazac je dosegnuo ograničenje upita – poslano upozorenje.")
        return True
    except Exception:  # noqa: BLE001
        log.exception("Upozorenje o ograničenju obrasca nije poslano")
        return False


def posalji_obavijest_o_prijavi(prijava):
    """Posalji prijavu za posao na adresu tvrtke. Vraca True ako je poslano."""
    primatelji = getattr(settings, "UPITI_PRIMATELJI", [])
    if not primatelji or not getattr(settings, "EMAIL_HOST_PASSWORD", ""):
        log.warning("Prijava za posao %s nije poslana e-poštom (nema primatelja ili lozinke).", prijava.pk)
        return False
    zaprimljeno = timezone.localtime(prijava.zaprimljeno)
    tekst = (
        f"Prijava za posao sa www.smart-relay.hr\n"
        f"======================================\n\n"
        f"Radno mjesto:  {prijava.mjesto}\n"
        f"Ime i prezime: {prijava.ime}\n"
        f"Telefon:       {prijava.telefon}\n"
        f"E-pošta:       {prijava.email or '–'}\n"
        f"Zaprimljeno:   {zaprimljeno:%d. %m. %Y. u %H:%M}\n\n"
        f"Ukratko o sebi:\n{prijava.poruka or '–'}\n\n"
        f"--\n"
        f"Prijave su i u sučelju za upravljanje: https://www.smart-relay.hr/upravljanje/#h-karijera\n"
        f"Prijave starije od 6 mjeseci brišu se same (politika privatnosti).\n"
    )
    try:
        EmailMessage(subject=f"Prijava za posao – {prijava.mjesto}", body=tekst, from_email=settings.DEFAULT_FROM_EMAIL,
                     to=primatelji, reply_to=[prijava.email] if prijava.email else None).send(fail_silently=False)
        log.info("Prijava za posao %s poslana e-poštom.", prijava.pk)
        return True
    except Exception:  # noqa: BLE001
        log.exception("Prijava za posao %s nije poslana e-poštom", prijava.pk)
        return False
