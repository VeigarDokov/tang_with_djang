"""Zajednicke postavke za testove: obicna pohrana statickih datoteka i privremena mapa za datoteke korisnika."""
import datetime
import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.core.files.storage import FileSystemStorage
from django.test import TestCase, override_settings

from rango.models import ContactMessage
from sadrzaj.models import CijenaGoriva, CijenaStruje, Datoteka, FinancijskaGodina, Novost

User = get_user_model()

STORAGES_TEST = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    # u testovima nema collectstatic manifesta
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
LOZINKA = "Sigurna-Lozinka-2026"


@override_settings(STORAGES=STORAGES_TEST, ALLOWED_HOSTS=["testserver"])
class OsnovniTest(TestCase):
    """Datoteke korisnika u testovima idu u privremenu mapu koja se na kraju brise."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._tmp = tempfile.mkdtemp(prefix="sr_test_")
        polje = Datoteka._meta.get_field("datoteka")
        cls._stara_pohrana = polje.storage
        polje.storage = FileSystemStorage(location=cls._tmp)

    @classmethod
    def tearDownClass(cls):
        Datoteka._meta.get_field("datoteka").storage = cls._stara_pohrana
        shutil.rmtree(cls._tmp, ignore_errors=True)
        super().tearDownClass()

    @staticmethod
    def ocisti_sadrzaj():
        """Brise pocetne podatke iz migracije 0002 da test krene od praznog."""
        for model in (CijenaGoriva, CijenaStruje, FinancijskaGodina, Novost, ContactMessage):
            model.objects.all().delete()

    @staticmethod
    def admin(username="urednik"):
        return User.objects.create_user(username, password=LOZINKA, is_staff=True)

    @staticmethod
    def klijent(username="klijent"):
        return User.objects.create_user(username, password=LOZINKA)

    @staticmethod
    def financije_stvarne():
        """Podaci s reputacija.hr koje koristi stranica."""
        FinancijskaGodina.objects.create(godina=2023, prihodi=0, rashodi=3000)
        FinancijskaGodina.objects.create(godina=2024, prihodi=308000, rashodi=269000)
        FinancijskaGodina.objects.create(godina=2025, prihodi=723000, rashodi=661000)

    @staticmethod
    def novost(naslov="Probna", dana=0, **kw):
        kw.setdefault("sazetak", "Prvi odlomak.\n\nDrugi odlomak.")
        return Novost.objects.create(naslov=naslov, datum=datetime.date(2026, 11, 1) + datetime.timedelta(days=dana), **kw)
