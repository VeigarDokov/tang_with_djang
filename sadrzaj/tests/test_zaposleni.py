"""Zaposlenici: model, obrasci, sučelje za upravljanje i broj zaposlenih na početnoj stranici."""
import datetime
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from sadrzaj.forms import ZaposlenikForm
from sadrzaj.models import Datoteka, Zaposlenik
from sadrzaj.pocetna import _zaposleni, zaposlenik_oblik

from .pomoc import LOZINKA, OsnovniTest

User = get_user_model()
DANAS = timezone.localdate()
D = datetime.timedelta


def radnik(korisnicko, ime="Ivo", prezime="Ivić", nepuno=False, prijava=None, odjava=None, placa="1200.00", **kw):
    u = User.objects.create_user(korisnicko, first_name=ime, last_name=prezime)
    u.set_unusable_password()
    u.save()
    return Zaposlenik.objects.create(
        korisnik=u, datum_rodenja=datetime.date(1990, 1, 1), funkcija=kw.pop("funkcija", "elektroinstalater"),
        datum_prijave=prijava or DANAS - D(days=100), datum_odjave=odjava, bruto_placa=Decimal(placa),
        radno_vrijeme=Zaposlenik.NEPUNO if nepuno else Zaposlenik.PUNO, **kw)


def podaci(**kw):
    d = {"z-ime": "Marko", "z-prezime": "Marić", "z-funkcija": "tesar", "z-datum_rodenja": "1990-05-10",
         "z-datum_prijave": "2026-06-01", "z-radno_vrijeme": "puno", "z-bruto_placa": "1201.20",
         "z-datum_odjave": "", "z-napomena": "", "z-redni_broj": "17", "z-racun_aktivan": "on"}
    d.update(kw)
    return d


class OblikTest(OsnovniTest):
    def test_hrvatski_oblici(self):
        for n, oblik in ((0, "zaposlenih"), (1, "zaposlenik"), (2, "zaposlenika"), (4, "zaposlenika"),
                         (5, "zaposlenih"), (11, "zaposlenih"), (12, "zaposlenih"), (14, "zaposlenih"),
                         (16, "zaposlenih"), (21, "zaposlenik"), (22, "zaposlenika"), (111, "zaposlenih")):
            self.assertEqual(zaposlenik_oblik(n), oblik, n)


class ModelTest(OsnovniTest):
    def test_aktivni_po_datumima(self):
        a = radnik("a")
        radnik("b", prijava=DANAS + D(days=3))                       # tek ce poceti
        radnik("c", prijava=DANAS - D(days=300), odjava=DANAS - D(days=1))  # otisao jucer
        d = radnik("d", odjava=DANAS)                                 # danas mu je zadnji dan
        self.assertEqual(set(Zaposlenik.objects.aktivni()), {a, d})
        self.assertTrue(d.aktivan())
        self.assertFalse(Zaposlenik.objects.get(korisnik__username="c").aktivan())

    def test_brisanje_racuna_brise_zaposlenika(self):
        z = radnik("e")
        z.korisnik.delete()
        self.assertFalse(Zaposlenik.objects.exists())


