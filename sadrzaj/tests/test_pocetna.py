"""Priprema podataka za pocetnu stranicu: oblikovanje brojeva, cijene, financije i novosti."""
import datetime
from decimal import Decimal
from unittest import mock

from sadrzaj import pocetna
from sadrzaj.models import CijenaGoriva, CijenaStruje, FinancijskaGodina, Novost

from .pomoc import OsnovniTest

DANAS = datetime.date(2026, 11, 29)


class OblikovanjeTest(OsnovniTest):
    def test_broj(self):
        self.assertEqual(pocetna.broj(Decimal("1234.567"), 2, "hr"), "1.234,57")
        self.assertEqual(pocetna.broj(Decimal("1234.567"), 2, "en"), "1,234.57")
        self.assertEqual(pocetna.broj(Decimal("0.5"), 0, "hr"), "1")  # zaokruzivanje na pola prema gore

    def test_eur(self):
        self.assertEqual(pocetna.eur(723000, "hr"), "723 tis. €")
        self.assertEqual(pocetna.eur(723000, "en"), "€723k")
        self.assertEqual(pocetna.eur(-3000, "hr"), "−3 tis. €")
        self.assertEqual(pocetna.eur(1250000, "hr"), "1,25 mil. €")
        self.assertEqual(pocetna.eur(1250000, "en"), "€1.25M")
        self.assertEqual(pocetna.eur(0, "hr"), "0 €")

    def test_postotak(self):
        self.assertEqual(pocetna.postotak(Decimal("134.7"), "hr"), "+135\u00a0%")
        self.assertEqual(pocetna.postotak(-5, "en"), "−5%")
        self.assertEqual(pocetna.postotak(-5, "hr", predznak=False), "5\u00a0%")

    def test_datum(self):
        self.assertEqual(pocetna.datum(DANAS, "hr"), "29. 11. 2026.")
        self.assertEqual(pocetna.datum(datetime.date(2026, 3, 5), "en"), "5 Mar 2026")


