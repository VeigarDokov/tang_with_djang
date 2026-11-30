"""Korisnicko sucelje: prijava, upravljanje sadrzajem, korisnici, datoteke i upiti."""
import datetime
import os
from unittest import mock

from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile

from rango.models import ContactMessage
from sadrzaj.models import Datoteka, FinancijskaGodina, Novost

from .pomoc import LOZINKA, OsnovniTest, User

UPRAVLJANJE = ["/upravljanje/", "/upravljanje/financije/nova/", "/upravljanje/novosti/nova/",
               "/upravljanje/korisnici/novi/"]


class PrijavaTest(OsnovniTest):
    def setUp(self):
        self.a = self.admin()
        self.k = self.klijent()

    def prijava(self, username, lozinka=LOZINKA, **kw):
        return self.client.post("/prijava/", {"username": username, "password": lozinka, **kw})

    def test_stranica_prijave(self):
        r = self.client.get("/prijava/")
        self.assertContains(r, "Korisničko ime")
        self.assertContains(r, "csrfmiddlewaretoken")

    def test_pogresna_lozinka(self):
        r = self.prijava("urednik", "kriva")
        self.assertContains(r, "Pogrešno korisničko ime ili lozinka.")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_administrator_ide_u_upravljanje(self):
        self.assertRedirects(self.prijava("urednik"), "/upravljanje/")

    def test_korisnik_ide_na_svoje_datoteke(self):
        self.assertRedirects(self.prijava("klijent"), "/moje-datoteke/")

    def test_next(self):
        self.assertRedirects(self.prijava("urednik", next="/upravljanje/novosti/nova/"), "/upravljanje/novosti/nova/")
        self.client.logout()
        # korisnik ne moze preko next u upravljanje
        self.assertRedirects(self.prijava("klijent", next="/upravljanje/"), "/moje-datoteke/")
        self.client.logout()
        # vanjska adresa se ne prihvaca
        self.assertRedirects(self.prijava("urednik", next="https://zlo.example/"), "/upravljanje/")

    def test_iskljucen_racun(self):
        self.k.is_active = False
        self.k.save()
        self.assertContains(self.prijava("klijent"), "Pogrešno korisničko ime ili lozinka.")

    def test_vec_prijavljen(self):
        self.client.force_login(self.k)
        self.assertRedirects(self.client.get("/prijava/"), "/moje-datoteke/")

    def test_odjava_samo_post(self):
        self.client.force_login(self.a)
        self.assertEqual(self.client.get("/odjava/").status_code, 405)
        self.assertRedirects(self.client.post("/odjava/"), "/")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_upravljanje_trazi_administratora(self):
        for url in UPRAVLJANJE:
            r = self.client.get(url)
            self.assertRedirects(r, f"/prijava/?next={url}", fetch_redirect_response=False)
        self.client.force_login(self.k)
        for url in UPRAVLJANJE:
            self.assertEqual(self.client.get(url).status_code, 302, url)
        self.assertEqual(self.client.post("/upravljanje/osvjezi-cijene/").status_code, 302)

    def test_stara_prijava_vodi_na_novu(self):
        self.assertRedirects(self.client.get("/rango/login/"), "/prijava/", status_code=301)


