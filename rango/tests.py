"""Pocetna stranica: izgled HR/EN, dinamicki dijelovi, kontakt obrazac, staticke datoteke."""
import re
from pathlib import Path

from django.conf import settings
from unittest import mock

from django.contrib.staticfiles import finders
from django.core import mail
from django.test import SimpleTestCase, TestCase, override_settings

from rango.models import ContactMessage
from sadrzaj.tests.pomoc import OsnovniTest

def _token_otvaranja(prije_sekundi=60):
    """Potpisano vrijeme otvaranja obrasca kao da ga je covjek otvorio prije minutu (zastita od botova)."""
    import time
    from django.core import signing
    from rango.zastita import SOL
    return signing.dumps(int(time.time()) - prije_sekundi, salt=SOL)


KONTAKT = {"company": "Primjer gradnja d.o.o.", "oib": "12345678901", "name": "Ana Anić",
           "email": "ana@primjer.hr", "phone": "+385 21 000 000", "work_type": "Elektroinstalacije",
           "message": "Molimo ponudu za elektroinstalacije stambene zgrade.", "t": _token_otvaranja()}


class PocetnaTest(OsnovniTest):
    def test_stranica_se_otvara_hr_i_en(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertTemplateUsed(r, "rango/index.html")
        for tekst in ('data-lang="hr"', 'data-lang="en"', "Zatražite ponudu", "Novosti", "News",
                      'id="kontakt"', 'id="kontakt-en"', 'href="/prijava/"', "smart_relay.js", "smart_relay.css",
                      "G-T6SLF6GEFX", "office@smart-relay.hr", "Luka 3"):
            self.assertContains(r, tekst)

    def test_nema_broja_mobitela_ni_partnera(self):
        """Broj mobitela je uklonjen sa stranice na zahtjev tvrtke."""
        html = self.client.get("/").content.decode()
        self.assertIsNone(re.search(r"\+385\s?9\d|\b09\d[\s/-]?\d{3}", html))

    def test_dinamicki_dijelovi_iz_baze(self):
        r = self.client.get("/")
        # pocetni podaci: financije 2023.-2025. i novost o Šolti
        self.assertContains(r, "723 tis. €")
        self.assertContains(r, "Šolt")
        self.assertContains(r, "sr-marq")  # pokretna traka

    def test_godina_u_podnozju(self):
        from django.utils import timezone
        self.assertContains(self.client.get("/"), f"© {timezone.now().year}")

    def test_vise_od_tri_novosti_se_pomice(self):
        self.ocisti_sadrzaj()
        for i in range(3):
            self.novost(f"Novost {i}", dana=i)
        html = self.client.get("/").content.decode()
        self.assertNotIn("sr-vise", html)
        self.novost("Starija 1", dana=-5)
        self.novost("Starija 2", dana=-6)
        html = self.client.get("/").content.decode()
        self.assertEqual(html.count("sr-novosti-lista sr-vise"), 2)  # HR i EN
        self.assertIn("Pomaknite popis za starije novosti (2)", html)
        self.assertIn("Scroll the list for 2 older news items", html)
        self.assertEqual(html.count('<article class="sr-card"'), 10)
        # najnovija je prva
        self.assertLess(html.index("Novost 2"), html.index("Novost 0"))

    def test_podnaslov_novosti(self):
        r = self.client.get("/")
        self.assertContains(r, "Projekti, ugovori, partnerstva i najnovija događanja.")
        self.assertContains(r, "Projects, contracts, partnerships and latest news.")
        self.assertNotContains(r, "zapošljavanje i događanja")

    def test_bez_novosti_nema_sekcije(self):
        self.ocisti_sadrzaj()
        self.assertNotContains(self.client.get("/"), 'id="novosti"')


class KontaktTest(OsnovniTest):
    def test_slanje_upita(self):
        r = self.client.post("/", KONTAKT)
        self.assertRedirects(r, "/?poslano=1#kontakt", fetch_redirect_response=False)
        m = ContactMessage.objects.get()
        self.assertEqual(m.subject, "Primjer gradnja d.o.o. (OIB 12345678901) - Elektroinstalacije")
        self.assertTrue(m.message.startswith("Telefon: +385 21 000 000\n\n"))
        self.assertEqual((m.name, m.email), ("Ana Anić", "ana@primjer.hr"))
        r = self.client.get("/?poslano=1")
        self.assertContains(r, "Hvala! Vaš upit je zaprimljen")
        self.assertContains(r, "Thank you! Your enquiry has been received")

    def test_samo_obavezna_polja(self):
        self.client.post("/", {k: KONTAKT[k] for k in ("company", "name", "email", "message", "t")})
        self.assertEqual(ContactMessage.objects.get().subject, "Primjer gradnja d.o.o.")

    def test_neispravan_upit(self):
        r = self.client.post("/", {**KONTAKT, "email": "nije-email", "company": ""})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Molimo provjerite unesene podatke.")
        self.assertNotContains(r, "Hvala! Vaš upit")
        self.assertEqual(ContactMessage.objects.count(), 0)

    def test_dugi_naziv_tvrtke_se_skracuje(self):
        self.client.post("/", {**KONTAKT, "company": "T" * 100, "work_type": "W" * 90})
        self.assertEqual(len(ContactMessage.objects.get().subject), 100)

    def test_csrf_zastita(self):
        from django.test import Client
        r = Client(enforce_csrf_checks=True).post("/", KONTAKT)
        self.assertEqual(r.status_code, 403)
        self.assertEqual(ContactMessage.objects.count(), 0)


@override_settings(UPITI_PRIMATELJI=["ante.susnjara@smart-relay.hr"], EMAIL_HOST_PASSWORD="lozinka-za-aplikaciju",
                   EMAIL_HOST_USER="ante.susnjara@smart-relay.hr",
                   EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
                   DEFAULT_FROM_EMAIL="Smart Relay web <ante.susnjara@smart-relay.hr>")
class ObavijestZohoTest(OsnovniTest):
    """Upit se salje preko Zoho Maila (SMTP); nijedan vanjski servis ne vidi podatke."""

    def test_upit_stize_na_mail(self):
        r = self.client.post("/", KONTAKT)
        self.assertRedirects(r, "/?poslano=1#kontakt", fetch_redirect_response=False)
        m = mail.outbox[0]
        self.assertEqual((m.subject, m.to, m.reply_to),
                         ("Ovo je upit sa www.smart-relay.hr", ["ante.susnjara@smart-relay.hr"], ["ana@primjer.hr"]))
        self.assertEqual(m.from_email, "Smart Relay web <ante.susnjara@smart-relay.hr>")
        self.assertTrue(m.body.startswith("Ovo je upit sa www.smart-relay.hr\n"))
        for dio in ("Primjer gradnja d.o.o. (OIB 12345678901) - Elektroinstalacije", "Ana Anić",
                    "ana@primjer.hr", "Telefon: +385 21 000 000", "Molimo ponudu za elektroinstalacije"):
            self.assertIn(dio, m.body)

    def test_neispravan_upit_ne_salje_mail(self):
        self.client.post("/", {**KONTAKT, "email": "x"})
        self.assertEqual(len(mail.outbox), 0)

    def test_greska_posluzitelja_ne_gubi_upit(self):
        with mock.patch("django.core.mail.EmailMessage.send", side_effect=OSError("Zoho ne odgovara")), \
                self.assertLogs("rango.obavijesti", level="ERROR"):
            r = self.client.post("/", KONTAKT)
        self.assertRedirects(r, "/?poslano=1#kontakt", fetch_redirect_response=False)
        self.assertEqual(ContactMessage.objects.count(), 1)

    @override_settings(UPITI_PRIMATELJI=["a@primjer.hr", "b@primjer.hr"])
    def test_vise_primatelja(self):
        self.client.post("/", KONTAKT)
        self.assertEqual(mail.outbox[0].to, ["a@primjer.hr", "b@primjer.hr"])

    @override_settings(EMAIL_HOST_PASSWORD="")
    def test_bez_lozinke_samo_u_sucelju(self):
        with self.assertLogs("rango.obavijesti", level="WARNING") as logovi:
            r = self.client.post("/", KONTAKT)
        self.assertIn("SR_EMAIL_LOZINKA", logovi.output[0])
        self.assertRedirects(r, "/?poslano=1#kontakt", fetch_redirect_response=False)
        self.assertEqual((len(mail.outbox), ContactMessage.objects.count()), (0, 1))

    def test_nema_vise_formsubmita(self):
        import rango.obavijesti as o
        from django.conf import settings
        izvor = Path(o.__file__).read_text(encoding="utf-8").lower()
        self.assertNotIn("formsubmit", izvor)
        self.assertNotIn("requests", izvor)
        self.assertFalse(hasattr(settings, "FORMSUBMIT_KLJUC"))

    def test_zadane_postavke_zoho(self):
        import os
        from importlib import reload
        import web_project_tang_wit_djang.settings as postavke
        stari = {k: os.environ.pop(k) for k in list(os.environ)
                 if k.startswith("SR_EMAIL_") or k in ("SR_UPITI_PRIMATELJ", "SR_ENV_KLJUCEVI")}
        try:
            # prava varijabla okoline (nije dosla iz .env) ima prednost pred datotekom .env
            os.environ["SR_EMAIL_LOZINKA"] = ""
            os.environ["SR_EMAIL_PORT"] = "465"
            os.environ["SR_EMAIL_HOST"] = "smtppro.zoho.eu"
            os.environ["SR_UPITI_PRIMATELJ"] = "ante.susnjara@smart-relay.hr"
            p = reload(postavke)
            self.assertEqual((p.EMAIL_HOST, p.EMAIL_PORT, p.EMAIL_USE_SSL, p.EMAIL_USE_TLS),
                             ("smtppro.zoho.eu", 465, True, False))
            self.assertEqual(p.UPITI_PRIMATELJI, ["ante.susnjara@smart-relay.hr"])
            self.assertEqual(p.EMAIL_BACKEND, "django.core.mail.backends.console.EmailBackend")
            os.environ["SR_EMAIL_PORT"] = "587"
            os.environ["SR_EMAIL_LOZINKA"] = "x"
            os.environ.pop("SR_ENV_KLJUCEVI", None)
            p = reload(postavke)
            self.assertEqual((p.EMAIL_USE_SSL, p.EMAIL_USE_TLS), (False, True))
            self.assertEqual(p.EMAIL_BACKEND, "django.core.mail.backends.smtp.EmailBackend")
        finally:
            for k in ("SR_EMAIL_PORT", "SR_EMAIL_LOZINKA", "SR_EMAIL_HOST", "SR_UPITI_PRIMATELJ", "SR_ENV_KLJUCEVI"):
                os.environ.pop(k, None)
            os.environ.update(stari)
            reload(postavke)

class TrazilicaTest(OsnovniTest):
    def test_trazilica_u_zaglavlju_hr_i_en(self):
        html = self.client.get("/").content.decode()
        for lang, ph in (("hr", "Pretražite stranicu…"), ("en", "Search the site…")):
            self.assertIn(f'id="sr-q-{lang}"', html)
            self.assertIn(f'placeholder="{ph}"', html)
            self.assertIn(f'aria-controls="sr-q-{lang}-lista"', html)
            self.assertIn(f'<label for="sr-q-{lang}" class="sr-vh">', html)  # natpis za citace ekrana
        self.assertEqual(html.count('class="sr-search"'), 2)

    def test_polozaj_iza_logotipa_bez_gumba_ponude_u_zaglavlju(self):
        html = self.client.get("/").content.decode()
        for lang in ("hr", "en"):
            dio = html[html.index(f'data-lang="{lang}"'):]
            header = dio[dio.index("<header"):dio.index("</header>")]
            self.assertLess(header.index("Smart Relay d.o.o."), header.index('class="sr-search"'))
            self.assertNotIn("sr-cta", header)  # "Zatrazite ponudu" je u uvodu, ne u zaglavlju

    def test_izbornik_se_sam_zatvara_pri_skrolanju(self):
        css = Path(finders.find("smart_relay/css/smart_relay.css")).read_text(encoding="utf-8")
        js = Path(finders.find("smart_relay/js/smart_relay.js")).read_text(encoding="utf-8")
        self.assertIn("html body .sr-hdr .sr-mnav nav{position:absolute", css)  # lebdi, ne pomice sadrzaj
        self.assertIn("Math.abs(window.pageYOffset - y0) > 40", js)
        self.assertIn("prefers-reduced-motion", js)

    def test_css_i_js_trazilice(self):
        css = Path(finders.find("smart_relay/css/smart_relay.css")).read_text(encoding="utf-8")
        js = Path(finders.find("smart_relay/js/smart_relay.js")).read_text(encoding="utf-8")
        for dio in (".sr-search{", ".sr-search-res{", ".sr-pogodak{", "@media(max-width:760px){.sr-search{"):
            self.assertIn(dio, css)
        for dio in ("function normaliziraj", "function korijen", "header a[href^=\"#\"]", "function izgradiIndeks", "function trazi", "function idiNa",
                    "ArrowDown", "Escape", "aria-activedescendant", "Nema rezultata", "No results"):
            self.assertIn(dio, js)
        # rezultati se grade bez innerHTML (sigurno i za tekst novosti koji upisuje admin)
        self.assertNotIn(".innerHTML", js)

    def test_sintaksa_js(self):
        """Ako je na racunalu instaliran Node.js, provjeri sintaksu skripte."""
        import shutil
        import subprocess
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js nije instaliran")
        r = subprocess.run([node, "--check", finders.find("smart_relay/js/smart_relay.js")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_pretraga_u_pregledniku_node(self):
        """Logika pretrage (bez dijakritika, vise rijeci) provjerena u Node.js-u ako postoji."""
        import json
        import shutil
        import subprocess
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js nije instaliran")
        js = Path(finders.find("smart_relay/js/smart_relay.js")).read_text(encoding="utf-8")
        a = js.index("  function normaliziraj")
        b = js.index("  // Tekst s oznacenim pogodcima")
        funkcije = js[a:b]
        a2 = js.index("  function trazi(")
        skripta = (js[a:js.index("  function cistiTekst")] + js[a2:b] + """
var indeks = [
  {sekcija: 'Novosti', naslov: 'Rekonstrukcija na Šolti', tekst: 'Ugovor s Općinom Šolta', jeNaslov: false},
  {sekcija: 'Elektroinstalacije', naslov: 'Elektroinstalacije', tekst: 'Elektroinstalacije', jeNaslov: true},
  {sekcija: 'Elektroinstalacije', naslov: 'KNX', tekst: 'KNX pametne instalacije', jeNaslov: false},
  {sekcija: 'Kontakt', naslov: 'Kontakt', tekst: 'Državnim praznicima ne radimo', jeNaslov: false}
].map(function (b) { b.n = normaliziraj(b.tekst); b.nNaslov = normaliziraj(b.naslov); return b; });
function q(u) { return trazi(indeks, u).map(function (b) { return b.tekst; }); }
console.log(JSON.stringify({solta: q('solta'), opcina: q('OPCINA solta'), solti: q('šolti'), praznik: q('praznici'), drz: q('drzavnim'),
  elektro: q('elektro'), pametne: q('pametne knx'), nista: q('zzqx'), prazno: q('  ')}));
""")
        r = subprocess.run([node, "-e", skripta], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        d = json.loads(r.stdout)
        self.assertEqual(d["solta"], ["Ugovor s Općinom Šolta"])
        self.assertEqual(d["opcina"], ["Ugovor s Općinom Šolta"])
        self.assertEqual(d["solti"], ["Ugovor s Općinom Šolta"])  # drugi padez
        self.assertEqual(d["praznik"], ["Državnim praznicima ne radimo"])
        self.assertEqual(d["drz"], ["Državnim praznicima ne radimo"])
        self.assertEqual(d["elektro"][0], "Elektroinstalacije")  # naslov ispred ostalog
        self.assertEqual(d["pametne"], ["KNX pametne instalacije"])
        self.assertEqual((d["nista"], d["prazno"]), ([], []))


class ObavezniPodaciTest(OsnovniTest):
    """Podaci o drustvu (ZTD) i vidljivost EU potpore (cl. 8. Ugovora o zajmu 87/34226)."""

    def test_podaci_o_drustvu(self):
        r = self.client.get("/")
        for tekst in ("OIB: 97018954107", "MBS: 060473353, Trgovački sud u Splitu",
                      "Temeljni kapital: 2.500,00 € – uplaćen u cijelosti", "Share capital: €2,500.00 – paid in full",
                      "IBAN: HR9124070001100772651", "Stipe Labrović", "Ante Šušnjara"):
            self.assertContains(r, tekst)
        self.assertNotContains(r, "Temeljni kapital plaćen u cijelosti")

    def test_vidljivost_eu_potpore(self):
        html = self.client.get("/").content.decode()
        for lang, sid, alt, izjava in (
                ("hr", "eu-financiranje", "Sufinancira Europska unija", "krajnji je primatelj financijskog instrumenta"),
                ("en", "eu-financiranje-en", "Co-funded by the European Union", "is a final recipient of the financial instrument")):
            dio = html[html.index(f'id="{sid}"'):]
            dio = dio[:dio.index("</section>")]
            self.assertIn(f'alt="{alt}"', dio)
            self.assertIn("sufinancira_eu.png", dio)
            self.assertIn("hmb.png", dio)
            self.assertIn("https://hamagbicro.hr/", dio)
            self.assertIn(izjava, dio)
            # amblem EU-a barem jednako istaknut kao logotip HAMAG-BICRO
            visine = [int(v) for v in re.findall(r"height: (\d+)px; width: auto", dio)]
            self.assertGreaterEqual(visine[0], visine[1])
            # iznosi zajma se ne objavljuju
            self.assertNotIn("EUR", dio)


class WebTrgovinaTest(OsnovniTest):
    def test_kartica_u_izborniku_iza_kontakta(self):
        html = self.client.get("/").content.decode()
        self.assertEqual(html.count("data-wt-open"), 4)  # HR i EN, izbornik na racunalu i na mobitelu
        for lang, natpis, kontakt in (("hr", "Web trgovina", 'href="#kontakt">Kontakt</a>'),
                                      ("en", "Web shop", 'href="#kontakt-en">Contact</a>')):
            dio = html[html.index(f'data-lang="{lang}"'):]
            nav = dio[dio.index('<nav class="sr-nav"'):]
            nav = nav[:nav.index("</nav>")]
            self.assertLess(nav.index(kontakt), nav.index("data-wt-open"))
            self.assertIn(natpis + '<span class="sr-wt-oznaka">', nav)

    def test_prozor_projekt_u_izradi(self):
        html = self.client.get("/").content.decode()
        self.assertEqual(html.count('class="sr-wt" hidden role="dialog" aria-modal="true"'), 2)
        self.assertIn('aria-labelledby="sr-wt-naslov"', html)
        self.assertIn('aria-labelledby="sr-wt-naslov-en"', html)
        self.assertIn('id="sr-wt-naslov-en"', html)
        for tekst in ("Projekt u izradi", "Project under construction", ">U IZRADI<", ">IN PROGRESS<",
                      "Napredak radova", 'aria-label="Zatvori"', 'aria-label="Close"'):
            self.assertIn(tekst, html)
        # SVG uzorak i izrez u EN verziji pokazuju na svoje (EN) id-jeve
        self.assertIn('fill="url(#sr-wt-pruge-en)"', html)
        self.assertIn('clip-path="url(#sr-wt-ispod-grane-en)"', html)
        self.assertNotIn("{{", html)  # nema neprevedenih oznaka iz dizajna
        self.assertNotIn("<sc-if", html)

    def test_skripta_i_stil(self):
        js = Path(finders.find("smart_relay/js/smart_relay.js")).read_text(encoding="utf-8")
        css = Path(finders.find("smart_relay/css/smart_relay.css")).read_text(encoding="utf-8")
        for dio in ("function otvoriWt", "function zatvoriWt", "[data-wt-open]", "[data-wt-close]", "'Escape'", "'Tab'",
                    ".sr-wt, .sr-pp, .sr-kol"):  # trazilica ne pretrazuje skriveni prozor ni traku za kolacice
            self.assertIn(dio, js)
        for dio in (".sr-wt-gradi{", "@keyframes sr-wt-teret", ".sr-wt-oznaka{", "[hidden]{display:none !important}"):
            self.assertIn(dio, css)
        self.assertNotIn("gradient", css.split("/* Web trgovina")[1])


class KolaciciTest(OsnovniTest):
    """Google Analytics se ucitava tek nakon pristanka (traka za kolacice)."""

    def test_analytics_se_ne_ucitava_bez_pristanka(self):
        html = self.client.get("/").content.decode()
        self.assertNotIn("googletagmanager.com/gtag/js", html)  # u HTML-u nema izravnog ucitavanja
        self.assertNotIn("gtag('config'", html)
        self.assertIn('<meta name="sr-ga" content="G-T6SLF6GEFX">', html)

    def test_traka_i_postavke(self):
        html = self.client.get("/").content.decode()
        self.assertEqual(html.count('class="sr-kol" hidden role="dialog"'), 2)
        for tekst in ("Kolačići na ovoj stranici", "Cookies on this site", ">Odbij<", ">Prihvati<", ">Reject<", ">Accept<",
                      ">Postavke kolačića<", ">Cookie settings<"):
            self.assertIn(tekst, html)
        self.assertEqual(html.count("data-kol-open"), 2)
        self.assertIn('aria-labelledby="sr-kol-naslov-en"', html)
        # gumbi jednako istaknuti: ista velicina
        odbij = re.search(r'class="sr-kol-odbij" data-kol style="([^"]*)"', html).group(1)
        prihvati = re.search(r'class="sr-kol-prihvati" data-kol style="([^"]*)"', html).group(1)
        self.assertEqual(odbij.split("; background")[0], prihvati.split("; background")[0])

    def test_skripta(self):
        js = Path(finders.find("smart_relay/js/smart_relay.js")).read_text(encoding="utf-8")
        for dio in ("function ucitajGA", "function obrisiGAKolacice", "'sr-kolacici'", "meta[name=\"sr-ga\"]",
                    "googletagmanager.com/gtag/js", "analytics_storage: 'denied'", "[data-kol]", "[data-kol-open]",
                    ".sr-kol, .sr-btn"):
            self.assertIn(dio, js)

    def test_pristanak_u_nodeu(self):
        """Simulacija preglednika u Node.js-u: bez pristanka nema Analyticsa, nakon pristanka ima."""
        import json
        import shutil
        import subprocess
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js nije instaliran")
        js = Path(finders.find("smart_relay/js/smart_relay.js")).read_text(encoding="utf-8")
        a = js.index("  // ---------- Kolacici:")
        b = js.rindex("})();")
        kod = js[a:b]
        okolina = """
var spremljeno = %s, skripte = [], kolacici = '_ga=1; _ga_ABC=2; sessionid=3', trake = [{hidden: true}, {hidden: true}];
var localStorage = { getItem: function (k) { return spremljeno; }, setItem: function (k, v) { spremljeno = v; } };
var location = { hostname: 'www.smart-relay.hr' };
var window = {};
var document = {
  head: { appendChild: function (s) { skripte.push(s.src); } },
  createElement: function () { return {}; },
  querySelector: function (q) { return q.indexOf('sr-ga') >= 0 ? { content: 'G-T6SLF6GEFX' } : null; },
  querySelectorAll: function (q) { return trake; },
  addEventListener: function (t, f) { if (t === 'click') { window.klik = f; } }
};
Object.defineProperty(document, 'cookie', {
  get: function () { return kolacici; },
  set: function (v) { var ime = v.split('=')[0]; if (/Max-Age=0/.test(v)) { kolacici = kolacici.split('; ').filter(function (c) { return c.split('=')[0] !== ime; }).join('; '); } }
});
function klikni(klase) { window.klik({ preventDefault: function () {}, target: { closest: function (s) {
  if (s === '[data-kol]' && klase) { return { classList: { contains: function (c) { return c === klase; } } }; } return null; } } }); }
"""
        kraj = "\nconsole.log(JSON.stringify(rezultat()));"
        def pokreni(spremljeno, radnja):
            skripta = okolina % json.dumps(spremljeno) + kod + radnja + kraj
            r = subprocess.run([node, "-e", "function rezultat(){return {skripte: skripte, traka: trake[0].hidden, "
                                "spremljeno: spremljeno, kolacici: kolacici};}\n" + skripta], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            return json.loads(r.stdout)
        prvi = pokreni(None, "")
        self.assertEqual((prvi["skripte"], prvi["traka"]), ([], False))  # traka vidljiva, nema Analyticsa
        prihvati = pokreni(None, "klikni('sr-kol-prihvati');")
        self.assertEqual(prihvati["spremljeno"], "da")
        self.assertTrue(prihvati["traka"])
        self.assertEqual(prihvati["skripte"], ["https://www.googletagmanager.com/gtag/js?id=G-T6SLF6GEFX"])
        odbij = pokreni(None, "klikni('sr-kol-odbij');")
        self.assertEqual((odbij["spremljeno"], odbij["skripte"]), ("ne", []))
        self.assertEqual(odbij["kolacici"], "sessionid=3")  # _ga kolacici obrisani
        ponovno = pokreni("da", "")
        self.assertEqual((len(ponovno["skripte"]), ponovno["traka"]), (1, True))  # zapamceno, bez trake
        odbijeno = pokreni("ne", "")
        self.assertEqual((odbijeno["skripte"], odbijeno["traka"]), ([], True))


class StareAdreseTest(OsnovniTest):
    def test_preusmjeravanja(self):
        self.assertRedirects(self.client.get("/rango/"), "/", status_code=301)
        self.assertRedirects(self.client.get("/rango/index.html"), "/", status_code=301)
        self.assertEqual(self.client.get("/rango/about/").status_code, 404)

    def test_django_admin(self):
        self.assertEqual(self.client.get("/admin/login/").status_code, 200)


class StatickeDatotekeTest(OsnovniTest):
    def test_sve_staticke_datoteke_postoje(self):
        """Svaka {% static %} datoteka iz predlozaka mora postojati."""
        predlosci = list(Path(settings.BASE_DIR, "templates").rglob("*.html")) + \
            list(Path(settings.BASE_DIR, "sadrzaj", "templates").rglob("*.html"))
        putevi = set()
        for p in predlosci:
            putevi |= set(re.findall(r"""{%\s*static\s+['"]([^'"]+)['"]""", p.read_text(encoding="utf-8")))
        self.assertTrue({"smart_relay/css/smart_relay.css", "smart_relay/js/smart_relay.js",
                         "smart_relay/logo.png"} <= putevi)
        for put in putevi:
            self.assertIsNotNone(finders.find(put), f"nedostaje static/{put}")

    def test_cache_bust_css_i_js_isti(self):
        html = Path(settings.BASE_DIR, "templates", "rango", "index.html").read_text(encoding="utf-8")
        verzije = set(re.findall(r"smart_relay\.(?:css|js)' %}\?v=(\w+)", html))
        self.assertEqual(len(verzije), 1)

    def test_js_jezik_i_novosti(self):
        js = Path(finders.find("smart_relay/js/smart_relay.js")).read_text(encoding="utf-8")
        for dio in ("sr-lang", "scrollToSection", "ograniciNovosti", "localStorage"):
            self.assertIn(dio, js)


class FontTest(OsnovniTest):
    """IBM Plex Sans je na vlastitom posluzitelju: nema poziva prema Google Fonts ni na stranici ni u sucelju."""

    def test_nema_google_fontova(self):
        from pathlib import Path
        from django.conf import settings
        for p in (Path(settings.BASE_DIR) / "templates/rango/index.html",
                  Path(settings.BASE_DIR) / "sadrzaj/templates/sadrzaj/portal_base.html"):
            t = p.read_text(encoding="utf-8")
            self.assertNotIn("googleapis", t, p)
            self.assertNotIn("gstatic", t, p)
            self.assertNotIn("Archivo", t, p)
            self.assertIn("smart_relay/css/fontovi.css", t, p)

    def test_datoteke_fonta(self):
        from pathlib import Path
        from django.conf import settings
        st = Path(settings.BASE_DIR) / "static/smart_relay"
        css = (st / "css/fontovi.css").read_text(encoding="utf-8")
        for ime in ("400", "400-italic", "500", "600", "700"):
            f = st / f"fonts/ibm-plex-sans-{ime}.woff2"
            self.assertTrue(f.exists(), f)
            self.assertEqual(f.read_bytes()[:4], b"wOF2", f)
            self.assertIn(f"../fonts/ibm-plex-sans-{ime}.woff2", css)
        self.assertEqual(css.count("font-family:'IBM Plex Sans'"), 5)


class EnvPonovnoUcitavanjeTest(OsnovniTest):
    """Nova vrijednost u .env vrijedi nakon automatskog ponovnog pokretanja runservera."""

    def test_vrijednost_iz_env_se_osvjezava(self):
        import os
        import tempfile
        from web_project_tang_wit_djang.settings import _ucitaj_env
        stari = {k: os.environ.pop(k, None) for k in ("SR_PROBA_A", "SR_PROBA_B", "SR_ENV_KLJUCEVI")}
        try:
            with tempfile.TemporaryDirectory() as d:
                env = Path(d) / ".env"
                env.write_text("SR_PROBA_A=stara\n", encoding="utf-8")
                _ucitaj_env(env)
                self.assertEqual(os.environ["SR_PROBA_A"], "stara")
                env.write_text("SR_PROBA_A=nova\nSR_PROBA_B=iz-datoteke\n", encoding="utf-8")
                os.environ["SR_PROBA_B"] = "iz-okoline"   # prava varijabla okoline se ne prepisuje
                _ucitaj_env(env)
                self.assertEqual((os.environ["SR_PROBA_A"], os.environ["SR_PROBA_B"]), ("nova", "iz-okoline"))
        finally:
            for k, v in stari.items():
                os.environ.pop(k, None)
                if v is not None:
                    os.environ[k] = v


class ProvjeriEmailTest(OsnovniTest):
    """Naredba provjeri_email: ispis postavki bez lozinke i jasan savjet kad slanje ne uspije."""

    def pokreni(self):
        import io
        from django.core.management import call_command
        izlaz = io.StringIO()
        call_command("provjeri_email", stdout=izlaz)
        return izlaz.getvalue()

    @override_settings(EMAIL_HOST_PASSWORD="tajna-lozinka", EMAIL_HOST_USER="ante.susnjara@smart-relay.hr")
    def test_ne_ispisuje_lozinku_i_savjetuje(self):
        import smtplib
        with mock.patch("django.core.mail.backends.smtp.EmailBackend.open",
                        side_effect=smtplib.SMTPAuthenticationError(535, b"Authentication Failed")):
            t = self.pokreni()
        self.assertNotIn("tajna-lozinka", t)
        self.assertIn("13 znakova", t)
        self.assertIn("NIJE USPJELO", t)
        self.assertIn("App Passwords", t)

    @override_settings(EMAIL_HOST_PASSWORD="tajna-lozinka", EMAIL_HOST_USER="ante.susnjara@smart-relay.hr")
    def test_uspjeh(self):
        with mock.patch("django.core.mail.backends.smtp.EmailBackend.open"), \
                mock.patch("django.core.mail.EmailMessage.send", return_value=1), \
                mock.patch("django.core.mail.backends.smtp.EmailBackend.close"):
            t = self.pokreni()
        self.assertIn("poslano na ante.susnjara@smart-relay.hr", t)

    @override_settings(EMAIL_HOST_PASSWORD="")
    def test_bez_lozinke(self):
        self.assertIn("nedostaje", self.pokreni())


class PolitikaPrivatnostiTest(OsnovniTest):
    """Stranica Politika privatnosti i poveznice na nju (GDPR čl. 13)."""

    def test_stranica_hr_i_en(self):
        r = self.client.get("/politika-privatnosti/")
        self.assertEqual(r.status_code, 200)
        h = r.content.decode()
        for t in ("<h1>Politika privatnosti</h1>", "<h1>Privacy Policy</h1>", "Smart Relay d.o.o.", "97018954107",
                  "office@smart-relay.hr", "Agenciji za zaštitu osobnih podataka", "najdulje 2 godine",
                  "PythonAnywhere LLP", "Okviru za privatnost podataka EU–SAD", "csrftoken", "_ga"):
            self.assertIn(t, h, t)
        # jezik: obje verzije, engleska skrivena dok se ne odabere; id-jevi se ne ponavljaju
        self.assertIn('<div class="sr-lang" data-lang="en" hidden>', h)
        ids = re.findall(r'id="([^"]+)"', h)
        self.assertEqual(len(ids), len(set(ids)))
        # traka za kolacice i ponovno otvaranje
        self.assertEqual(h.count('class="sr-kol" hidden'), 2)
        self.assertGreaterEqual(h.count("data-kol-open"), 4)
        # vlastiti font, bez Googlea; GA samo kroz pristanak
        self.assertNotIn("googleapis", h)
        self.assertNotIn("googletagmanager", h)
        self.assertIn('<meta name="sr-ga" content="G-T6SLF6GEFX">', h)

    def test_poveznice_s_pocetne(self):
        h = self.client.get("/").content.decode()
        self.assertEqual(h.count('href="/politika-privatnosti/"'), 8)  # obrazac, prijava za posao, podnozje, traka x HR/EN
        self.assertIn("Podatke iz obrasca koristimo samo za odgovor na vaš upit", h)
        self.assertIn("We use the details from this form only to reply to your enquiry", h)

    def test_datoteke(self):
        self.assertTrue(finders.find("smart_relay/css/politika.css"))


class RokCuvanjaUpitaTest(OsnovniTest):
    """Upiti stariji od 2 godine brišu se sami."""

    def test_brisanje_starih(self):
        import datetime
        from django.utils import timezone
        stari = ContactMessage.objects.create(name="A", email="a@primjer.hr", subject="Stari", message="x")
        novi = ContactMessage.objects.create(name="B", email="b@primjer.hr", subject="Novi", message="y")
        ContactMessage.objects.filter(pk=stari.pk).update(
            datetime_submitted=timezone.now() - datetime.timedelta(days=2 * 365 + 1))
        ContactMessage.objects.filter(pk=novi.pk).update(
            datetime_submitted=timezone.now() - datetime.timedelta(days=2 * 365 - 1))
        self.assertEqual(ContactMessage.obrisi_stare(), 1)
        self.assertEqual(list(ContactMessage.objects.values_list("subject", flat=True)), ["Novi"])

    def test_brise_se_pri_novom_upitu_i_u_upravljanju(self):
        import datetime
        from django.utils import timezone
        for i in range(2):
            u = ContactMessage.objects.create(name="A", email="a@primjer.hr", subject=f"Stari {i}", message="x")
            ContactMessage.objects.filter(pk=u.pk).update(datetime_submitted=timezone.now() - datetime.timedelta(days=800))
        self.client.post("/", KONTAKT)
        self.assertFalse(ContactMessage.objects.filter(subject__startswith="Stari").exists())
        u = ContactMessage.objects.create(name="A", email="a@primjer.hr", subject="Stari 3", message="x")
        ContactMessage.objects.filter(pk=u.pk).update(datetime_submitted=timezone.now() - datetime.timedelta(days=800))
        self.client.force_login(self.admin())
        self.assertContains(self.client.get("/upravljanje/"), "brišu se sami")
        self.assertFalse(ContactMessage.objects.filter(subject="Stari 3").exists())


class TrakaNovostiTest(SimpleTestCase):
    """Na mobitelu su novosti pokretna traka koja staje na dodir (bez tipki)."""

    def test_css_i_js_trake(self):
        from pathlib import Path
        from django.conf import settings
        css = (Path(settings.BASE_DIR) / "static/smart_relay/css/smart_relay.css").read_text(encoding="utf-8")
        js = (Path(settings.BASE_DIR) / "static/smart_relay/js/smart_relay.js").read_text(encoding="utf-8")
        self.assertIn(".sr-klon{display:none !important}", css)
        self.assertIn("overflow-x:auto", css)
        self.assertNotIn("novosti bez vlastitog pomicanja", css)
        self.assertIn("function napraviTraku", js)
        self.assertIn("prefers-reduced-motion", js)
        self.assertIn("touchstart", js)
        self.assertIn("order:var(--sr-red", css)  # najnovija skroz desno
        self.assertIn("--sr-red", js)
        self.assertIn("t.pos = t.x(t.najstarija)", js)  # krece od najstarije
        self.assertIn("t.pos += BRZINA * dt", js)  # s desna na lijevo


class JedinstveniStilTest(SimpleTestCase):
    """Podstranice koriste iste velicine kao pocetna: gumbi 13 px / 32 px, tekst 13,5 px."""

    def test_podstranice_uskladene(self):
        from pathlib import Path
        from django.conf import settings
        b = Path(settings.BASE_DIR)
        glavni = (b / "static/smart_relay/css/smart_relay.css").read_text(encoding="utf-8")
        politika = (b / "static/smart_relay/css/politika.css").read_text(encoding="utf-8")
        portal = (b / "sadrzaj/templates/sadrzaj/portal_base.html").read_text(encoding="utf-8")
        self.assertIn("Jedinstveni gumbi na svim dijelovima", glavni)
        self.assertIn('[aria-label^="Language"] button', glavni)  # EN izbornik jezika iste velicine
        self.assertIn(".pp .gumb{min-height:32px;padding:7px 14px;font-size:13px", politika)
        self.assertIn(".btn{min-height:32px;padding:7px 14px;font-size:13px", portal)
        self.assertIn("body{font-size:13.5px}", portal)


class EngleskaVerzijaIstiStilTest(SimpleTestCase):
    """Pravila vezana uz oznaku sekcije (#elektro, #eu-financiranje...) vrijede i za englesku kopiju (-en)."""

    def test_pravila_za_en_sekcije(self):
        import re
        from pathlib import Path
        from django.conf import settings
        b = Path(settings.BASE_DIR)
        css = (b / "static/smart_relay/css/smart_relay.css").read_text(encoding="utf-8")
        html = (b / "templates/rango/index.html").read_text(encoding="utf-8")
        hr_sekcije = [s for s in re.findall(r'<section id="([a-z-]+)"', html) if not s.endswith("-en")]
        for sid in hr_sekcije:
            if re.search(r"#%s[ .\[>{,:]" % re.escape(sid), css):
                self.assertIn("#%s-en" % sid, css, "CSS pravilo za #%s nema englesku kopiju" % sid)


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend", EMAIL_HOST_PASSWORD="x",
                   UPITI_PRIMATELJI=["ante.susnjara@smart-relay.hr"])
class ZastitaObrascaTest(OsnovniTest):
    """Zastita od spama: ista pravila za bazu i e-postu, prekidac u upravljanju."""

    def posalji(self, ip="10.0.0.1", **izmjene):
        return self.client.post("/", {**KONTAKT, "t": _token_otvaranja(), **izmjene}, HTTP_X_REAL_IP=ip)

    def test_zamka_za_botove(self):
        r = self.posalji(web_adresa="http://spam.example")
        self.assertRedirects(r, "/?poslano=1#kontakt", fetch_redirect_response=False)  # bot ne zna da je odbijen
        self.assertEqual(ContactMessage.objects.count(), 0)
        self.assertEqual(len(mail.outbox), 0)

    def test_prebrzo_i_bez_tokena(self):
        self.posalji(t=_token_otvaranja(0))
        self.client.post("/", {k: v for k, v in KONTAKT.items() if k != "t"})
        self.assertEqual(ContactMessage.objects.count(), 0)
        self.assertEqual(len(mail.outbox), 0)

    def test_istekao_obrazac(self):
        r = self.posalji(t=_token_otvaranja(25 * 3600))
        self.assertContains(r, "predugo bio otvoren")
        self.assertEqual(ContactMessage.objects.count(), 0)

    def test_ogranicenje_po_adresi(self):
        from rango.zastita import PO_IP_10_MIN
        for _ in range(PO_IP_10_MIN):
            self.posalji()
        r = self.posalji()
        self.assertContains(r, "previše upita u kratkom vremenu")
        self.assertEqual(ContactMessage.objects.count(), PO_IP_10_MIN)
        self.assertEqual(len(mail.outbox), PO_IP_10_MIN)  # ista pravila za bazu i e-postu
        self.posalji(ip="10.0.0.2")
        self.assertEqual(ContactMessage.objects.count(), PO_IP_10_MIN + 1)

    def test_ukupno_ogranicenje_i_jedno_upozorenje(self):
        from rango.zastita import UKUPNO_SAT
        for i in range(UKUPNO_SAT):
            self.posalji(ip=f"10.1.0.{i}")
        mailova = len(mail.outbox)
        r = self.posalji(ip="10.2.0.1")
        self.assertContains(r, "prima previše upita")
        self.posalji(ip="10.2.0.2")
        self.assertEqual(ContactMessage.objects.count(), UKUPNO_SAT)
        upozorenja = [m for m in mail.outbox[mailova:] if "Upozorenje" in m.subject]
        self.assertEqual(len(upozorenja), 1)  # najvise jedno upozorenje dnevno
        self.assertEqual(len(mail.outbox), mailova + 1)

    def test_preduga_poruka_i_previse_poveznica(self):
        self.posalji(message="x" * 3001)
        self.posalji(ip="10.0.0.9", message="http://a.hr http://b.hr www.c.hr https://d.hr")
        self.assertEqual(ContactMessage.objects.count(), 0)

    def test_prekidac(self):
        from django.contrib.auth.models import User
        from rango.models import PostavkeObrasca
        admin = User.objects.create_superuser("sef", "s@x.hr", "x")
        self.client.force_login(admin)
        h = self.client.get("/upravljanje/").content.decode()
        self.assertIn("Isključi obrazac", h)
        self.assertIn("Kontakt obrazac:", h)
        self.client.post("/upravljanje/obrazac/", {"ukljuci": "0"})
        self.assertFalse(PostavkeObrasca.trenutne().ukljucen)
        self.client.logout()
        r = self.client.get("/")
        self.assertContains(r, "Obrazac je privremeno isključen")
        self.assertContains(r, 'class="sr-btn" disabled')
        self.posalji()
        self.assertEqual(ContactMessage.objects.count(), 0)
        self.assertEqual(len(mail.outbox), 0)
        self.client.force_login(admin)
        self.client.post("/upravljanje/obrazac/", {"ukljuci": "1"})
        self.assertTrue(PostavkeObrasca.trenutne().ukljucen)
        self.client.logout()
        self.posalji()
        self.assertEqual(ContactMessage.objects.count(), 1)

    def test_prekidac_samo_s_ovlasti(self):
        from django.contrib.auth.models import User
        from rango.models import PostavkeObrasca
        obican = User.objects.create_user("obican", "o@x.hr", "x")
        self.client.force_login(obican)
        self.client.post("/upravljanje/obrazac/", {"ukljuci": "0"})
        self.assertTrue(PostavkeObrasca.trenutne().ukljucen)

    def test_ip_se_ne_sprema_i_stari_zapisi_se_brisu(self):
        import datetime
        from django.utils import timezone
        from rango.models import PokusajSlanja
        self.posalji(ip="203.0.113.7")
        z = PokusajSlanja.objects.get()
        self.assertNotIn("203.0.113.7", z.ip_sazetak)
        self.assertEqual(len(z.ip_sazetak), 64)
        PokusajSlanja.objects.update(vrijeme=timezone.now() - datetime.timedelta(days=3))
        self.posalji(ip="203.0.113.8")
        self.assertEqual(PokusajSlanja.objects.count(), 1)
