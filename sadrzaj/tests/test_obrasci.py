"""Obrasci sucelja za upravljanje."""
from unittest import mock

from django.core.files.uploadedfile import SimpleUploadedFile

from sadrzaj.forms import DatotekaForm, FinancijskaGodinaForm, NoviKorisnikForm, NovostForm

from .pomoc import LOZINKA, OsnovniTest


class FinancijeFormTest(OsnovniTest):
    def test_ispravno(self):
        f = FinancijskaGodinaForm({"godina": 2026, "prihodi": "800000", "rashodi": "700000"})
        self.assertTrue(f.is_valid(), f.errors)

    def test_neispravna_godina_i_negativni_iznosi(self):
        f = FinancijskaGodinaForm({"godina": 1999, "prihodi": "-1", "rashodi": "-5"})
        self.assertFalse(f.is_valid())
        self.assertIn("godina", f.errors)
        self.assertIn("negativan", str(f.errors["prihodi"]))
        self.assertIn("rashodi", f.errors)

    def test_godina_vec_postoji(self):
        f = FinancijskaGodinaForm({"godina": 2025, "prihodi": "1", "rashodi": "1"})  # iz pocetnih podataka
        self.assertFalse(f.is_valid())
        self.assertIn("godina", f.errors)


class NovostFormTest(OsnovniTest):
    def test_obavezna_polja(self):
        f = NovostForm({})
        self.assertFalse(f.is_valid())
        self.assertTrue({"naslov", "datum", "sazetak", "kategorija"} <= set(f.errors))

    def test_nove_kategorije(self):
        for kat in ("partnerstvo", "ugovori"):
            f = NovostForm({"naslov": "x", "kategorija": kat, "datum": "2026-11-29", "sazetak": "Tekst."})
            self.assertTrue(f.is_valid(), f.errors)

    def test_neispravna_poveznica(self):
        f = NovostForm({"naslov": "x", "kategorija": "ostalo", "datum": "2026-11-29", "sazetak": "T",
                        "poveznica": "nije adresa"})
        self.assertIn("poveznica", f.errors)


class NoviKorisnikFormTest(OsnovniTest):
    def podaci(self, **kw):
        return {"username": "ivan.horvat", "password1": LOZINKA, "password2": LOZINKA, **kw}

    def test_novi_korisnik_nikad_nije_administrator(self):
        f = NoviKorisnikForm(self.podaci(is_staff="on", is_superuser="on", first_name="Ivan"))
        self.assertTrue(f.is_valid(), f.errors)
        u = f.save()
        self.assertFalse(u.is_staff or u.is_superuser)
        self.assertTrue(u.check_password(LOZINKA))

    def test_tvrtka(self):
        u = NoviKorisnikForm(self.podaci(last_name="Horvat", tvrtka="Primjer d.o.o.")).save()
        self.assertEqual(u.last_name, "Horvat · Primjer d.o.o.")
        u2 = NoviKorisnikForm(self.podaci(username="drugi", tvrtka="Općina X")).save()
        self.assertEqual(u2.last_name, "Općina X")

    def test_slaba_i_razlicita_lozinka(self):
        self.assertIn("password2", NoviKorisnikForm(self.podaci(password1="123", password2="123")).errors)
        self.assertIn("password2", NoviKorisnikForm(self.podaci(password2="Nesto-Drugo-99")).errors)

    def test_zauzeto_korisnicko_ime(self):
        self.klijent("ivan.horvat")
        self.assertIn("username", NoviKorisnikForm(self.podaci()).errors)


class DatotekaFormTest(OsnovniTest):
    def test_ispravna(self):
        f = DatotekaForm({}, {"datoteka": SimpleUploadedFile("a.pdf", b"x" * 10)})
        self.assertTrue(f.is_valid(), f.errors)
        self.assertEqual((f.instance.ime_datoteke, f.instance.velicina), ("a.pdf", 10))

    def test_bez_datoteke(self):
        self.assertIn("datoteka", DatotekaForm({}, {}).errors)

    def test_prevelika(self):
        with mock.patch("sadrzaj.forms.NAJVECA_DATOTEKA_MB", 0.001):
            f = DatotekaForm({}, {"datoteka": SimpleUploadedFile("velika.zip", b"x" * 2000)})
            self.assertIn("veća od", str(f.errors["datoteka"]))
