"""Radni staz kod poslodavca i minuli rad (0,5 % za svaku napunjenu godinu)."""
import datetime
from decimal import Decimal
from unittest import mock

from django.test import SimpleTestCase

from sadrzaj.models import Zaposlenik

DANAS = datetime.date(2026, 11, 30)


def z(prijava, odjava=None, bruto="1000.00"):
    return Zaposlenik(datum_prijave=prijava, datum_odjave=odjava, bruto_placa=Decimal(bruto),
                      datum_rodenja=datetime.date(1990, 1, 1), funkcija="x")


@mock.patch("sadrzaj.models.timezone.localdate", return_value=DANAS)
class StazTest(SimpleTestCase):
    def test_zaposlen(self, _):
        r = z(datetime.date(2024, 1, 5))
        self.assertEqual(r.staz(), (2, 10, 26))
        self.assertEqual(r.staz_tekst, "2 god. 10 mj. 26 dana")
        self.assertEqual(r.minuli_rad, Decimal("1.0"))
        self.assertEqual(r.minuli_rad_tekst, "1 %")
        self.assertEqual(r.minuli_rad_iznos, Decimal("9.90"))  # 1000 € bruto vec ukljucuje 1 %

    def test_tocno_godina_i_pol(self, _):
        r = z(datetime.date(2025, 6, 1))
        self.assertEqual(r.staz(), (1, 6, 0))
        self.assertEqual(r.staz_tekst, "1 god. 6 mj.")
        self.assertEqual(r.minuli_rad_tekst, "0,5 %")

    def test_odjavljen_racuna_do_odjave(self, _):
        r = z(datetime.date(2016, 3, 1), datetime.date(2025, 2, 28))
        self.assertEqual(r.staz(), (9, 0, 0))
        self.assertEqual(r.minuli_rad_tekst, "4,5 %")

    def test_buduci_i_prvi_dan(self, _):
        self.assertEqual(z(datetime.date(2026, 12, 15)).staz_tekst, "–")
        self.assertEqual(z(DANAS).staz_tekst, "1 dan")
        self.assertEqual(z(DANAS).minuli_rad_tekst, "0 %")
        self.assertIsNone(z(DANAS).minuli_rad_iznos)

    def test_jos_ne_puna_godina(self, _):
        r = z(datetime.date(2025, 12, 2))  # dan prije napunjene godine
        self.assertEqual(r.staz(), (0, 11, 29))
        self.assertEqual(r.minuli_rad, 0)
        puna = z(datetime.date(2025, 12, 1))  # 1. 12. 2025. – 30. 11. 2026. = tocno godina
        self.assertEqual(puna.staz(), (1, 0, 0))
        self.assertEqual(puna.minuli_rad_tekst, "0,5\u00a0%")
        self.assertEqual(z(datetime.date(2025, 11, 30)).staz(), (1, 0, 1))

    def test_kratki_zapis_za_tablicu(self, _):
        self.assertEqual(z(datetime.date(2024, 1, 5)).staz_kratko, "2 g. 10 mj. 26 d.")
        self.assertEqual(z(datetime.date(2026, 3, 1)).staz_kratko, "9 mj.")
        self.assertEqual(z(datetime.date(2027, 1, 1)).staz_kratko, "–")


class LjepljivaTablicaTest(SimpleTestCase):
    def test_predlosci(self):
        from pathlib import Path
        from django.conf import settings
        b = Path(settings.BASE_DIR) / "sadrzaj/templates/sadrzaj"
        n = (b / "nadzorna.html").read_text(encoding="utf-8")
        base = (b / "portal_base.html").read_text(encoding="utf-8")
        self.assertIn('class="placa ljepljiva"', n)
        self.assertEqual(n.count('class="scroll tablica-okvir"'), 2)
        self.assertIn('<td data-lijevo class="ime" data-v="{{ z.ime_prezime }}">', n)
        self.assertIn("table.ljepljiva thead th{position:sticky;top:0", base)
        self.assertIn("@media (max-width:1099px)", base)
        self.assertIn("overscroll-behavior:auto", base)  # na dnu tablice stranica nastavlja skrolati
        self.assertNotIn("overscroll-behavior:contain", base)
        self.assertIn("table.ljepljiva td.ime{min-width:0;width:92px", base)  # nepomicni dio uzi od pola ekrana


class NapomenaZbrojaTest(SimpleTestCase):
    def test_napomena_uz_ukupno_i_odabrane(self):
        from pathlib import Path
        from django.conf import settings
        n = (Path(settings.BASE_DIR) / "sadrzaj/templates/sadrzaj/nadzorna.html").read_text(encoding="utf-8")
        self.assertEqual(n.count('class="napomena-zbroj"'), 2)
        for rijec in ("terenski", "topli obrok", "nagrade", "stimulacije", "božićnica", "regres", "prekovremeni"):
            self.assertIn(rijec, n)


class RazvrstavanjeTest(SimpleTestCase):
    def test_stupci_se_mogu_razvrstati(self):
        from pathlib import Path
        from django.conf import settings
        b = Path(settings.BASE_DIR) / "sadrzaj/templates/sadrzaj"
        n = (b / "nadzorna.html").read_text(encoding="utf-8")
        base = (b / "portal_base.html").read_text(encoding="utf-8")
        for naziv in ("Neto plaća", "Bruto plaća", "Trošak poslodavca", "Radni staž", "Minuli rad", "Datum prijave", "Ime i prezime"):
            self.assertIn(naziv + '<span class="razvrstaj-ikona"', n)
        self.assertIn('data-v="{{ z.staz_dani }}"', n)
        self.assertIn("aria-sort", base)
        self.assertIn('data-najvise-redova="10"', n)  # racunalo: najvise 10 radnika, ostali se skrolaju
        self.assertIn("srVisinaTablica", base)

    def test_staz_dani(self):
        import datetime
        from unittest import mock
        from sadrzaj.models import Zaposlenik
        with mock.patch("sadrzaj.models.timezone.localdate", return_value=datetime.date(2026, 11, 30)):
            self.assertEqual(Zaposlenik(datum_prijave=datetime.date(2026, 11, 1)).staz_dani, 30)
            self.assertEqual(Zaposlenik(datum_prijave=datetime.date(2026, 12, 1)).staz_dani, 0)
            self.assertEqual(Zaposlenik(datum_prijave=datetime.date(2026, 6, 1), datum_odjave=datetime.date(2026, 6, 30)).staz_dani, 30)