class UpravljanjeSadrzajemTest(OsnovniTest):
    def setUp(self):
        self.client.force_login(self.admin())

    def test_nadzorna(self):
        ContactMessage.objects.create(name="Ana", email="ana@primjer.hr", subject="Tvrtka d.o.o.", message="Upit")
        r = self.client.get("/upravljanje/")
        for tekst in ("Upiti s web stranice", "Financije", "Novosti", "Korisnici i datoteke",
                      "Cijene goriva (INA) i struje (HEP)", "ana@primjer.hr", "2025."):
            self.assertContains(r, tekst)

    def test_financije_dodaj_uredi_obrisi(self):
        r = self.client.post("/upravljanje/financije/nova/", {"godina": 2026, "prihodi": "900000", "rashodi": "800000"})
        self.assertRedirects(r, "/upravljanje/")
        g = FinancijskaGodina.objects.get(godina=2026)
        self.assertEqual(g.dobit, 100000)
        self.client.post(f"/upravljanje/financije/{g.pk}/", {"godina": 2026, "prihodi": "950000", "rashodi": "800000"})
        g.refresh_from_db()
        self.assertEqual(g.prihodi, 950000)
        # pocetna odmah prikazuje novu godinu
        self.assertContains(self.client.get("/"), "950 tis. €")
        self.assertContains(self.client.get(f"/upravljanje/financije/{g.pk}/obrisi/"), "Obrisati financijsku godinu?")
        self.client.post(f"/upravljanje/financije/{g.pk}/obrisi/")
        self.assertFalse(FinancijskaGodina.objects.filter(godina=2026).exists())

    def test_financije_greska(self):
        r = self.client.post("/upravljanje/financije/nova/", {"godina": 2026, "prihodi": "-5", "rashodi": "1"})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "negativan")

    def test_novost_dodaj_uredi_obrisi(self):
        podaci = {"naslov": "Potpisan ugovor za vrtić", "kategorija": "ugovori", "datum": "2026-11-28",
                  "sazetak": "Prvi odlomak.\n\nDrugi odlomak.", "objavljeno": "on", "naslov_en": "Kindergarten contract"}
        self.assertRedirects(self.client.post("/upravljanje/novosti/nova/", podaci), "/upravljanje/")
        n = Novost.objects.get(naslov="Potpisan ugovor za vrtić")
        self.assertFalse(n.na_traci)  # kvacica nije poslana
        r = self.client.get("/")
        self.assertContains(r, "Potpisan ugovor za vrtić")
        self.assertContains(r, "Kindergarten contract")
        self.client.post(f"/upravljanje/novosti/{n.pk}/", {**podaci, "objavljeno": ""})
        self.assertNotContains(self.client.get("/"), "Potpisan ugovor za vrtić")
        self.client.post(f"/upravljanje/novost/{n.pk}/obrisi/")
        self.assertFalse(Novost.objects.filter(pk=n.pk).exists())

    def test_nepoznata_vrsta_brisanja(self):
        self.assertEqual(self.client.get("/upravljanje/nesto/1/obrisi/").status_code, 404)
        self.assertEqual(self.client.get("/upravljanje/novost/9999/obrisi/").status_code, 404)

    def test_osvjezi_cijene(self):
        self.assertEqual(self.client.get("/upravljanje/osvjezi-cijene/").status_code, 405)
        with mock.patch("sadrzaj.portal.call_command") as cc:
            r = self.client.post("/upravljanje/osvjezi-cijene/", follow=True)
        cc.assert_called_once()
        self.assertContains(r, "Cijene su osvježene.")
        with mock.patch("sadrzaj.portal.call_command", side_effect=Exception("HEP ne radi")):
            r = self.client.post("/upravljanje/osvjezi-cijene/", follow=True)
        self.assertContains(r, "Osvježavanje nije uspjelo: HEP ne radi")

    def test_upit_brisanje(self):
        u = ContactMessage.objects.create(name="Ana", email="ana@primjer.hr", subject="X", message="Y")
        self.assertContains(self.client.get(f"/upravljanje/upit/{u.pk}/obrisi/"), "Obrisati upit?")
        r = self.client.post(f"/upravljanje/upit/{u.pk}/obrisi/")
        self.assertRedirects(r, "/upravljanje/#h-upiti", fetch_redirect_response=False)
        self.assertFalse(ContactMessage.objects.exists())


