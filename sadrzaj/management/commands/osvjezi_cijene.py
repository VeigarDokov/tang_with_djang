"""Osvjezava cijene goriva i struje.

Primjeri:
    python manage.py osvjezi_cijene                 # odmah osvjezi sve
    python manage.py osvjezi_cijene --tjedno        # radi samo srijedom (za dnevni zadatak)
    python manage.py osvjezi_cijene --samo-gorivo
    python manage.py osvjezi_cijene --proba         # samo ispise, ne sprema
"""
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from sadrzaj import izvori
from sadrzaj.models import CijenaGoriva, CijenaStruje

DANI = ["ponedjeljak", "utorak", "srijeda", "četvrtak", "petak", "subota", "nedjelja"]


class Command(BaseCommand):
    help = "Preuzima cijene goriva (mzoe-gor.hr) i struje (hep.hr) i sprema ih u bazu."

    def add_arguments(self, parser):
        parser.add_argument("--tjedno", action="store_true",
                            help="Pokreni samo na odabrani dan u tjednu (za PythonAnywhere dnevni zadatak).")
        parser.add_argument("--dan", default="srijeda", choices=DANI, help="Dan za --tjedno (zadano: srijeda).")
        parser.add_argument("--samo-gorivo", action="store_true")
        parser.add_argument("--samo-struja", action="store_true")
        parser.add_argument("--proba", action="store_true", help="Preuzmi i ispiši, ali ne spremaj.")

    def handle(self, *args, **o):
        danas = timezone.localdate()
        if o["tjedno"] and DANI[danas.weekday()] != o["dan"]:
            self.stdout.write(f"Danas nije {o['dan']} – preskačem (koristite bez --tjedno za odmah).")
            return
        greske = []
        if not o["samo_struja"]:
            try:
                self._gorivo(danas, o["proba"])
            except Exception as exc:  # noqa: BLE001 - zelimo nastaviti sa strujom
                greske.append(f"Gorivo: {exc}")
        if not o["samo_gorivo"]:
            try:
                self._struja(o["proba"])
            except Exception as exc:  # noqa: BLE001
                greske.append(f"Struja: {exc}")
        if greske:
            raise CommandError(" | ".join(greske) + " – zadržani su zadnji spremljeni podaci.")

    def _gorivo(self, danas, proba):
        cijene = izvori.preuzmi_gorivo()
        for vrsta, (cijena, broj) in cijene.items():
            zadnja = CijenaGoriva.objects.filter(vrsta=vrsta).first()
            if zadnja and zadnja.cijena == cijena:
                promjena = zadnja.promjena
            else:
                promjena = (cijena - zadnja.cijena) if zadnja else 0
            naziv = dict(CijenaGoriva.VRSTE)[vrsta]
            self.stdout.write(f"{naziv}: {cijena} €/l (promjena {promjena:+}, {broj} postaja)")
            if not proba:
                CijenaGoriva.objects.create(vrsta=vrsta, cijena=cijena, promjena=promjena, datum=danas)
        self.stdout.write(self.style.SUCCESS("Cijene goriva " + ("provjerene." if proba else "spremljene.")))

    def _struja(self, proba):
        p = izvori.preuzmi_struju()
        self.stdout.write(
            f"HEP poduzetništvo: JT {p['jedinstvena_tarifa']} · VT {p['visa_tarifa']} · NT {p['niza_tarifa']} €/kWh "
            f"(vrijedi {p['vrijedi_od']} – {p['vrijedi_do']})")
        if not proba:
            zadnja = CijenaStruje.objects.first()
            isto = zadnja and all(getattr(zadnja, k) == p[k] for k in
                                  ("jedinstvena_tarifa", "visa_tarifa", "niza_tarifa", "vrijedi_od", "vrijedi_do"))
            if isto:
                self.stdout.write("Cijena struje nije se promijenila.")
            else:
                CijenaStruje.objects.create(**p)
                self.stdout.write(self.style.SUCCESS("Nova cijena struje spremljena."))