class BrojNaStraniciTest(OsnovniTest):
    # plocica: naslov i samo broj, bez opisa ispod
    PLOCICA = ('>{naslov}</div><div style="font-size: 23px; font-weight: 800; color: #1F3D12">{n}</div></div>')

    def test_bez_zaposlenih_nema_plocice(self):
        h = self.client.get("/").content.decode()
        self.assertNotIn(">Zaposleni</div>", h)
        self.assertNotIn(">Employees</div>", h)

    def test_tekstovi_samo_puno_radno_vrijeme(self):
        for i in range(21):
            radnik(f"p{i}")
        radnik("n1", nepuno=True)
        radnik("n2", nepuno=True)
        radnik("bivsi", odjava=DANAS - D(days=5))
        hr, en = _zaposleni("hr"), _zaposleni("en")
        self.assertEqual(hr, {"puno": 21, "puno_opis": "zaposlenik na puno radno vrijeme", "tim": "21 zaposlenog"})
        self.assertEqual(en, {"puno": 21, "puno_opis": "full-time employees", "tim": "21 employees"})

    def test_pocetna_samo_puno(self):
        for i in range(14):
            radnik(f"p{i}")
        h = self.client.get("/").content.decode()
        self.assertIn(self.PLOCICA.format(naslov="Zaposleni", n=14), h)
        self.assertNotIn("nepuno radno vrijeme</span>", h)
        self.assertNotIn("part-time", h)
        self.assertIn("Tim od 14 zaposlenih", h)

    def test_nepuno_se_ne_uzima_u_obzir(self):
        for i in range(14):
            radnik(f"p{i}")
        radnik("n1", nepuno=True)
        radnik("n2", nepuno=True)
        h = self.client.get("/").content.decode()
        self.assertIn(self.PLOCICA.format(naslov="Zaposleni", n=14), h)
        self.assertIn(self.PLOCICA.format(naslov="Employees", n=14), h)
        self.assertNotIn("nepuno", h)
        self.assertNotIn("part-time", h)
        self.assertIn("Tim od 14 zaposlenih", h)
        self.assertIn("Our team of 14 employees", h)
        self.assertNotIn("radno vrijeme</div>", h)
        self.assertNotIn("full-time employees</div>", h)
        # plocica je u odjeljku Financije, ne u uvodu
        fin = h[h.index('id="financije"'):h.index("</section>", h.index('id="financije"'))]
        self.assertIn(">Zaposleni</div>", fin)

    def test_samo_nepuno_nema_plocice(self):
        radnik("n1", nepuno=True)
        h = self.client.get("/").content.decode()
        self.assertNotIn(">Zaposleni</div>", h)

    def test_osobni_podaci_nikad_na_stranici(self):
        radnik("tajni", ime="Zvonimir", prezime="Tajnić", placa="2345.67", funkcija="poslovođa")
        h = self.client.get("/").content.decode()
        for x in ("Tajnić", "2345", "2.345", "1990", "tajni"):
            self.assertNotIn(x, h)


class ObrazacTest(OsnovniTest):
    def test_ispravno(self):
        self.assertTrue(ZaposlenikForm(podaci(), prefix="z").is_valid())

    def test_provjere(self):
        f = ZaposlenikForm(podaci(**{"z-bruto_placa": "-5", "z-datum_odjave": "2026-05-01",
                                     "z-datum_rodenja": "2020-01-01", "z-ime": ""}), prefix="z")
        self.assertFalse(f.is_valid())
        self.assertTrue({"bruto_placa", "datum_odjave", "datum_rodenja", "ime"} <= set(f.errors))