class KorisniciTest(OsnovniTest):
    def setUp(self):
        self.a = self.admin()
        self.client.force_login(self.a)

    def novi(self, username="ivan", **kw):
        r = self.client.post("/upravljanje/korisnici/novi/", {
            "username": username, "password1": LOZINKA, "password2": LOZINKA, "first_name": "Ivan", **kw})
        return r, User.objects.filter(username=username).first()

    def upload(self, u, ime="ponuda.pdf", sadrzaj=b"%PDF-1.4 probni", **kw):
        return self.client.post(f"/upravljanje/korisnici/{u.pk}/", {
            "akcija": "datoteka", "d-datoteka": SimpleUploadedFile(ime, sadrzaj), **kw})

    def test_dodaj_korisnika(self):
        r, u = self.novi(tvrtka="Primjer d.o.o.", email="ivan@primjer.hr")
        self.assertRedirects(r, f"/upravljanje/korisnici/{u.pk}/")
        self.assertFalse(u.is_staff)
        self.assertEqual(u.email, "ivan@primjer.hr")
        self.assertContains(self.client.get("/upravljanje/"), "ivan")

    def test_slaba_lozinka(self):
        r = self.client.post("/upravljanje/korisnici/novi/", {"username": "x", "password1": "123", "password2": "123"})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(User.objects.filter(username="x").exists())

    def test_datoteke(self):
        _, u = self.novi()
        self.assertRedirects(self.upload(u, **{"d-opis": "Verzija 2"}), f"/upravljanje/korisnici/{u.pk}/")
        d = Datoteka.objects.get(korisnik=u)
        self.assertEqual((d.ime_datoteke, d.opis), ("ponuda.pdf", "Verzija 2"))
        r = self.client.get(f"/upravljanje/korisnici/{u.pk}/")
        self.assertContains(r, "ponuda.pdf")
        self.assertContains(r, "Verzija 2")
        # bez datoteke -> greska, nista se ne sprema
        r = self.client.post(f"/upravljanje/korisnici/{u.pk}/", {"akcija": "datoteka"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Datoteka.objects.count(), 1)
        put = d.datoteka.path
        self.assertRedirects(self.client.post(f"/upravljanje/datoteka/{d.pk}/obrisi/"), f"/upravljanje/korisnici/{u.pk}/")
        self.assertFalse(os.path.exists(put))

    def test_podaci_lozinka_i_iskljucivanje(self):
        _, u = self.novi()
        self.client.post(f"/upravljanje/korisnici/{u.pk}/", {
            "akcija": "podaci", "p-first_name": "Marko", "p-last_name": "Općina", "p-email": "m@o.hr"})
        u.refresh_from_db()
        self.assertEqual((u.first_name, u.is_active), ("Marko", False))  # kvacica "aktivan" nije poslana
        self.client.post(f"/upravljanje/korisnici/{u.pk}/", {
            "akcija": "podaci", "p-first_name": "Marko", "p-is_active": "on"})
        self.client.post(f"/upravljanje/korisnici/{u.pk}/", {
            "akcija": "lozinka", "l-new_password1": "Nova-Lozinka-777", "l-new_password2": "Nova-Lozinka-777"})
        u.refresh_from_db()
        self.assertTrue(u.is_active and u.check_password("Nova-Lozinka-777"))

    def test_obrisi_korisnika(self):
        _, u = self.novi()
        self.upload(u)
        put = Datoteka.objects.get().datoteka.path
        self.assertContains(self.client.get(f"/upravljanje/korisnik/{u.pk}/obrisi/"), "Obrisat će se i sve datoteke")
        self.client.post(f"/upravljanje/korisnik/{u.pk}/obrisi/")
        self.assertFalse(User.objects.filter(pk=u.pk).exists())
        self.assertFalse(os.path.exists(put))

    def test_glavni_administrator_i_vlastiti_racun_zasticeni(self):
        glavni = User.objects.create_superuser("glavni", password="x-Lozinka-123")
        for u in (glavni, self.a):
            self.assertEqual(self.client.post(f"/upravljanje/korisnik/{u.pk}/obrisi/").status_code, 404)
            self.assertEqual(self.client.get(f"/upravljanje/korisnici/{u.pk}/").status_code, 404)
        self.assertTrue(User.objects.filter(pk__in=[glavni.pk, self.a.pk]).count() == 2)
        # drugog administratora administrator smije obrisati
        drugi = self.admin("drugi_admin")
        self.client.post(f"/upravljanje/korisnik/{drugi.pk}/obrisi/")
        self.assertFalse(User.objects.filter(pk=drugi.pk).exists())


class PreuzimanjeTest(OsnovniTest):
    def setUp(self):
        self.k1, self.k2 = self.klijent("prvi"), self.klijent("drugi")
        self.d = Datoteka(korisnik=self.k1, opis="Ponudbeni troškovnik")
        self.d.datoteka.save("Troškovnik.xlsx", ContentFile(b"sadrzaj-datoteke"), save=False)
        self.d.ime_datoteke = "Troškovnik.xlsx"
        self.d.save()
        self.url = f"/moje-datoteke/{self.d.pk}/preuzmi/"

    def test_vlasnik_vidi_i_preuzima(self):
        self.client.force_login(self.k1)
        r = self.client.get("/moje-datoteke/")
        self.assertContains(r, "Troškovnik.xlsx")
        self.assertContains(r, "Ponudbeni troškovnik")
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(b"".join(r.streaming_content), b"sadrzaj-datoteke")
        self.assertIn("attachment", r["Content-Disposition"])
        self.assertIn("Tro%C5%A1kovnik.xlsx", r["Content-Disposition"])

    def test_drugi_korisnik_ne_vidi_tudje(self):
        self.client.force_login(self.k2)
        self.assertNotContains(self.client.get("/moje-datoteke/"), "Troškovnik")
        self.assertContains(self.client.get("/moje-datoteke/"), "nemate datoteka")
        self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_bez_prijave(self):
        self.assertRedirects(self.client.get(self.url), f"/prijava/?next={self.url}", fetch_redirect_response=False)
        self.assertRedirects(self.client.get("/moje-datoteke/"), "/prijava/?next=/moje-datoteke/",
                             fetch_redirect_response=False)

    def test_iskljucen_korisnik(self):
        self.client.force_login(self.k1)
        self.k1.is_active = False
        self.k1.save()
        self.assertEqual(self.client.get(self.url).status_code, 302)

    def test_administrator_moze_preuzeti(self):
        self.client.force_login(self.admin())
        self.assertEqual(self.client.get(self.url).status_code, 200)

    def test_nema_datoteke_na_disku(self):
        os.remove(self.d.datoteka.path)
        self.client.force_login(self.k1)
        self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_nije_dostupno_izravnom_adresom(self):
        self.assertEqual(self.client.get(f"/static/{self.d.datoteka.name}").status_code, 404)
        self.assertEqual(self.client.get(f"/privatne_datoteke/{self.d.datoteka.name}").status_code, 404)
