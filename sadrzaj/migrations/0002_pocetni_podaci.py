"""Pocetni podaci: dosadasnji podaci sa stranice (stanje 29. 11. 2026.)."""
import datetime
from decimal import Decimal

from django.db import migrations

SOLTA = ("https://www.solta.hr/zapocinje-rekonstrukcija-kulturno-informativnog-centra-gornje-selo"
         ".artDQol.php")


def napuni(apps, schema_editor):
    CijenaGoriva = apps.get_model("sadrzaj", "CijenaGoriva")
    CijenaStruje = apps.get_model("sadrzaj", "CijenaStruje")
    FinancijskaGodina = apps.get_model("sadrzaj", "FinancijskaGodina")
    Novost = apps.get_model("sadrzaj", "Novost")
    dan = datetime.date(2026, 11, 25)
    for vrsta, cijena, promjena in [("eurosuper95", "1.53", "-0.03"), ("eurodizel", "1.79", "-0.03"),
                                    ("plavi_dizel", "1.26", "-0.06")]:
        CijenaGoriva.objects.create(vrsta=vrsta, cijena=Decimal(cijena), promjena=Decimal(promjena), datum=dan,
                                    izvor="Vlada RH / Ministarstvo gospodarstva")
    CijenaStruje.objects.create(jedinstvena_tarifa=Decimal("0.091324"), visa_tarifa=Decimal("0.097189"),
                                niza_tarifa=Decimal("0.047688"), vrijedi_od=datetime.date(2026, 10, 1),
                                vrijedi_do=datetime.date(2027, 3, 31))
    for godina, prihodi, rashodi in [(2023, 0, 3000), (2024, 308000, 269000), (2025, 723000, 661000)]:
        FinancijskaGodina.objects.create(godina=godina, prihodi=Decimal(prihodi), rashodi=Decimal(rashodi),
                                         napomena="Izvor: reputacija.hr (zaokruženo na tisuće eura)")
    Novost.objects.create(
        naslov="Rekonstrukcija Kulturno-informativnog centra Gornje Selo na Šolti",
        naslov_en="Reconstruction of the Gornje Selo Cultural and Information Centre on Šolta",
        kategorija="projekti", datum=datetime.date(2026, 4, 15),
        sazetak=("Smart Relay d.o.o. potpisao je s Općinom Šolta ugovor o rekonstrukciji Kulturno-informativnog "
                 "centra u Gornjem Selu. Bivša školska zgrada bit će obnovljena i prenamijenjena u suvremeni "
                 "prostor za kulturni i društveni život otoka.\n\n"
                 "Projekt se sufinancira bespovratnim sredstvima Europske unije kroz Integrirani teritorijalni "
                 "program 2021. – 2027., namijenjen pametnim i održivim otocima. Ugovor je u ime izvođača "
                 "potpisao direktor Stipe Labrović."),
        sazetak_en=("Smart Relay d.o.o. has signed a contract with the Municipality of Šolta to reconstruct the "
                    "Cultural and Information Centre in Gornje Selo. The former school building will be renovated "
                    "and converted into a modern space for the island’s cultural and social life.\n\n"
                    "The project is co-funded by EU grants through the Integrated Territorial Programme "
                    "2021 – 2027 for smart and sustainable islands. The contract was signed on behalf of the "
                    "contractor by director Stipe Labrović."),
        podatak_1="≈ 1,2 mil. €", podatak_1_opis="vrijednost ugovorenih radova",
        podatak_1_opis_en="value of contracted works",
        podatak_2="EU · ITP", podatak_2_opis="sufinanciranje 2021. – 2027.",
        podatak_2_opis_en="co-funding 2021 – 2027",
        poveznica=SOLTA, poveznica_naziv="solta.hr")


def isprazni(apps, schema_editor):
    for m in ("CijenaGoriva", "CijenaStruje", "FinancijskaGodina", "Novost"):
        apps.get_model("sadrzaj", m).objects.all().delete()


class Migration(migrations.Migration):
    dependencies = [("sadrzaj", "0001_initial")]
    operations = [migrations.RunPython(napuni, isprazni)]
