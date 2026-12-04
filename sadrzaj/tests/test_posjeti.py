"""Brojac posjeta: tko se broji, sto se sprema i tko vidi statistiku u portalu."""
import datetime
import os
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import override_settings
from django.utils import timezone

from sadrzaj import posjeti
from sadrzaj.models import Ovlasti, Posjetitelj, PregledStranice

from .pomoc import LOZINKA, STORAGES_TEST, OsnovniTest

User = get_user_model()
CHROME = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
          "Chrome/131.0 Safari/537.36")
IPHONE = ("Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) "
          "Version/18.1 Mobile/15E148 Safari/604.1")
GEO = mock.patch.object(posjeti, "lokacija", return_value=("Split", "Hrvatska"))
DC = mock.patch.object(posjeti, "je_podatkovni_centar", return_value=False)


def _poslije_pocetka(**razlika):
    return timezone.make_aware(posjeti.POCETAK + datetime.timedelta(**razlika))


class PrepoznavanjeTest(OsnovniTest):
    def test_roboti(self):
        self.assertTrue(posjeti.je_robot("Googlebot/2.1 (+http://www.google.com/bot.html)"))
        self.assertTrue(posjeti.je_robot("Mozilla/5.0 (compatible; bingbot/2.0)"))
        self.assertTrue(posjeti.je_robot("python-requests/2.31"))
        self.assertTrue(posjeti.je_robot(""))
        self.assertFalse(posjeti.je_robot(CHROME))

    def test_uredaj_i_preglednik(self):
        self.assertEqual(posjeti.uredaj(CHROME), "Računalo")
        self.assertEqual(posjeti.uredaj(IPHONE), "Mobitel")
        self.assertEqual(posjeti.preglednik(CHROME), "Chrome")
        self.assertEqual(posjeti.preglednik(IPHONE), "Safari")

    def test_izvori(self):
        self.assertEqual(posjeti.izvor("https://www.google.com/"), "Google")
        self.assertEqual(posjeti.izvor("https://www.bing.com/search?q=x"), "Bing")
        self.assertEqual(posjeti.izvor("https://l.facebook.com/l.php"), "Facebook")
        self.assertEqual(posjeti.izvor(""), posjeti.IZRAVNO)
        self.assertEqual(posjeti.izvor("https://www.smart-relay.hr/", "smart-relay.hr"), posjeti.IZRAVNO)
        self.assertEqual(posjeti.izvor("https://www.primjer-portal.hr/clanak"), "primjer-portal.hr")


@GEO
@DC
class ZabiljeziTest(OsnovniTest):
    def test_prije_pocetka_se_ne_broji(self, *_):
        self.assertFalse(posjeti.zabiljezi("1.2.3.4", CHROME, "", "/", _poslije_pocetka(minutes=-1)))
        self.assertTrue(posjeti.zabiljezi("1.2.3.4", CHROME, "", "/", _poslije_pocetka(minutes=1)))

    def test_jedan_posjetitelj_vise_pregleda(self, *_):
        t = _poslije_pocetka(hours=2)
        posjeti.zabiljezi("1.2.3.4", CHROME, "https://www.google.com/", "/", t)
        posjeti.zabiljezi("1.2.3.4", CHROME, "", "/elektroinstalacije/", t)
        posjeti.zabiljezi("5.6.7.8", IPHONE, "", "/", t)
        self.assertEqual(Posjetitelj.objects.count(), 2)
        self.assertEqual(PregledStranice.objects.get(stranica="/").broj, 2)
        p = Posjetitelj.objects.get(uredaj="Računalo")
        self.assertEqual((p.grad, p.drzava, p.izvor), ("Split", "Hrvatska", "Google"))

    def test_ip_se_ne_sprema(self, *_):
        posjeti.zabiljezi("203.0.113.77", CHROME, "", "/", _poslije_pocetka(hours=1))
        for p in Posjetitelj.objects.values():
            self.assertNotIn("203.0.113.77", " ".join(str(v) for v in p.values()))

    def test_robot_i_nepoznata_stranica(self, *_):
        t = _poslije_pocetka(hours=1)
        self.assertFalse(posjeti.zabiljezi("1.2.3.4", "Googlebot/2.1", "", "/", t))
        self.assertFalse(posjeti.zabiljezi("1.2.3.4", CHROME, "", "/upravljanje/", t))
        self.assertEqual(Posjetitelj.objects.count(), 0)

    def test_podatkovni_centar(self, dc, geo):
        dc.return_value = True
        self.assertFalse(posjeti.zabiljezi("1.2.3.4", CHROME, "", "/", _poslije_pocetka(hours=1)))

    def test_otisak_se_brise(self, *_):
        posjeti.zabiljezi("1.2.3.4", CHROME, "", "/", _poslije_pocetka(hours=1))
        posjeti.zabiljezi("5.6.7.8", CHROME, "", "/", _poslije_pocetka(days=3))
        self.assertEqual(Posjetitelj.objects.exclude(otisak="").count(), 1)


