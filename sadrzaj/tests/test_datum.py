"""Polja za datum: prikaz i unos u obliku dan. mjesec. godina."""
import datetime

from django.test import SimpleTestCase

from sadrzaj.datum import DatumWidget, procitaj, u_tekst
from sadrzaj.forms import NovostForm, ZaposlenikForm


class DatumTest(SimpleTestCase):
    def test_citanje_raznih_oblika(self):
        d = datetime.date(2026, 11, 30)
        for t in ("30. 11. 2026.", "30.11.2026", "30.11.2026.", "30/11/2026", "30-11-2026", "2026-11-30", " 30 . 11 . 2026 "):
            self.assertEqual(procitaj(t), d, t)
        self.assertEqual(procitaj("5.3.2026"), datetime.date(2026, 3, 5))
        for t in ("", None, "31. 2. 2026.", "abc", "30. 13. 2026."):
            self.assertIsNone(procitaj(t), t)

    def test_prikaz(self):
        self.assertEqual(u_tekst(datetime.date(2026, 3, 5)), "5. 3. 2026.")
        html = DatumWidget().render("datum", datetime.date(2026, 11, 30), {"id": "id_datum"})
        self.assertIn('value="30. 11. 2026."', html)
        self.assertIn('type="text"', html)
        self.assertIn('placeholder="dd. mm. gggg."', html)
        self.assertIn("data-datum-gumb", html)
        self.assertIn('type="date" class="datum-kalendar"', html)

    def test_obrasci_koriste_novo_polje(self):
        self.assertIsInstance(NovostForm().fields["datum"].widget, DatumWidget)
        for f in ("datum_rodenja", "datum_prijave", "datum_odjave"):
            self.assertIsInstance(ZaposlenikForm().fields[f].widget, DatumWidget)

    def test_unos_u_hrvatskom_obliku(self):
        w = DatumWidget()
        self.assertEqual(w.value_from_datadict({"d": "30. 11. 2026."}, {}, "d"), "2026-11-30")
        self.assertEqual(w.value_from_datadict({"d": "krivo"}, {}, "d"), "krivo")
        f = NovostForm(data={"naslov": "Probna", "kategorija": NovostForm().fields["kategorija"].choices[1][0],
                             "datum": "1. 12. 2026.", "sazetak": "Tekst"})
        f.is_valid()
        self.assertNotIn("datum", f.errors)
        self.assertEqual(f.cleaned_data["datum"], datetime.date(2026, 12, 1))
        f2 = NovostForm(data={"datum": "32. 1. 2026."})
        f2.is_valid()
        self.assertIn("datum", f2.errors)
