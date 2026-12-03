"""Podstranica Elektroinstalacije: sadrzaj, isto zaglavlje i podnozje kao pocetna, HR/EN i trazilice."""
import json
import re

from sadrzaj.tests.pomoc import OsnovniTest


class ElektroinstalacijeTest(OsnovniTest):
    def setUp(self):
        self.r = self.client.get("/elektroinstalacije/")
        self.html = self.r.content.decode()

    def test_stranica_i_naslov(self):
        self.assertEqual(self.r.status_code, 200)
        self.assertIn("<title>Elektroinstalacije Split i Zagreb – Smart Relay d.o.o.</title>", self.html)
        self.assertIn("Elektroinstalacije za srednje i velike projekte</h1>", self.html)
        self.assertIn("Electrical installations for medium-sized and large projects</h1>", self.html)
        self.assertNotIn("{{", self.html)
        self.assertNotIn(".dc.html", self.html)
        self.assertNotIn("UPISATI", self.html)

    def test_isto_zaglavlje_i_podnozje_kao_pocetna(self):
        for dio in ('class="sr-topbar"', 'class="sr-hdr"', "data-tema-gumb", 'data-set-lang="en"', 'class="sr-search"',
                    'class="sr-kol" hidden', 'class="sr-wt" hidden', "smart_relay.js", "smart_relay.css"):
            self.assertIn(dio, self.html, dio)
        self.assertEqual(self.html.count('class="sr-lang"'), 2)  # HR i EN

    def test_poveznice(self):
        self.assertIn('href="/elektroinstalacije/" aria-current="page"', self.html)
        self.assertIn('href="/#kontakt"', self.html)
        self.assertIn('href="/#kontakt-en"', self.html)
        pocetna = self.client.get("/").content.decode()
        self.assertEqual(pocetna.count('href="/elektroinstalacije/"'), 2)  # gumb Saznajte vise (HR i EN)

    def test_trazilice(self):
        glava = self.html[:self.html.index("</head>")]
        self.assertIn('<link rel="canonical" href="https://www.smart-relay.hr/elektroinstalacije/">', glava)
        bloki = [json.loads(x) for x in re.findall(r'<script type="application/ld\+json">(.*?)</script>', glava, re.S)]
        usluga = [x for x in bloki if x.get("@type") == "Service"][0]
        self.assertEqual(usluga["serviceType"], "Elektroinstalacije")
        self.assertIn("<loc>https://www.smart-relay.hr/elektroinstalacije/</loc>", self.client.get("/sitemap.xml").content.decode())
