"""Nocni nacin: prekidac na pocetnoj, politici i portalu; izbor se pamti (localStorage) i vrijedi svugdje."""
from pathlib import Path

from django.conf import settings
from django.urls import reverse

from sadrzaj.tests.pomoc import OsnovniTest

RANA = "localStorage.getItem('sr-tema')==='tamna'"


class NocniNacinTest(OsnovniTest):
    def _citaj(self, rel):
        return (Path(settings.BASE_DIR) / rel).read_text(encoding="utf-8")

    def test_pocetna_ima_prekidac_i_ranu_skriptu(self):
        html = self.client.get("/").content.decode()
        self.assertIn("data-tema-gumb", html)
        self.assertIn(RANA, html)
        self.assertLess(html.index(RANA), html.index("</head>"))  # prije iscrtavanja, bez bljeska
        self.assertNotIn("{{ tema", html)

    def test_politika_ima_prekidac(self):
        html = self.client.get(reverse("politika_privatnosti")).content.decode()
        self.assertIn("data-tema-gumb", html)
        self.assertIn(RANA, html)

    def test_portal_ima_prekidac_i_vlastitu_skriptu(self):
        self.client.force_login(self.admin())
        html = self.client.get(reverse("sadrzaj:nadzorna")).content.decode()
        self.assertIn("data-tema-gumb", html)
        self.assertIn(RANA, html)
        self.assertIn('localStorage.setItem("sr-tema"', html)
        self.assertIn("html.sr-tamno{", html)

    def test_css_i_js(self):
        css = self._citaj("static/smart_relay/css/smart_relay.css")
        js = self._citaj("static/smart_relay/js/smart_relay.js")
        pcss = self._citaj("static/smart_relay/css/politika.css")
        self.assertIn("html.sr-tamno,html.sr-tamno body{background:#161C14}", css)
        self.assertIn('[style*="background: rgb(255, 255, 255)"]', css)  # i zapis koji preglednik prepise
        self.assertIn('localStorage.setItem(KLJUC, tamno ? "tamna" : "svijetla")', js)
        self.assertIn('addEventListener("storage"', js)  # ostale otvorene kartice se uskladuju
        self.assertIn(".sr-tamno .pp{", pcss)