@GEO
@DC
@override_settings(STORAGES=STORAGES_TEST, ALLOWED_HOSTS=["testserver"])
class BrojacTest(OsnovniTest):
    def test_anonimni_posjet_se_broji(self, *_):
        r = self.client.get("/", HTTP_USER_AGENT=CHROME, HTTP_REFERER="https://www.google.com/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Posjetitelj.objects.count(), 1)
        self.assertEqual(Posjetitelj.objects.get().izvor, "Google")

    def test_robot_i_prefetch_se_ne_broje(self, *_):
        self.client.get("/", HTTP_USER_AGENT="Googlebot/2.1")
        self.client.get("/", HTTP_USER_AGENT=CHROME, HTTP_SEC_PURPOSE="prefetch")
        self.assertEqual(Posjetitelj.objects.count(), 0)

    def test_tajna_poveznica_oznacava_uredaj(self, *_):
        r = self.client.get("/?interno=" + posjeti.token_interno(), HTTP_USER_AGENT=CHROME)
        self.assertEqual(r.status_code, 302)
        self.assertIn(posjeti.KOLACIC, r.cookies)
        self.client.get("/", HTTP_USER_AGENT=CHROME)
        self.assertEqual(Posjetitelj.objects.count(), 0)

    def test_kriva_poveznica_ne_oznacava(self, *_):
        r = self.client.get("/?interno=krivo", HTTP_USER_AGENT=CHROME)
        self.assertNotIn(posjeti.KOLACIC, r.cookies)
        self.assertEqual(Posjetitelj.objects.count(), 1)

    def test_prijavljeni_korisnik_se_ne_broji_ni_nakon_odjave(self, *_):
        User.objects.create_user("korisnik", password=LOZINKA)
        self.client.login(username="korisnik", password=LOZINKA)
        self.client.get("/", HTTP_USER_AGENT=CHROME)
        oznaka = self.client.cookies[posjeti.KOLACIC].value
        self.client.logout()  # testni klijent pri odjavi brise sve kolacice, preglednik zadrzava oznaku
        self.client.cookies[posjeti.KOLACIC] = oznaka
        self.client.get("/", HTTP_USER_AGENT=CHROME)
        self.assertEqual(Posjetitelj.objects.count(), 0)


@override_settings(STORAGES=STORAGES_TEST, ALLOWED_HOSTS=["testserver"])
class PortalTest(OsnovniTest):
    def test_vidi_samo_administrator(self):
        User.objects.create_superuser("admin", "a@primjer.hr", LOZINKA)
        self.client.login(username="admin", password=LOZINKA)
        r = self.client.get("/upravljanje/?posjeti=7")
        self.assertContains(r, 'id="h-posjeti"')
        self.assertContains(r, "4. 12. 2026. u 10.04")
        self.assertContains(r, "?interno=" + posjeti.token_interno())

    def test_urednik_ne_vidi(self):
        u = User.objects.create_user("urednik", password=LOZINKA, is_staff=True)
        Ovlasti.objects.update_or_create(korisnik=u, defaults={"uloga": Ovlasti.PRILAGODENO, "upiti": 2})
        self.client.login(username="urednik", password=LOZINKA)
        r = self.client.get("/upravljanje/")
        self.assertEqual(r.status_code, 200)
        self.assertNotContains(r, 'id="h-posjeti"')
        self.assertNotContains(r, posjeti.token_interno())


@GEO
@DC
class StatistikaTest(OsnovniTest):
    def test_razdoblja_i_graf(self, *_):
        sada = timezone.now()
        posjeti.zabiljezi("1.2.3.4", CHROME, "https://www.google.com/", "/", sada)
        posjeti.zabiljezi("5.6.7.8", IPHONE, "", "/", sada)
        danas = posjeti.statistika("danas")
        self.assertEqual(danas["posjetitelji"], 2)
        self.assertEqual(danas["trazilice"], "50 %")
        self.assertEqual(len(danas["stupci"]), 24)
        self.assertEqual(len(posjeti.statistika("7")["stupci"]), 7)
        self.assertEqual(len(posjeti.statistika("30")["stupci"]), 30)
        self.assertEqual(len(posjeti.statistika("12")["stupci"]), 12)
        self.assertEqual(posjeti.statistika("nepoznato")["kljuc"], "pocetak")


class DugoRazdobljeTest(OsnovniTest):
    """Nakon dvije godine: 25 mjesecnih stupaca, ispod grafa samo godine, opis kod prelaska misem."""

    def test_dvije_godine(self):
        from django.core.management import call_command
        with override_settings(DEBUG=True, SR_POSJETI_DANAS="2028-12-04"):
            call_command("posjeti_primjer", "--do", "2028-12-04", stdout=open(os.devnull, "w"))
            s = posjeti.statistika("pocetak")
        self.assertEqual(len(s["stupci"]), 25)
        oznake = [c["oznaka"] for c in s["stupci"] if c["oznaka"]]
        self.assertEqual(oznake, ["2027.", "2028."])
        self.assertTrue(s["stupci"][1]["nova"])
        self.assertTrue(s["stupci"][1]["opis"].startswith("01. 2027.: "))
        self.assertEqual(s["stupci"][0]["rub"], "l")
        self.assertEqual(s["stupci"][-1]["rub"], "d")
        self.assertEqual(sum(c["broj"] for c in s["stupci"]), s["posjetitelji"])

    def test_godina_oznake_do_13_mjeseci(self):
        with override_settings(DEBUG=True, SR_POSJETI_DANAS="2027-12-04"):
            s = posjeti.statistika("12")
        self.assertEqual([c["oznaka"] for c in s["stupci"]][:2], ["sij", "velj"])
        self.assertEqual((s["od"], s["do"]), ("siječanj 2027.", "prosinac 2027."))
        self.assertEqual(s["stupci"][0]["opis"], "01. 2027.: 0 posjetitelja")
        self.assertEqual(len(s["stupci"]), 12)

    def test_zadani_dan_samo_lokalno(self):
        with override_settings(DEBUG=False, SR_POSJETI_DANAS="2028-12-04"):
            self.assertEqual(posjeti.danas_prikaz(), timezone.localdate())

    def test_ogledni_podaci_ne_na_posluzitelju(self):
        from django.core.management import call_command
        from django.core.management.base import CommandError
        with override_settings(DEBUG=False):
            with self.assertRaises(CommandError):
                call_command("posjeti_primjer")

    def test_mnozina(self):
        self.assertEqual(posjeti._posjetitelji(1), "1 posjetitelj")
        self.assertEqual(posjeti._posjetitelji(21), "21 posjetitelj")
        self.assertEqual(posjeti._posjetitelji(11), "11 posjetitelja")
        self.assertEqual(posjeti._posjetitelji(4), "4 posjetitelja")


class OpisStupcaTest(OsnovniTest):
    def test_opisi(self):
        with override_settings(DEBUG=True, SR_POSJETI_DANAS="2026-12-11"):
            self.assertEqual(posjeti.statistika("danas")["stupci"][14]["opis"], "14 – 15 h: 0 posjetitelja")
            self.assertEqual(posjeti.statistika("danas")["stupci"][23]["opis"], "23 – 24 h: 0 posjetitelja")
            s7 = posjeti.statistika("7")
            self.assertEqual(s7["stupci"][0]["opis"], "ponedjeljak, 7. 12.: 0 posjetitelja")
            self.assertEqual(s7["stupci"][-1]["opis"], "nedjelja, 13. 12.: 0 posjetitelja")
            self.assertEqual((s7["od"], s7["do"]), ("pon 7. 12.", "ned 13. 12."))
            self.assertEqual(posjeti.statistika("30")["stupci"][-1]["opis"], "11. 12. 2026.: 0 posjetitelja")
            self.assertEqual(posjeti.statistika("30")["stupci"][0]["opis"], "12. 11. 2026.: 0 posjetitelja")


def _prilagodeni(ime, **razine):
    u = User.objects.create_user(ime, password=LOZINKA, is_staff=True)
    Ovlasti.objects.update_or_create(korisnik=u, defaults={"uloga": Ovlasti.PRILAGODENO, **razine})
    return u


@override_settings(STORAGES=STORAGES_TEST, ALLOWED_HOSTS=["testserver"])
class OvlastPosjetiTest(OsnovniTest):
    def test_samo_pregled_bez_tajne_poveznice(self):
        self.client.force_login(_prilagodeni("pregled", posjeti=1))
        r = self.client.get("/upravljanje/")
        self.assertContains(r, 'id="h-posjeti"')
        self.assertContains(r, "samo pregled")
        self.assertNotContains(r, posjeti.token_interno())

    def test_uredivanje_vidi_poveznicu(self):
        self.client.force_login(_prilagodeni("uredivanje", posjeti=2))
        self.assertContains(self.client.get("/upravljanje/"), posjeti.token_interno())

    def test_ovlast_u_obrascu(self):
        admin = User.objects.create_superuser("glavni", password=LOZINKA)
        u = _prilagodeni("ivana")
        self.client.force_login(admin)
        r = self.client.get(f"/upravljanje/korisnici/{u.pk}/")
        self.assertContains(r, "Posjeti stranice")
        self.assertContains(r, 'name="o-posjeti"')


@override_settings(STORAGES=STORAGES_TEST, ALLOWED_HOSTS=["testserver"])
class AlatnaTrakaTest(OsnovniTest):
    def test_admin_vidi_sve_odjeljke(self):
        self.client.force_login(User.objects.create_superuser("glavni", password=LOZINKA))
        h = self.client.get("/upravljanje/").content.decode()
        self.assertIn('class="alatna"', h)
        for sidro in ("h-posjeti", "h-upiti", "h-kor", "h-zap", "h-karijera", "h-fin", "h-nov", "h-cij"):
            self.assertIn(f'href="#{sidro}"', h)
            self.assertIn(f'id="{sidro}"', h)

    def test_traka_prema_ovlastima(self):
        self.client.force_login(_prilagodeni("urednik", posjeti=1, upiti=2, novosti=2))
        h = self.client.get("/upravljanje/").content.decode()
        self.assertIn('href="#h-posjeti"', h)
        self.assertIn('href="#h-nov"', h)
        self.assertNotIn('href="#h-fin"', h)
        self.assertNotIn('href="#h-kor"', h)

    def test_jedan_odjeljak_bez_trake(self):
        self.client.force_login(_prilagodeni("samo_novosti", novosti=2))
        self.assertNotContains(self.client.get("/upravljanje/"), 'class="alatna"')

    def test_obicni_korisnik_bez_trake(self):
        self.client.force_login(User.objects.create_user("klijent", password=LOZINKA))
        self.assertNotContains(self.client.get("/moje-datoteke/"), 'class="alatna"')

    def test_na_podstranici_traka_vodi_na_upravljanje(self):
        admin = User.objects.create_superuser("glavni", password=LOZINKA)
        u = _prilagodeni("ivana")
        self.client.force_login(admin)
        self.assertContains(self.client.get(f"/upravljanje/korisnici/{u.pk}/"), 'href="/upravljanje/#h-upiti"')


@override_settings(STORAGES=STORAGES_TEST, ALLOWED_HOSTS=["testserver"])
class ZaglavljeTest(OsnovniTest):
    """Na javnim stranicama umjesto "Prijava" stoji ime prijavljenog korisnika; logo s animacijom svugdje."""

    def test_ime_prijavljenog(self):
        u = User.objects.create_user("ivana", password=LOZINKA, first_name="Ivana", last_name="Horvat · Primjer d.o.o.", is_staff=True)
        self.client.force_login(u)
        for put in ("/", "/elektroinstalacije/"):
            h = self.client.get(put).content.decode()
            self.assertIn('<span class="sr-login-t">Ivana Horvat</span>', h)
            self.assertIn('href="/upravljanje/" class="sr-login"', h)
            self.assertNotIn('<span class="sr-login-t">Prijava</span>', h)

    def test_klijent_ide_na_svoje_datoteke(self):
        self.client.force_login(User.objects.create_user("klijent", password=LOZINKA))
        h = self.client.get("/").content.decode()
        self.assertIn('<span class="sr-login-t">klijent</span>', h)
        self.assertIn('href="/moje-datoteke/" class="sr-login"', h)

    def test_neprijavljeni_vidi_prijavu(self):
        for put in ("/", "/elektroinstalacije/"):
            h = self.client.get(put).content.decode()
            self.assertIn('<span class="sr-login-t">Prijava</span>', h)
            self.assertIn('href="/prijava/" class="sr-login"', h)

    def test_logo_s_animacijom(self):
        for put in ("/", "/elektroinstalacije/", "/politika-privatnosti/", "/prijava/"):
            self.assertContains(self.client.get(put), 'class="sr-glow"')

    def test_ime_u_portalu(self):
        u = User.objects.create_user("direktor", password=LOZINKA, first_name="Ivan", last_name="Ivić · Primjer d.o.o",
                                     is_staff=True, is_superuser=True)
        self.client.force_login(u)
        self.assertContains(self.client.get("/upravljanje/"), "Prijavljeni ste kao <b>Ivan Ivić</b>")
