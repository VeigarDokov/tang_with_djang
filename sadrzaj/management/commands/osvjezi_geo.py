"""Mjesecno osvjezavanje lokalne baze lokacija DB-IP Lite (CC BY 4.0, db-ip.com) za brojac posjeta."""
import datetime
import gzip
import os
import shutil

import requests
from django.conf import settings
from django.core.management.base import BaseCommand

BAZE = {"city.mmdb": "dbip-city-lite", "asn.mmdb": "dbip-asn-lite"}


class Command(BaseCommand):
    help = "Preuzima novu bazu lokacija (najvise jednom u 20 dana)."

    def add_arguments(self, parser):
        parser.add_argument("--prisilno", action="store_true")

    def handle(self, *args, **o):
        mapa = settings.SR_GEO_DIR
        os.makedirs(mapa, exist_ok=True)
        danas = datetime.date.today()
        for ime, naziv in BAZE.items():
            put = os.path.join(mapa, ime)
            if (not o["prisilno"] and os.path.exists(put)
                    and datetime.date.fromtimestamp(os.path.getmtime(put)) > danas - datetime.timedelta(days=20)):
                continue
            for mj in (danas, danas.replace(day=1) - datetime.timedelta(days=1)):
                url = f"https://download.db-ip.com/free/{naziv}-{mj:%Y-%m}.mmdb.gz"
                r = requests.get(url, stream=True, timeout=120)
                if r.status_code != 200:
                    continue
                privremeno = put + ".novo"
                with gzip.GzipFile(fileobj=r.raw) as ulaz, open(privremeno, "wb") as izlaz:
                    shutil.copyfileobj(ulaz, izlaz)
                os.replace(privremeno, put)
                self.stdout.write(f"{ime}: osvjezeno ({mj:%Y-%m}).")
                break