class SuceljeTest(OsnovniTest):
    def test_popis_u_upravljanju(self):
        radnik("ivo.ivic", placa="1315.60")
        radnik("stari", ime="Stari", prezime="Radnik", odjava=DANAS - D(days=10))
        self.klijent("narucitelj")
        self.client.force_login(self.admin())
        r = self.client.get("/upravljanje/")
        self.assertContains(r, 'id="h-zap"')
        self.assertContains(r, "Ivo Ivić")
        self.assertContains(r, "1.315,60 €")
        self.assertContains(r, "Bez lozinke")
        self.assertContains(r, "Odjavljeni i budući zaposlenici (1)")
        self.assertContains(r, "ne ulazi u broj na stranici")
        h = r.content.decode()
        # vanjski korisnik je u "Korisnici i datoteke", zaposlenik nije
        korisnici = h[h.index('id="h-kor"'):h.index('id="h-zap"')]
        self.assertIn("narucitelj", korisnici)
        self.assertNotIn("ivo.ivic", korisnici)

    def test_novi_zaposlenik_s_datotekom(self):
        self.client.force_login(self.admin())
        self.assertContains(self.client.get("/upravljanje/zaposleni/novi/"), 'name="z-bruto_placa"')
        d = podaci(**{"r-username": "marko.maric", "r-password1": LOZINKA, "r-password2": LOZINKA,
                      "d-datoteka": SimpleUploadedFile("platna lista.pdf", b"%PDF-1.4 test"), "d-naziv": "Platna lista"})
        r = self.client.post("/upravljanje/zaposleni/novi/", d, follow=True)
        self.assertContains(r, "Zaposlenik Marko Marić je dodan")
        z = Zaposlenik.objects.get()
        u = z.korisnik
        self.assertEqual((u.username, u.first_name, u.is_staff, u.is_active), ("marko.maric", "Marko", False, True))
        self.assertEqual((z.funkcija, z.bruto_placa, z.redni_broj), ("tesar", Decimal("1201.20"), 17))
        self.assertTrue(u.check_password(LOZINKA))
        self.assertEqual(Datoteka.objects.get().korisnik, u)
        # radnik se prijavi i vidi datoteku, ali ne i upravljanje
        self.client.logout()
        r = self.client.post("/prijava/", {"username": "marko.maric", "password": LOZINKA}, follow=True)
        self.assertContains(r, "Platna lista")
        self.assertNotContains(r, "1201")
        self.assertEqual(self.client.get("/upravljanje/").status_code, 302)

    def test_neispravan_unos_ne_sprema_nista(self):
        self.client.force_login(self.admin())
        d = podaci(**{"r-username": "x.y", "r-password1": LOZINKA, "r-password2": "drukcija-lozinka", "z-funkcija": ""})
        r = self.client.post("/upravljanje/zaposleni/novi/", d)
        self.assertEqual(r.status_code, 200)
        self.assertFalse(User.objects.filter(username="x.y").exists())
        self.assertFalse(Zaposlenik.objects.exists())

    def test_uredjivanje_odjava_i_lozinka(self):
        z = radnik("ana.anic", ime="Ana", prezime="Anić")
        self.client.force_login(self.admin())
        r = self.client.get(f"/upravljanje/zaposleni/{z.pk}/")
        self.assertContains(r, "Lozinka još nije postavljena")
        self.assertContains(r, 'value="Ana"')
        r = self.client.post(f"/upravljanje/zaposleni/{z.pk}/", {"akcija": "lozinka", "l-new_password1": LOZINKA,
                                                                  "l-new_password2": LOZINKA}, follow=True)
        self.assertContains(r, "Lozinka je postavljena")
        odjava = (DANAS - D(days=1)).isoformat()
        r = self.client.post(f"/upravljanje/zaposleni/{z.pk}/", {"akcija": "podaci", **podaci(**{
            "z-ime": "Ana", "z-prezime": "Anić-Horvat", "z-datum_prijave": "2025-01-01", "z-datum_odjave": odjava,
            "z-racun_aktivan": ""})}, follow=True)
        self.assertContains(r, "Podaci zaposlenika su spremljeni")
        z.refresh_from_db()
        z.korisnik.refresh_from_db()
        self.assertEqual((z.korisnik.last_name, z.korisnik.is_active), ("Anić-Horvat", False))
        self.assertFalse(Zaposlenik.objects.aktivni().exists())
        self.assertTrue(z.korisnik.check_password(LOZINKA))

    def test_stara_adresa_korisnika_vodi_na_zaposlenika(self):
        z = radnik("b.b")
        self.client.force_login(self.admin())
        r = self.client.get(f"/upravljanje/korisnici/{z.korisnik.pk}/")
        self.assertRedirects(r, f"/upravljanje/zaposleni/{z.pk}/")

    def test_brisanje(self):
        z = radnik("c.c")
        self.client.force_login(self.admin())
        r = self.client.post(f"/upravljanje/korisnik/{z.korisnik.pk}/obrisi/")
        self.assertRedirects(r, "/upravljanje/#h-zap")
        self.assertFalse(Zaposlenik.objects.exists())

    def test_samo_administrator(self):
        z = radnik("d.d")
        self.client.force_login(self.klijent())
        for url in ("/upravljanje/zaposleni/novi/", f"/upravljanje/zaposleni/{z.pk}/"):
            self.assertEqual(self.client.get(url).status_code, 302)
        self.client.logout()
        self.assertEqual(self.client.get(f"/upravljanje/zaposleni/{z.pk}/").status_code, 302)


