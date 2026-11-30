"""Ovlasti korisnika u upravljanju: uloge, razine po dijelovima i zaštita glavnog administratora."""
import datetime
from decimal import Decimal

from django.contrib.auth import get_user_model

from rango.models import ContactMessage
from sadrzaj.models import FinancijskaGodina, Novost, Ovlasti, Zaposlenik, je_administrator, prava, razina

from .pomoc import LOZINKA, OsnovniTest

User = get_user_model()


def ovlasti_post(uloga, **razine):
    d = {"akcija": "ovlasti", "o-uloga": uloga}
    for dio, _, _ in Ovlasti.DIJELOVI:
        d[f"o-{dio}"] = str(razine.get(dio, 0))
    return d


class OvlastiTest(OsnovniTest):
    def setUp(self):
        self.glavni = User.objects.create_superuser("admin_glavni", password=LOZINKA)
        self.k = self.klijent("ivana")
        self.client.force_login(self.glavni)

    def dodijeli(self, u, uloga, **razine):
        return self.client.post(f"/upravljanje/korisnici/{u.pk}/", ovlasti_post(uloga, **razine), follow=True)

    def test_redoslijed_odjeljaka(self):
        h = self.client.get("/upravljanje/").content.decode()
        mjesta = [h.index(f'id="{x}"') for x in ("h-upiti", "h-kor", "h-zap", "h-fin", "h-nov", "h-cij")]
        self.assertEqual(mjesta, sorted(mjesta))
        self.assertIn("Glavni administrator", h)
        self.assertIn("zaštićen", h)

    def test_obicni_korisnik_nema_pristup(self):
        self.client.force_login(self.k)
        self.assertRedirects(self.client.get("/upravljanje/"), "/prijava/?next=/upravljanje/",
                             fetch_redirect_response=False)
        self.assertFalse(prava(self.k)["ikakav_pristup"])

    def test_prilagodeno(self):
        r = self.dodijeli(self.k, "prilagodeno", financije=2, upiti=1, cijene=1)
        self.assertContains(r, "Ovlasti su spremljene")
        self.k.refresh_from_db()
        self.assertTrue(self.k.is_staff)
        self.assertFalse(self.k.is_superuser)
        self.assertEqual((razina(self.k, "financije"), razina(self.k, "upiti"), razina(self.k, "novosti")), (2, 1, 0))
        ContactMessage.objects.create(name="A", email="a@primjer.hr", subject="Upit X", message="m")
        self.client.force_login(self.k)
        h = self.client.get("/upravljanje/").content.decode()
        for vidi in ('id="h-fin"', 'id="h-upiti"', 'id="h-cij"', "Upit X", "+ Dodaj godinu"):
            self.assertIn(vidi, h)
        for ne_vidi in ('id="h-nov"', 'id="h-kor"', 'id="h-zap"', "/upravljanje/upit/", "Osvježi cijene sada"):
            self.assertNotIn(ne_vidi, h)
        # uredivanje financija smije, novosti ne
        r = self.client.post("/upravljanje/financije/nova/", {"godina": 2026, "prihodi": 1, "rashodi": 1}, follow=True)
        self.assertTrue(FinancijskaGodina.objects.filter(godina=2026).exists())
        r = self.client.post("/upravljanje/novosti/nova/", {"naslov": "X", "kategorija": "ostalo",
                                                            "datum": "2026-11-30", "sazetak": "x"}, follow=True)
        self.assertContains(r, "Za to nemate ovlasti")
        self.assertFalse(Novost.objects.filter(naslov="X").exists())
        # upite smije samo citati
        u = ContactMessage.objects.get()
        self.client.post(f"/upravljanje/upit/{u.pk}/obrisi/")
        self.assertTrue(ContactMessage.objects.filter(pk=u.pk).exists())
        # ne moze dodjeljivati ovlasti ni otvoriti korisnike
        self.assertEqual(self.client.get(f"/upravljanje/korisnici/{self.glavni.pk}/").status_code, 302)

    def test_administrator(self):
        self.dodijeli(self.k, "administrator", financije=2)
        self.k.refresh_from_db()
        self.assertTrue(je_administrator(self.k))
        self.assertEqual(self.k.ovlasti.financije, 0)  # razine se kod administratora ne pamte
        self.client.force_login(self.k)
        h = self.client.get("/upravljanje/").content.decode()
        for x in ("h-upiti", "h-kor", "h-zap", "h-fin", "h-nov", "h-cij"):
            self.assertIn(f'id="{x}"', h)
        # ne moze glavnog administratora ni sebe
        for u in (self.glavni, self.k):
            self.assertEqual(self.client.get(f"/upravljanje/korisnici/{u.pk}/").status_code, 404)
            self.assertEqual(self.client.post(f"/upravljanje/korisnik/{u.pk}/obrisi/").status_code, 404)
        self.assertTrue(User.objects.filter(pk=self.glavni.pk, is_active=True, is_superuser=True).exists())
        # ali moze dodijeliti ovlasti drugom korisniku
        treci = self.klijent("treci")
        self.dodijeli(treci, "prilagodeno", novosti=2)
        self.assertEqual(razina(User.objects.get(pk=treci.pk), "novosti"), 2)

    def test_prilagodeno_s_korisnicima_ne_moze_dirati_administratore(self):
        admin2 = self.klijent("admin2")
        self.dodijeli(admin2, "administrator")
        self.dodijeli(self.k, "prilagodeno", korisnici=2)
        self.client.force_login(self.k)
        # ne moze promijeniti lozinku administratoru ni ga obrisati
        self.assertEqual(self.client.post(f"/upravljanje/korisnici/{admin2.pk}/", {
            "akcija": "lozinka", "l-new_password1": "Nova-Lozinka-777", "l-new_password2": "Nova-Lozinka-777"
        }).status_code, 404)
        self.assertEqual(self.client.post(f"/upravljanje/korisnik/{admin2.pk}/obrisi/").status_code, 404)
        # ni sebi dati vise ovlasti
        self.assertEqual(self.client.post(f"/upravljanje/korisnici/{self.k.pk}/", ovlasti_post("administrator")
                                          ).status_code, 404)
        obicni = self.klijent("obicni")
        r = self.client.post(f"/upravljanje/korisnici/{obicni.pk}/", ovlasti_post("administrator"), follow=True)
        self.assertContains(r, "Ovlasti dodjeljuje samo administrator")
        self.assertFalse(User.objects.get(pk=obicni.pk).is_staff)
        # obicnom korisniku smije dodati datoteku i promijeniti lozinku
        r = self.client.post(f"/upravljanje/korisnici/{obicni.pk}/", {
            "akcija": "lozinka", "l-new_password1": "Nova-Lozinka-777", "l-new_password2": "Nova-Lozinka-777"})
        self.assertTrue(User.objects.get(pk=obicni.pk).check_password("Nova-Lozinka-777"))

    def test_povratak_na_korisnika(self):
        self.dodijeli(self.k, "administrator")
        self.dodijeli(self.k, "korisnik")
        self.k.refresh_from_db()
        self.assertFalse(self.k.is_staff)
        self.client.force_login(self.k)
        self.assertEqual(self.client.get("/upravljanje/").status_code, 302)

    def test_zaposleni_bez_placa(self):
        u = User.objects.create_user("ivo", first_name="Ivo", last_name="Ivić")
        z = Zaposlenik.objects.create(korisnik=u, datum_rodenja=datetime.date(1990, 1, 1), funkcija="tesar",
                                      datum_prijave=datetime.date(2025, 1, 1), bruto_placa=Decimal("1234.56"))
        self.dodijeli(self.k, "prilagodeno", zaposleni=2, zaposleni_osjetljivo=0)
        self.client.force_login(self.k)
        h = self.client.get("/upravljanje/").content.decode()
        self.assertIn("Ivo Ivić", h)
        self.assertNotIn("1.234,56", h)
        self.assertNotIn("+ Novi zaposlenik", h)
        h = self.client.get(f"/upravljanje/zaposleni/{z.pk}/").content.decode()
        self.assertNotIn("1.234,56", h)
        self.assertNotIn('name="z-bruto_placa"', h)
        self.assertNotIn('name="z-datum_rodenja"', h)
        # uredivanje bez osjetljivih polja ne mijenja placu
        self.client.post(f"/upravljanje/zaposleni/{z.pk}/", {
            "akcija": "podaci", "z-ime": "Ivo", "z-prezime": "Ivić", "z-funkcija": "poslovođa",
            "z-datum_prijave": "2025-01-01", "z-radno_vrijeme": "puno", "z-racun_aktivan": "on",
            "z-bruto_placa": "9999"})
        z.refresh_from_db()
        self.assertEqual((z.funkcija, z.bruto_placa), ("poslovođa", Decimal("1234.56")))
        self.assertEqual(self.client.get("/upravljanje/zaposleni/novi/").status_code, 302)
        # osjetljivo bez pristupa zaposlenima ne vrijedi nista
        self.client.force_login(self.glavni)
        self.dodijeli(self.k, "prilagodeno", zaposleni=0, zaposleni_osjetljivo=2)
        self.assertEqual(razina(User.objects.get(pk=self.k.pk), "zaposleni_osjetljivo"), 0)

    def test_samo_pregled_zaposlenih(self):
        u = User.objects.create_user("ana", first_name="Ana", last_name="Anić")
        z = Zaposlenik.objects.create(korisnik=u, datum_rodenja=datetime.date(1990, 1, 1), funkcija="tesar",
                                      datum_prijave=datetime.date(2025, 1, 1), bruto_placa=Decimal("1000"))
        self.dodijeli(self.k, "prilagodeno", zaposleni=1, zaposleni_osjetljivo=1)
        self.client.force_login(self.k)
        h = self.client.get(f"/upravljanje/zaposleni/{z.pk}/").content.decode()
        self.assertIn("Samo pregled", h)
        self.assertIn("1.000,00 €", h)
        self.assertNotIn('name="akcija" value="podaci"', h)
        self.assertNotIn('value="lozinka"', h)
        r = self.client.post(f"/upravljanje/zaposleni/{z.pk}/", {"akcija": "lozinka", "l-new_password1": "Nova-Lozinka-777",
                                                                  "l-new_password2": "Nova-Lozinka-777"}, follow=True)
        self.assertContains(r, "Za to nemate ovlasti")

    def test_kartica_ovlasti_samo_administratoru(self):
        h = self.client.get(f"/upravljanje/korisnici/{self.k.pk}/").content.decode()
        self.assertIn('id="ovlasti"', h)
        self.assertIn('name="o-uloga"', h)
        drugi = self.klijent("drugi")
        self.dodijeli(self.k, "prilagodeno", korisnici=2)
        self.client.force_login(self.k)
        h = self.client.get(f"/upravljanje/korisnici/{drugi.pk}/").content.decode()
        self.assertNotIn('id="ovlasti"', h)

    def test_stari_racuni_osoblja_su_administratori(self):
        star = self.admin("stari_urednik")  # is_staff bez zapisa o ovlastima
        self.assertTrue(je_administrator(star))
        self.assertEqual(razina(star, "zaposleni_osjetljivo"), 2)
