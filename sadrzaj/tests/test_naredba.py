"""Naredba osvjezi_cijene (tjedno osvjezavanje cijena goriva i struje)."""
import datetime
from decimal import Decimal
from io import StringIO
from unittest import mock

from django.core.management import CommandError, call_command

from sadrzaj.izvori import GreskaIzvora
from sadrzaj.models import CijenaGoriva, CijenaStruje

from .pomoc import OsnovniTest

GORIVO = {"ina_es95": (Decimal("1.53"), 300), "ina_ed": (Decimal("1.79"), 300),
          "ina_es95_premium": (Decimal("1.67"), 250), "ina_ed_premium": (Decimal("2.02"), 250),
          "ina_plavi": (Decimal("1.26"), 200)}
STRUJA = {"jedinstvena_tarifa": Decimal("0.091324"), "visa_tarifa": Decimal("0.097189"),
          "niza_tarifa": Decimal("0.047688"), "vrijedi_od": datetime.date(2026, 10, 1),
          "vrijedi_do": datetime.date(2027, 3, 31)}
SRIJEDA = datetime.date(2026, 12, 2)
NEDJELJA = datetime.date(2026, 11, 29)


class OsvjeziCijeneTest(OsnovniTest):
    def setUp(self):
        self.ocisti_sadrzaj()
        self.p_gorivo = mock.patch("sadrzaj.izvori.preuzmi_gorivo", return_value=dict(GORIVO))
        self.p_struja = mock.patch("sadrzaj.izvori.preuzmi_struju", return_value=dict(STRUJA))
        self.gorivo = self.p_gorivo.start()
        self.struja = self.p_struja.start()
        self.addCleanup(mock.patch.stopall)

    def pokreni(self, *args, danas=SRIJEDA):
        out = StringIO()
        with mock.patch("django.utils.timezone.localdate", return_value=danas):
            call_command("osvjezi_cijene", *args, stdout=out)
        return out.getvalue()

    def test_sprema_sve_cijene(self):
        izlaz = self.pokreni()
        self.assertEqual(CijenaGoriva.objects.count(), 5)
        self.assertEqual(CijenaStruje.objects.count(), 1)
        es95 = CijenaGoriva.objects.get(vrsta="ina_es95")
        self.assertEqual((es95.cijena, es95.promjena, es95.datum), (Decimal("1.53"), 0, SRIJEDA))
        self.assertIn("spremljene", izlaz)

    def test_promjena_u_odnosu_na_zadnju_razlicitu_cijenu(self):
        CijenaGoriva.objects.create(vrsta="ina_es95", cijena=Decimal("1.58"), datum=SRIJEDA - datetime.timedelta(days=7))
        self.pokreni()
        self.assertEqual(CijenaGoriva.objects.filter(vrsta="ina_es95").first().promjena, Decimal("-0.05"))
        # sljedeci tjedan ista cijena: promjena (pad) ostaje vidljiva
        self.pokreni(danas=SRIJEDA + datetime.timedelta(days=7))
        z = CijenaGoriva.objects.filter(vrsta="ina_es95").first()
        self.assertEqual((z.cijena, z.promjena), (Decimal("1.53"), Decimal("-0.05")))
        # poskupljenje
        self.gorivo.return_value = {**GORIVO, "ina_es95": (Decimal("1.60"), 300)}
        self.pokreni(danas=SRIJEDA + datetime.timedelta(days=14))
        self.assertEqual(CijenaGoriva.objects.filter(vrsta="ina_es95").first().promjena, Decimal("0.07"))

    def test_tjedno_preskace_ostale_dane(self):
        izlaz = self.pokreni("--tjedno", danas=NEDJELJA)
        self.assertIn("preskačem", izlaz)
        self.gorivo.assert_not_called()
        self.assertEqual(CijenaGoriva.objects.count(), 0)

    def test_tjedno_radi_srijedom_i_na_odabrani_dan(self):
        self.pokreni("--tjedno")
        self.assertEqual(CijenaGoriva.objects.count(), 5)
        self.pokreni("--tjedno", "--dan", "nedjelja", danas=NEDJELJA)
        self.assertEqual(CijenaGoriva.objects.count(), 10)

    def test_proba_ne_sprema(self):
        izlaz = self.pokreni("--proba")
        self.assertIn("1.53", izlaz)
        self.assertEqual(CijenaGoriva.objects.count() + CijenaStruje.objects.count(), 0)

    def test_samo_gorivo_i_samo_struja(self):
        self.pokreni("--samo-gorivo")
        self.struja.assert_not_called()
        self.pokreni("--samo-struja")
        self.assertEqual(self.gorivo.call_count, 1)
        self.assertEqual(CijenaStruje.objects.count(), 1)

    def test_ista_cijena_struje_se_ne_duplicira(self):
        self.pokreni("--samo-struja")
        izlaz = self.pokreni("--samo-struja")
        self.assertEqual(CijenaStruje.objects.count(), 1)
        self.assertIn("nije se promijenila", izlaz)

    def test_greska_izvora_zadrzava_stare_podatke(self):
        CijenaGoriva.objects.create(vrsta="ina_es95", cijena=Decimal("1.50"), datum=SRIJEDA)
        self.gorivo.side_effect = GreskaIzvora("mzoe-gor.hr ne radi")
        with self.assertRaisesRegex(CommandError, "zadržani su zadnji"):
            self.pokreni()
        self.assertEqual(CijenaGoriva.objects.count(), 1)
        # struja je svejedno osvjezena
        self.assertEqual(CijenaStruje.objects.count(), 1)