class PlaceTest(OsnovniTest):
    """Neto plaća, bruto plaća, trošak poslodavca, zbroj na dnu i zbroj odabranih radnika."""

    def test_stupci_i_zbroj(self):
        radnik("a", ime="Ana", prezime="A", placa="2100.00", neto_placa=Decimal("1420.00"),
               trosak_poslodavca=Decimal("2446.50"))
        radnik("b", ime="Bo", prezime="B", placa="1650.00", neto_placa=Decimal("1150.00"))
        radnik("c", ime="Ce", prezime="C", placa="999.00", neto_placa=Decimal("500"), odjava=DANAS - D(days=3))
        self.client.force_login(self.admin())
        h = self.client.get("/upravljanje/").content.decode()
        for t in ("Neto plaća<span class=\"razvrstaj-ikona\"", "Trošak poslodavca<span class=\"razvrstaj-ikona\"",
                  "1.420,00 €", "2.446,50 €", "Ukupno – svi prijavljeni danas (2)",
                  "2.570,00 €", "3.750,00 €", "nije upisano za 1", 'id="zbroj-odabranih"', "data-odaberi"):
            self.assertIn(t, h, t)
        # podaci za zbroj odabranih: bez lokalizacije, prazno kad nije upisano
        self.assertIn('data-ime="Ana A" data-neto="1420.00" data-bruto="2100.00" data-trosak="2446.50"', h)
        self.assertIn('data-ime="Bo B" data-neto="1150.00" data-bruto="1650.00" data-trosak=""', h)
        # odjavljeni ne ulaze u zbroj
        self.assertNotIn("3.069,00", h)

    def test_unos_i_provjere(self):
        z = radnik("d", placa="1650.00")
        self.client.force_login(self.admin())
        r = self.client.post(f"/upravljanje/zaposleni/{z.pk}/", {"akcija": "podaci", **podaci(**{
            "z-bruto_placa": "1650.00", "z-neto_placa": "1150.00", "z-trosak_poslodavca": "1922.25"})}, follow=True)
        self.assertContains(r, "Podaci zaposlenika su spremljeni")
        z.refresh_from_db()
        self.assertEqual((z.neto_placa, z.trosak_poslodavca), (Decimal("1150.00"), Decimal("1922.25")))
        self.assertContains(r, "Neto 1.150,00 €")
        f = ZaposlenikForm(podaci(**{"z-bruto_placa": "1000", "z-neto_placa": "1200", "z-trosak_poslodavca": "900"}),
                           prefix="z")
        self.assertFalse(f.is_valid())
        self.assertTrue({"neto_placa", "trosak_poslodavca"} <= set(f.errors))
        # neto i trosak nisu obavezni
        self.assertTrue(ZaposlenikForm(podaci(), prefix="z").is_valid())

    def test_bez_ovlasti_nema_iznosa_ni_zbroja(self):
        from sadrzaj.models import Ovlasti
        radnik("e", placa="1234.00", neto_placa=Decimal("888.00"))
        u = self.klijent("pregled")
        u.is_staff = True
        u.save()
        Ovlasti.objects.create(korisnik=u, uloga=Ovlasti.PRILAGODENO, zaposleni=1)
        self.client.force_login(u)
        h = self.client.get("/upravljanje/").content.decode()
        for t in ("888,00", "1.234,00", "Neto plaća", "id=\"zbroj-odabranih\"", "data-neto", "Ukupno – svi"):
            self.assertNotIn(t, h, t)
