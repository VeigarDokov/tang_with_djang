"""Karijera: oglasi iz baze, prijava za posao u skocnom prozoru, zastita od spama i upravljanje."""
import datetime
import time

from django.core import mail, signing
from django.test import override_settings
from django.utils import timezone

from rango.models import PostavkeObrasca
from rango.zastita import SOL
from sadrzaj.models import OglasPosao, Ovlasti, PrijavaPosao

from .pomoc import LOZINKA, OsnovniTest, User


def token(prije=60):
    return signing.dumps(int(time.time()) - prije, salt=SOL)


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend", EMAIL_HOST_PASSWORD="x",
                   UPITI_PRIMATELJI=["ante.susnjara@smart-relay.hr"])
class KarijeraTest(OsnovniTest):
    def podaci(self, **izmjene):
        el = OglasPosao.objects.get(naziv="Elektroinstalater")
        d = {"ime": "Ivan Horvat", "telefon": "091 234 5678", "email": "", "oglas": str(el.pk),
             "poruka": "Pet godina iskustva, mogu odmah.", "t": token(), "jezik": "hr"}
        d.update(izmjene)
        return d

    def posalji(self, ip="10.9.0.1", **izmjene):
        return self.client.post("/prijava-posao/", self.podaci(**izmjene), HTTP_X_REAL_IP=ip)

    def test_pocetni_oglasi_i_prikaz(self):
        self.assertEqual(list(OglasPosao.objects.values_list("naziv", flat=True)), ["Elektroinstalater", "Pomoćni električar"])
        h = self.client.get("/").content.decode()
        for t in ('id="karijera"', 'id="karijera-en"', "Zapošljavamo", "We are hiring", "Pomoćni električar",
                  "Electrician’s assistant", 'id="prijava-posao"', 'action="/prijava-posao/"', "data-prijava",
                  "Otvorena prijava", "Open application", 'name="web_adresa"'):
            self.assertIn(t, h, t)
        self.assertNotIn("Tesar<", h)
        self.assertNotIn("Minuli rad 0,5", h)

    def test_bez_otvorenih_oglasa_nema_sekcije_ni_poveznica(self):
        OglasPosao.objects.update(otvoren=False)
        h = self.client.get("/").content.decode()
        for t in ('id="karijera"', "Zapošljavamo", 'href="#karijera"', 'class="sr-pp"', "sr-kar-link"):
            self.assertNotIn(t, h, t)

    def test_prijava_se_sprema_i_salje(self):
        r = self.posalji()
        self.assertRedirects(r, "/?prijava=1#karijera", fetch_redirect_response=False)
        p = PrijavaPosao.objects.get()
        self.assertEqual(p.mjesto, "Elektroinstalater")
        self.assertEqual(p.oglas.naziv, "Elektroinstalater")
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("Prijava za posao – Elektroinstalater", mail.outbox[0].subject)
        self.assertIn("091 234 5678", mail.outbox[0].body)
        self.assertContains(self.client.get("/?prijava=1"), "Vaša prijava je zaprimljena")

    def test_otvorena_prijava_i_engleski(self):
        r = self.posalji(oglas="", jezik="en")
        self.assertRedirects(r, "/?prijava=1#karijera-en", fetch_redirect_response=False)
        self.assertEqual(PrijavaPosao.objects.get().mjesto, "Otvorena prijava")

    def test_neispravan_telefon_ponovno_otvara_prozor(self):
        r = self.posalji(telefon="abc")
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Upišite ispravan broj telefona.")
        self.assertContains(r, "data-otvori")
        self.assertContains(r, 'value="Ivan Horvat"')
        self.assertEqual(PrijavaPosao.objects.count(), 0)
        self.assertEqual(len(mail.outbox), 0)

    def test_zastita_bot_i_prekidac(self):
        self.posalji(web_adresa="http://spam.example")
        self.posalji(ip="10.9.0.2", t=token(0))
        self.assertEqual(PrijavaPosao.objects.count(), 0)
        p = PostavkeObrasca.trenutne()
        p.ukljucen = False
        p.save()
        r = self.posalji(ip="10.9.0.3")
        self.assertContains(r, "privremeno isključen")
        self.assertEqual(PrijavaPosao.objects.count(), 0)
        self.assertEqual(len(mail.outbox), 0)

    def test_stare_prijave_se_brisu(self):
        stara = PrijavaPosao.objects.create(ime="Stari", telefon="0911111111", mjesto="X")
        PrijavaPosao.objects.filter(pk=stara.pk).update(zaprimljeno=timezone.now() - datetime.timedelta(days=200))
        self.posalji()
        self.assertFalse(PrijavaPosao.objects.filter(pk=stara.pk).exists())
        self.assertEqual(PrijavaPosao.objects.count(), 1)

    def test_upravljanje_oglasima_i_prijavama(self):
        admin = User.objects.create_superuser("sef", "s@x.hr", LOZINKA)
        self.client.force_login(admin)
        self.posalji()
        self.client.force_login(admin)
        h = self.client.get("/upravljanje/").content.decode()
        for t in ('id="h-karijera"', "+ Novi oglas", "Ivan Horvat", 'href="tel:091 234 5678"', "Elektroinstalater"):
            self.assertIn(t, h, t)
        r = self.client.post("/upravljanje/karijera/oglas/novi/", {"naziv": "Tesar", "opis": "Oplate.", "oznake": "Teren",
                                                                    "otvoren": "on", "redoslijed": "3", "oznake_en": ""})
        self.assertEqual(r.status_code, 302)
        self.assertTrue(OglasPosao.objects.filter(naziv="Tesar", otvoren=True).exists())
        prijava = PrijavaPosao.objects.get()
        self.client.post(f"/upravljanje/prijava/{prijava.pk}/obrisi/")
        self.assertEqual(PrijavaPosao.objects.count(), 0)

    def test_bez_ovlasti_nema_pristupa(self):
        u = User.objects.create_user("radnik", "r@x.hr", LOZINKA, is_staff=True)
        Ovlasti.objects.create(korisnik=u, uloga=Ovlasti.PRILAGODENO, upiti=Ovlasti.PREGLED, karijera=Ovlasti.NEMA)
        self.client.force_login(u)
        h = self.client.get("/upravljanje/").content.decode()
        self.assertNotIn('id="h-karijera"', h)
        self.client.post("/upravljanje/karijera/oglas/novi/", {"naziv": "X", "opis": "Y", "redoslijed": "1"})
        self.assertFalse(OglasPosao.objects.filter(naziv="X").exists())
