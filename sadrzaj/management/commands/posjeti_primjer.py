"""SAMO ZA LOKALNO TESTIRANJE: puni bazu oglednim posjetima (izmisljeni podaci).

Radi samo uz SR_DEBUG=1, pa se na posluzitelju ne moze pokrenuti. Posluzitelj krece od nule.
Primjer (dvije godine od pocetka brojanja):
    python manage.py posjeti_primjer --do 2028-12-04
i u .env dodati SR_POSJETI_DANAS=2028-12-04, da portal prikaze stanje tog dana.
    python manage.py posjeti_primjer --obrisi     # brise sve posjete iz lokalne baze
    python manage.py posjeti_primjer --korisnik   # uz to i ogledni korisnik "primjer.urednik" (Prilagođeno)
Lozinku oglednog korisnika postavite sami: python manage.py changepassword primjer.urednik
"""
import datetime
import random

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from sadrzaj import posjeti
from django.contrib.auth import get_user_model

from sadrzaj.models import Ovlasti, Posjetitelj, PregledStranice

MJESTA = [("Zagreb", "Hrvatska", 22), ("Split", "Hrvatska", 18), ("Solin", "Hrvatska", 6), ("Kaštela", "Hrvatska", 5),
          ("Sinj", "Hrvatska", 5), ("Trogir", "Hrvatska", 3), ("Makarska", "Hrvatska", 3), ("Rijeka", "Hrvatska", 4),
          ("Osijek", "Hrvatska", 4), ("Zadar", "Hrvatska", 3), ("Šibenik", "Hrvatska", 2), ("Varaždin", "Hrvatska", 2),
          ("Velika Gorica", "Hrvatska", 2), ("Mostar", "Bosna i Hercegovina", 2), ("Sarajevo", "Bosna i Hercegovina", 1),
          ("Ljubljana", "Slovenija", 1), ("München", "Njemačka", 1), ("Beč", "Austrija", 1), ("", "", 1)]
IZVORI = [("Google", 40), (posjeti.IZRAVNO, 30), ("Bing", 3), ("DuckDuckGo", 1), ("Facebook", 6), ("LinkedIn", 3),
          ("primjer-portal.hr", 3), ("poslovni-imenik.hr", 2)]
UREDAJI = [("Mobitel", 58), ("Računalo", 38), ("Tablet", 4)]
PREGLEDNICI = [("Chrome", 52), ("Safari", 26), ("Edge", 9), ("Samsung Internet", 7), ("Firefox", 4), ("Ostali", 2)]
STRANICE = [("/", 1.0), ("/elektroinstalacije/", 0.3), ("/politika-privatnosti/", 0.05)]


def izbor(lista):
    return random.choices([x[:-1] if len(x) > 2 else x[0] for x in lista], [x[-1] for x in lista])[0]


class Command(BaseCommand):
    help = "Samo lokalno: puni bazu oglednim posjetima za isprobavanje izgleda (ili ih brise s --obrisi)."

    def add_arguments(self, parser):
        parser.add_argument("--do", default="", help="zadnji dan podataka (GGGG-MM-DD), zadano danas")
        parser.add_argument("--obrisi", action="store_true", help="obrisi sve posjete")
        parser.add_argument("--korisnik", action="store_true",
                            help="napravi oglednog korisnika primjer.urednik s djelomicnim ovlastima")

    @transaction.atomic
    def handle(self, *args, **o):
        if not settings.DEBUG:
            raise CommandError("Ogledni posjeti smiju se upisati samo lokalno (SR_DEBUG=1).")
        Posjetitelj.objects.all().delete()
        PregledStranice.objects.all().delete()
        if o["obrisi"]:
            get_user_model().objects.filter(username="primjer.urednik").delete()
            self.stdout.write("Svi posjeti (i ogledni korisnik primjer.urednik) su obrisani.")
            return
        if o["korisnik"]:
            self.ogledni_korisnik()
        random.seed(2026)
        od = posjeti.POCETAK.date()
        do = datetime.date.fromisoformat(o["do"]) if o["do"] else datetime.date.today()
        dana = (do - od).days + 1
        posjetitelji, pregledi = [], []
        for i in range(dana):
            d = od + datetime.timedelta(days=i)
            rast = 1 + i / 365  # promet polako raste
            sezona = 0.75 if d.month in (7, 8, 12) else 1.0
            vikend = 0.55 if d.weekday() >= 5 else 1.0
            n = max(0, round(random.gauss(4.5 * rast * sezona * vikend, 1.6)))
            for _ in range(n):
                grad, drzava = izbor(MJESTA)
                posjetitelji.append(Posjetitelj(
                    datum=d, sat=random.choices(range(24), [1] * 7 + [4] * 10 + [3] * 4 + [1] * 3)[0],
                    grad=grad, drzava=drzava, izvor=izbor(IZVORI), uredaj=izbor(UREDAJI), preglednik=izbor(PREGLEDNICI)))
            for put, udio in STRANICE:
                broj = round(n * udio * random.uniform(1.2, 1.9))
                if broj:
                    pregledi.append(PregledStranice(datum=d, stranica=put, broj=broj))
        Posjetitelj.objects.bulk_create(posjetitelji, batch_size=500)
        PregledStranice.objects.bulk_create(pregledi, batch_size=500)
        self.stdout.write(f"Upisano {len(posjetitelji)} oglednih posjetitelja od {od} do {do}.")


    def ogledni_korisnik(self):
        """Ogledni korisnik s ulogom Prilagodeno: posjeti (pregled), upiti, novosti, karijera (pregled), cijene (pregled)."""
        u, novi = get_user_model().objects.get_or_create(
            username="primjer.urednik", defaults={"email": "urednik@primjer.hr", "first_name": "Ogledni", "last_name": "Urednik"})
        if novi:
            u.set_unusable_password()
        u.is_staff, u.is_superuser = True, False
        u.save()
        Ovlasti.objects.update_or_create(korisnik=u, defaults={
            "uloga": Ovlasti.PRILAGODENO, "posjeti": Ovlasti.PREGLED, "upiti": Ovlasti.UREDIVANJE,
            "novosti": Ovlasti.UREDIVANJE, "karijera": Ovlasti.PREGLED, "cijene": Ovlasti.PREGLED})
        self.stdout.write("Ogledni korisnik primjer.urednik je spreman. Lozinku postavite naredbom: "
                          "python manage.py changepassword primjer.urednik")
