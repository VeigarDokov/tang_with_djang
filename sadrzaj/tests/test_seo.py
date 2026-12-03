"""Trazilice: robots.txt, sitemap.xml, canonical, Open Graph i podaci o tvrtki (schema.org)."""
import json
import re

from django.test import override_settings

from sadrzaj.tests.pomoc import OsnovniTest


class SeoTest(OsnovniTest):
    def test_robots_txt(self):
        r = self.client.get("/robots.txt")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r["Content-Type"].startswith("text/plain"))
        t = r.content.decode()
        for put in ("/upravljanje/", "/prijava/", "/admin/", "/moje-datoteke/"):
            self.assertIn("Disallow: " + put, t)
        self.assertIn("Sitemap: https://www.smart-relay.hr/sitemap.xml", t)
        self.assertNotIn("Disallow: /\n", t)  # pocetna ostaje dostupna

    def test_sitemap_xml(self):
        r = self.client.get("/sitemap.xml")
        self.assertEqual(r.status_code, 200)
        t = r.content.decode()
        self.assertIn("<loc>https://www.smart-relay.hr/</loc>", t)
        self.assertIn("<loc>https://www.smart-relay.hr/politika-privatnosti/</loc>", t)
        self.assertNotIn("upravljanje", t)

    def test_pocetna_canonical_og_i_schema(self):
        html = self.client.get("/").content.decode()
        glava = html[:html.index("</head>")]
        self.assertIn('<link rel="canonical" href="https://www.smart-relay.hr/">', glava)
        self.assertIn('property="og:title"', glava)
        self.assertNotIn("google-site-verification", glava)  # bez koda u .env nema oznake
        ld = re.search(r'<script type="application/ld\+json">(.*?)</script>', glava, re.S).group(1)
        podaci = json.loads(ld)
        self.assertEqual(podaci["name"], "Smart Relay d.o.o.")
        self.assertEqual(podaci["address"]["addressLocality"], "Sinj")
        self.assertNotIn("telephone", podaci)  # broj telefona ne objavljujemo

    def test_politika_canonical_bez_schema(self):
        html = self.client.get("/politika-privatnosti/").content.decode()
        self.assertIn('<link rel="canonical" href="https://www.smart-relay.hr/politika-privatnosti/">', html)
        self.assertNotIn("application/ld+json", html)

    @override_settings(GOOGLE_VERIFIKACIJA="abc123")
    def test_search_console_oznaka(self):
        html = self.client.get("/").content.decode()
        self.assertIn('<meta name="google-site-verification" content="abc123">', html)


class IkonaTest(OsnovniTest):
    """Kvadratna ikona koju Google prikazuje uz naziv stranice u rezultatima pretrage."""

    def test_favicon_ico(self):
        r = self.client.get("/favicon.ico")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["Content-Type"], "image/x-icon")
        self.assertEqual(b"".join(r.streaming_content)[:4], b"\x00\x00\x01\x00")  # ICO zaglavlje

    def test_poveznice_na_ikone(self):
        for url in ("/", "/politika-privatnosti/", "/prijava/"):
            html = self.client.get(url).content.decode()
            self.assertIn('<link rel="icon" href="/favicon.ico" sizes="48x48">', html, url)
            self.assertIn("ikone/ikona-192", html, url)
            self.assertIn('rel="apple-touch-icon"', html, url)

    def test_ikone_su_kvadratne_i_visekratnik_48(self):
        from pathlib import Path
        from django.conf import settings
        import struct
        for ime, n in (("ikona-48.png", 48), ("ikona-96.png", 96), ("ikona-192.png", 192), ("ikona-512.png", 512)):
            glava = (Path(settings.BASE_DIR) / "static/smart_relay/ikone" / ime).read_bytes()[:24]
            self.assertEqual(glava[:8], b"\x89PNG\r\n\x1a\n")
            self.assertEqual(struct.unpack(">II", glava[16:24]), (n, n))  # sirina i visina iz PNG zaglavlja


class ElektroinstalacijeSeoTest(OsnovniTest):
    """Tvrtka se treba pronalaziti i pod pojmom elektroinstalacije."""

    def test_naslov_opis_i_schema(self):
        html = self.client.get("/").content.decode()
        glava = html[:html.index("</head>")]
        self.assertIn("<title>Smart Relay – građenje zgrada i elektroinstalacije, Sinj</title>", glava)
        self.assertIn("elektroinstalacije jake i slabe struje", glava)
        ld = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', glava, re.S).group(1))
        self.assertIn("Electrician", ld["@type"])
        self.assertIn("Elektroinstalacije", ld["knowsAbout"])
