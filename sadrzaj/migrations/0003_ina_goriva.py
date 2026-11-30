"""Cijene goriva s INA-inih postaja (tvrtka koristi INA karticu)."""
import datetime
from decimal import Decimal

from django.db import migrations, models

STARO_NOVO = {"eurosuper95": "ina_es95", "eurodizel": "ina_ed", "plavi_dizel": "ina_plavi"}


def naprijed(apps, schema_editor):
    CijenaGoriva = apps.get_model("sadrzaj", "CijenaGoriva")
    for staro, novo in STARO_NOVO.items():
        CijenaGoriva.objects.filter(vrsta=staro).update(vrsta=novo, izvor="INA – Ministarstvo gospodarstva (mzoe-gor.hr)")
    dan = datetime.date(2026, 11, 29)
    for vrsta, cijena in [("ina_es95_premium", "1.67"), ("ina_ed_premium", "2.02")]:
        if not CijenaGoriva.objects.filter(vrsta=vrsta).exists():
            CijenaGoriva.objects.create(vrsta=vrsta, cijena=Decimal(cijena), promjena=Decimal("0"), datum=dan,
                                        izvor="INA – Ministarstvo gospodarstva (mzoe-gor.hr)")


def natrag(apps, schema_editor):
    CijenaGoriva = apps.get_model("sadrzaj", "CijenaGoriva")
    CijenaGoriva.objects.filter(vrsta__in=["ina_es95_premium", "ina_ed_premium"]).delete()
    for staro, novo in STARO_NOVO.items():
        CijenaGoriva.objects.filter(vrsta=novo).update(vrsta=staro)


class Migration(migrations.Migration):
    dependencies = [("sadrzaj", "0002_pocetni_podaci")]
    operations = [
        migrations.AlterField(
            model_name="cijenagoriva", name="vrsta",
            field=models.CharField(choices=[
                ("ina_es95", "Eurosuper 95 Class Plus"), ("ina_ed", "Eurodizel Class Plus"),
                ("ina_es95_premium", "Eurosuper 95 Class Plus Premium"),
                ("ina_ed_premium", "Eurodizel Class Plus Premium"), ("ina_plavi", "Eurodizel plavi")],
                max_length=20, verbose_name="vrsta goriva"),
        ),
        migrations.AlterField(
            model_name="cijenagoriva", name="izvor",
            field=models.CharField(default="INA – Ministarstvo gospodarstva (mzoe-gor.hr)", max_length=200,
                                   verbose_name="izvor"),
        ),
        migrations.RunPython(naprijed, natrag),
    ]