class KontekstTest(OsnovniTest):
    def setUp(self):
        self.ocisti_sadrzaj()

    def kontekst(self, lang="hr"):
        with mock.patch("django.utils.timezone.localdate", return_value=DANAS):
            return pocetna.kontekst()["sr"][lang]

    def test_prazna_baza(self):
        d = self.kontekst()
        self.assertEqual((d["gorivo"], d["struja"], d["fin"], d["novosti"], d["novost_traka"]),
                         (None, None, None, [], None))

    def test_gorivo_ina(self):
        CijenaGoriva.objects.create(vrsta="ina_es95", cijena=Decimal("1.53"), promjena=Decimal("-0.02"), datum=DANAS)
        CijenaGoriva.objects.create(vrsta="ina_ed", cijena=Decimal("1.79"), promjena=Decimal("0.03"), datum=DANAS)
        CijenaGoriva.objects.create(vrsta="ina_plavi", cijena=Decimal("1.26"), datum=DANAS)
        g = self.kontekst()["gorivo"]
        es95, ed, plavi = g["stavke"]
        self.assertEqual(es95["naziv"], "INA Eurosuper 95 Class Plus")
        self.assertEqual((es95["cijena"], es95["promjena"], es95["pada"]), ("1,53 €/l", "▼ 0,02", True))
        self.assertEqual((ed["promjena"], ed["pada"]), ("▲ 0,03", False))
        self.assertEqual(plavi["promjena"], "")
        self.assertEqual(g["napomena"], "· stanje 29. 11. 2026.")
        en = self.kontekst("en")["gorivo"]["stavke"]
        self.assertEqual((en[0]["cijena"], en[1]["naziv"]), ("€1.53/l", "INA Eurodiesel Class Plus"))

    def test_zastarjelo_gorivo_se_ne_prikazuje(self):
        CijenaGoriva.objects.create(vrsta="ina_es95", cijena=Decimal("1.53"), datum=DANAS - datetime.timedelta(days=11))
        self.assertIsNone(self.kontekst()["gorivo"])
        CijenaGoriva.objects.create(vrsta="ina_ed", cijena=Decimal("1.79"), datum=DANAS - datetime.timedelta(days=10))
        self.assertEqual(len(self.kontekst()["gorivo"]["stavke"]), 1)

    def test_struja(self):
        CijenaStruje.objects.create(jedinstvena_tarifa=Decimal("0.091324"), visa_tarifa=Decimal("0.097189"),
                                    niza_tarifa=Decimal("0.047688"), vrijedi_do=datetime.date(2027, 3, 31))
        s = self.kontekst()["struja"]
        self.assertEqual((s["jt"], s["vt"], s["nt"]), ("0,0913 €/kWh", "0,0972", "0,0477"))
        self.assertEqual(self.kontekst("en")["struja"]["jt"], "€0.0913/kWh")

    def test_istekla_cijena_struje_se_ne_prikazuje(self):
        CijenaStruje.objects.create(jedinstvena_tarifa=Decimal("0.09"), visa_tarifa=Decimal("0.1"),
                                    niza_tarifa=Decimal("0.05"), vrijedi_do=DANAS - datetime.timedelta(days=1))
        self.assertIsNone(self.kontekst()["struja"])

    def test_financije_stvarni_podaci(self):
        self.financije_stvarne()
        f = self.kontekst()["fin"]
        z = f["zadnja"]
        self.assertEqual((z["godina"], z["prihodi"], z["rashodi"], z["dobit"]),
                         (2025, "723 tis. €", "661 tis. €", "62 tis. €"))
        self.assertEqual(z["rast_prihoda"], "+135\u00a0% u odnosu na 2024.")
        self.assertEqual(z["rast_dobiti"], "+59\u00a0% u odnosu na 2024.")
        self.assertEqual(z["marza"], "8,6 % prihoda")
        self.assertEqual(z["naslov"], "Prihodi u 2025. porasli su za 135\u00a0%")
        r2023, r2024, r2025 = f["redovi"]
        self.assertEqual(r2023["oznaka"], "Godina osnivanja")
        self.assertTrue(r2023["gubitak"])
        self.assertEqual(r2023["dobit"], "−3 tis. €")
        self.assertEqual(r2024["oznaka"], "Prva puna godina")
        self.assertIsNone(r2024["rast_dobiti"])  # prethodna dobit je negativna
        self.assertEqual((r2025["rast_prihoda_t"], r2025["traka_prihoda"], r2025["traka_rashoda"]),
                         ("+135\u00a0%", "▲ 135\u00a0%", "▲ 146\u00a0%"))
        self.assertEqual(self.kontekst("en")["fin"]["zadnja"]["naslov"], "Revenue grew 135% in 2025")

    def test_pad_prihoda(self):
        self.financije_stvarne()
        FinancijskaGodina.objects.create(godina=2026, prihodi=650000, rashodi=600000)
        f = self.kontekst()["fin"]
        z, r = f["zadnja"], f["redovi"][-1]
        self.assertTrue(r["prihodi_pad"])
        self.assertTrue(r["traka_prihoda"].startswith("▼"))
        self.assertIn("pali su za 10\u00a0%", z["naslov"])

    def test_najvise_pet_godina(self):
        for g in range(2019, 2027):
            FinancijskaGodina.objects.create(godina=g, prihodi=100000 + g, rashodi=90000)
        godine = [r["godina"] for r in self.kontekst()["fin"]["redovi"]]
        self.assertEqual(godine, [2022, 2023, 2024, 2025, 2026])

    def test_novosti(self):
        self.novost("Skrivena", dana=9, objavljeno=False)
        self.novost("Starija", dana=1, na_traci=True)
        self.novost("Ugovor potpisan", dana=5, naslov_en="Contract signed", kategorija="ugovori", na_traci=False,
                    podatak_1="1,2 mil. €", podatak_1_opis="vrijednost", podatak_1_opis_en="value")
        hr, en = self.kontekst(), self.kontekst("en")
        self.assertEqual([n["naslov"] for n in hr["novosti"]], ["Ugovor potpisan", "Starija"])
        self.assertEqual(hr["novosti"][0]["kategorija"], "Ugovori")
        self.assertEqual(hr["novosti"][0]["datum"], "6. 11. 2026.")
        self.assertEqual(hr["novosti"][0]["odlomci"], ["Prvi odlomak.", "Drugi odlomak."])
        self.assertEqual(hr["novosti"][0]["podaci"], [("1,2 mil. €", "vrijednost")])
        self.assertEqual(en["novosti"][0]["podaci"], [("1,2 mil. €", "value")])
        self.assertEqual((en["novosti"][0]["naslov"], en["novosti"][0]["kategorija"]), ("Contract signed", "Contracts"))
        self.assertEqual(en["novosti"][1]["naslov"], "Starija")  # bez prijevoda prikazuje se hrvatski
        # na traci je najnovija novost oznacena za traku
        self.assertEqual(hr["novost_traka"]["naslov"], "Starija")


class KratkiIznosiTest(OsnovniTest):
    def test_kratko(self):
        self.assertEqual(pocetna.eur_kratko(Decimal("723000"), "hr"), "723")
        self.assertEqual(pocetna.eur_kratko(Decimal("-3000"), "hr"), "−3")
        self.assertEqual(pocetna.eur_kratko(Decimal("1234000"), "hr"), "1.234")
        self.assertEqual(pocetna.eur_kratko(0, "en"), "0")

    def test_na_stranici_oba_oblika(self):
        self.ocisti_sadrzaj()
        self.financije_stvarne()
        h = self.client.get("/").content.decode()
        self.assertIn('<span class="sr-v-pun">723 tis. €</span><span class="sr-v-kr">723</span>', h)
        self.assertIn('<span class="sr-v-kr">u tis. €</span>', h)
        self.assertIn('<span class="sr-v-kr">in € thousands</span>', h)
