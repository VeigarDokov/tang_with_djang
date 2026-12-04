"""Jednokratni uvoz posjeta iz pristupnog zapisnika posluzitelja (od pocetka brojanja do ugradnje brojaca).

Primjenjuju se ista pravila kao kod brojaca: bez robota i podatkovnih centara, bez spremanja IP adresa.
Adrese koje su istog dana otvarale portal (prijava, upravljanje, moje datoteke) smatraju se internima.
Pokrenuti PRIJE ponovnog pokretanja stranice s novim kodom, da se nista ne broji dvaput.
"""
import datetime
import glob
import gzip
import re

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from sadrzaj import posjeti
from sadrzaj.models import Posjetitelj

RED = re.compile(r'^(\S+) \S+ \S+ \[([^\]]+)\] "(\S+) (\S+)[^"]*" (\d{3}) \S+ "([^"]*)" "([^"]*)"')
PORTAL = ("/prijava/", "/upravljanje/", "/moje-datoteke/", "/odjava/", "/admin/", "/rango/login")


class Command(BaseCommand):
    help = "Uvozi posjete iz pristupnog zapisnika od pocetka brojanja do zadanog trenutka."

    def add_arguments(self, parser):
        parser.add_argument("--zapisnik", default="/var/log/www.smart-relay.hr.access.log*")
        parser.add_argument("--prisilno", action="store_true", help="uvezi i ako vec postoje posjeti")

    def handle(self, *args, **o):
        if Posjetitelj.objects.exists() and not o["prisilno"]:
            raise CommandError("Posjeti vec postoje – uvoz je jednokratan (--prisilno za ponovni uvoz).")
        redovi, interni = [], set()
        for put in glob.glob(o["zapisnik"]):
            otvori = gzip.open if put.endswith(".gz") else open
            with otvori(put, "rt", errors="replace") as f:
                for l in f:
                    m = RED.match(l)
                    if not m:
                        continue
                    ip, t, met, url, st, ref, ua = m.groups()
                    vrijeme = datetime.datetime.strptime(t, "%d/%b/%Y:%H:%M:%S %z")
                    dan = timezone.localtime(vrijeme).date()
                    if url.startswith(PORTAL):
                        interni.add((ip, dan))
                        continue
                    if met == "GET" and st == "200":
                        redovi.append((vrijeme, ip, ua, ref if ref != "-" else "", url))
        redovi.sort()
        ubrojeno = 0
        for vrijeme, ip, ua, ref, url in redovi:
            if (ip, timezone.localtime(vrijeme).date()) in interni:
                continue
            if posjeti.zabiljezi(ip, ua, ref, url, vrijeme):
                ubrojeno += 1
        self.stdout.write(f"Uvezeno pregleda: {ubrojeno}, posjetitelja: {Posjetitelj.objects.count()}")
