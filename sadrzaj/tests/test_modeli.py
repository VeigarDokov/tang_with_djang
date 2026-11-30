"""Modeli: financijska godina, novost i datoteka korisnika."""
import datetime
import os
from decimal import Decimal

from django.core.files.base import ContentFile

from sadrzaj.models import Datoteka, FinancijskaGodina, Novost

from .pomoc import OsnovniTest


class FinancijskaGodinaTest(OsnovniTest):
    def test_dobit_i_marza(self):
        g = FinancijskaGodina(godina=2025, prihodi=Decimal("723000"), rashodi=Decimal("661000"))
        self.assertEqual(g.dobit, Decimal("62000"))
        self.assertAlmostEqual(float(g.marza), 8.575, places=3)

    def test_bez_prihoda_nema_marze(self):
        g = FinancijskaGodina(godina=2023, prihodi=Decimal("0"), rashodi=Decimal("3000"))
        self.assertEqual(g.dobit, Decimal("-3000"))
        self.assertIsNone(g.marza)

    def test_pocetni_podaci_s_reputacija_hr(self):
        """Migracija 0002 upisuje stvarne podatke 2023.-2025."""
        self.assertEqual(
            list(FinancijskaGodina.objects.order_by("godina").values_list("godina", "prihodi", "rashodi")),
            [(2023, Decimal("0.00"), Decimal("3000.00")), (2024, Decimal("308000.00"), Decimal("269000.00")),
             (2025, Decimal("723000.00"), Decimal("661000.00"))])


class NovostTest(OsnovniTest):
    def test_odlomci(self):
        n = Novost(naslov="x", datum=datetime.date(2026, 1, 1), sazetak="Prvi.\r\n\r\nDrugi.\n\n\n\nTreći.  ")
        self.assertEqual(n.odlomci(), ["Prvi.", "Drugi.", "Treći."])
        self.assertEqual(n.odlomci_en(), n.odlomci())  # bez engleskog teksta
        n.sazetak_en = "First.\n\nSecond."
        self.assertEqual(n.odlomci_en(), ["First.", "Second."])

    def test_kategorije(self):
        self.assertEqual(Novost(kategorija="partnerstvo").get_kategorija_display(), "Partnerstvo")
        self.assertEqual(Novost(kategorija="partnerstvo").kategorija_en(), "Partnership")
        self.assertEqual(Novost(kategorija="ugovori").kategorija_en(), "Contracts")
        self.assertEqual(Novost(kategorija="zaposljavanje").kategorija_en(), "Careers")

    def test_redoslijed_od_najnovije(self):
        self.ocisti_sadrzaj()
        self.novost("A", dana=1)
        self.novost("B", dana=3)
        self.novost("C", dana=2)
        self.assertEqual(list(Novost.objects.values_list("naslov", flat=True)), ["B", "C", "A"])


class DatotekaTest(OsnovniTest):
    def setUp(self):
        self.k = self.klijent()

    def dodaj(self, ime="Troškovnik ponuda.pdf", sadrzaj=b"%PDF" * 256, **kw):
        d = Datoteka(korisnik=self.k, **kw)
        d.datoteka.save(ime, ContentFile(sadrzaj), save=False)
        d.save()
        return d

    def test_spremanje(self):
        d = self.dodaj()
        self.assertTrue(d.datoteka.name.startswith(f"korisnik_{self.k.pk}/"))
        self.assertTrue(d.datoteka.name.endswith("_Troškovnik_ponuda.pdf"))
        self.assertEqual(d.ime_datoteke, os.path.basename(d.datoteka.name))
        self.assertEqual(d.velicina, 1024)
        self.assertTrue(os.path.exists(d.datoteka.path))

    def test_isto_ime_ne_prepisuje(self):
        a, b = self.dodaj("nacrt.dwg"), self.dodaj("nacrt.dwg")
        self.assertNotEqual(a.datoteka.name, b.datoteka.name)
        self.assertTrue(os.path.exists(a.datoteka.path) and os.path.exists(b.datoteka.path))

    def test_opasno_ime_datoteke(self):
        d = self.dodaj("../../settings.py")
        self.assertNotIn("..", d.datoteka.name)
        self.assertTrue(d.datoteka.name.startswith(f"korisnik_{self.k.pk}/"))

    def test_prikaz(self):
        d = self.dodaj(naziv="Ponuda")
        self.assertEqual((d.prikazni_naziv, d.nastavak, d.velicina_tekst()), ("Ponuda", "PDF", "1,0 KB"))
        d.naziv, d.velicina = "", 500
        self.assertEqual(d.velicina_tekst(), "500 B")
        self.assertTrue(d.prikazni_naziv.endswith(".pdf"))
        d.velicina = 5 * 1024 * 1024
        self.assertEqual(d.velicina_tekst(), "5,0 MB")

    def test_brisanje_brise_s_diska(self):
        d = self.dodaj()
        put = d.datoteka.path
        d.delete()
        self.assertFalse(os.path.exists(put))

    def test_brisanje_korisnika_brise_datoteke(self):
        putevi = [self.dodaj().datoteka.path, self.dodaj("b.xlsx").datoteka.path]
        self.k.delete()
        self.assertEqual(Datoteka.objects.count(), 0)
        self.assertFalse(any(os.path.exists(p) for p in putevi))
