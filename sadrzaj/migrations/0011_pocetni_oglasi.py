"""Prva dva otvorena radna mjesta u sekciji Karijera (mogu se mijenjati u /upravljanje/)."""
from django.db import migrations

OGLASI = [
    dict(naziv="Elektroinstalater", naziv_en="Electrician",
         opis="Izvođenje elektroinstalacija jake i slabe struje na novogradnji i rekonstrukcijama.",
         opis_en="Installing power and low-voltage electrical systems in new builds and renovations.",
         redoslijed=1),
    dict(naziv="Pomoćni električar", naziv_en="Electrician’s assistant",
         opis="Pomoć pri razvodu kabela, ugradnji opreme i pripremi gradilišta. Iskustvo nije uvjet.",
         opis_en="Helping with cable routing, equipment installation and site preparation. No experience required.",
         redoslijed=2),
]


def dodaj(apps, schema_editor):
    Oglas = apps.get_model("sadrzaj", "OglasPosao")
    if Oglas.objects.exists():
        return
    for o in OGLASI:
        Oglas.objects.create(oznake="Puno radno vrijeme, Teren", oznake_en="Full time, On site", otvoren=True, **o)


def ukloni(apps, schema_editor):
    apps.get_model("sadrzaj", "OglasPosao").objects.filter(naziv__in=[o["naziv"] for o in OGLASI]).delete()


class Migration(migrations.Migration):
    dependencies = [("sadrzaj", "0010_karijera")]
    operations = [migrations.RunPython(dodaj, ukloni)]
