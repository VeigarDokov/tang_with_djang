"""Provjera slanja e-poste preko Zoho Maila: python manage.py provjeri_email

Ispisuje postavke (bez lozinke), spaja se na posluzitelj, prijavljuje se i salje probnu poruku.
Ako nesto ne uspije, ispise tocnu gresku i sto napraviti.
"""
import smtplib
import socket
import ssl

from django.conf import settings
from django.core.mail import EmailMessage, get_connection
from django.core.management.base import BaseCommand

SAVJETI = [
    ((535, 534, "authentication", "auth"),
     "Zoho je odbio prijavu. Lozinka u .env (SR_EMAIL_LOZINKA) nije ispravna lozinka aplikacije ili je opozvana. "
     "U Zoho računu (accounts.zoho.eu → Security → App Passwords) napravite novu i upišite je bez razmaka."),
    ((553, 550, "relay", "sender"),
     "Zoho ne dopušta slanje s te adrese. SR_EMAIL_KORISNIK mora biti adresa Zoho računa na koji se prijavljujete."),
    (("timed out", "timeout", "unreachable", "refused", "name or service", "getaddrinfo", "temporary failure"),
     "Računalo se ne može spojiti na posluzitelj e-pošte. Provjerite internet, a ako je port 465 blokiran "
     "(mreža, antivirus, vatrozid), u .env stavite SR_EMAIL_PORT=587."),
    (("certificate", "ssl", "wrong version"),
     "Problem sa šifriranom vezom. Za port 465 koristi se SSL, za 587 STARTTLS – provjerite SR_EMAIL_PORT."),
]


def savjet(greska):
    tekst = f"{getattr(greska, 'smtp_code', '')} {greska}".lower()
    for kljucevi, poruka in SAVJETI:
        if any(str(k).lower() in tekst for k in kljucevi):
            return poruka
    return "Pošaljite mi ovaj ispis da pogledam."


class Command(BaseCommand):
    help = "Provjerava slanje upita e-poštom (Zoho SMTP) i šalje probnu poruku."

    def handle(self, *args, **opts):
        s = settings
        lozinka = s.EMAIL_HOST_PASSWORD
        self.stdout.write("Postavke iz .env:")
        self.stdout.write(f"  posluzitelj:   {s.EMAIL_HOST}:{s.EMAIL_PORT} "
                          f"({'SSL' if s.EMAIL_USE_SSL else 'STARTTLS' if s.EMAIL_USE_TLS else 'bez šifriranja'})")
        self.stdout.write(f"  korisnik:      {s.EMAIL_HOST_USER or '– nije upisan –'}")
        self.stdout.write(f"  lozinka:       {str(len(lozinka)) + ' znakova' if lozinka else '– nije upisana –'}"
                          + (" (sadrži razmak!)" if lozinka and " " in lozinka else ""))
        self.stdout.write(f"  šalje s:       {s.DEFAULT_FROM_EMAIL}")
        self.stdout.write(f"  primatelji:    {', '.join(s.UPITI_PRIMATELJI) or '– nema –'}")
        self.stdout.write(f"  način slanja:  {s.EMAIL_BACKEND.rsplit('.', 2)[-2]}")
        if not lozinka or not s.EMAIL_HOST_USER:
            self.stdout.write(self.style.ERROR(
                "\nU .env nedostaje SR_EMAIL_KORISNIK ili SR_EMAIL_LOZINKA – upiti se ne šalju e-poštom."))
            return

        self.stdout.write("\n1) Spajanje na poslužitelj …")
        try:
            veza = get_connection(backend="django.core.mail.backends.smtp.EmailBackend", fail_silently=False)
            veza.open()
        except (smtplib.SMTPException, OSError, socket.error, ssl.SSLError) as e:
            self._greska(e)
            return
        self.stdout.write(self.style.SUCCESS("   spojeno i prijavljeno"))

        self.stdout.write("2) Slanje probne poruke …")
        try:
            EmailMessage(subject="Provjera: " + "Ovo je upit sa www.smart-relay.hr",
                         body="Probna poruka naredbe provjeri_email. Ako je ovo stiglo, upiti s web obrasca rade.",
                         from_email=s.DEFAULT_FROM_EMAIL, to=s.UPITI_PRIMATELJI, connection=veza).send()
        except (smtplib.SMTPException, OSError) as e:
            self._greska(e)
            return
        finally:
            veza.close()
        self.stdout.write(self.style.SUCCESS(
            f"   poslano na {', '.join(s.UPITI_PRIMATELJI)} – provjerite Inbox i mapu Spam."))

    def _greska(self, e):
        self.stdout.write(self.style.ERROR(f"   NIJE USPJELO: {type(e).__name__}: {e}"))
        self.stdout.write("   Što napraviti: " + savjet(e))
