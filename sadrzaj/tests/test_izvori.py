"""Obrada podataka Ministarstva (gorivo) i HEP-a (struja) bez stvarnog interneta."""
import datetime
import gzip
import json
from decimal import Decimal
from unittest import mock

from django.test import SimpleTestCase

from sadrzaj import izvori
from sadrzaj.izvori import INA_GORIVA, GreskaIzvora, obradi_hep, obradi_mzoe

CIJENE = {"ina_es95": 1.53, "ina_ed": 1.79, "ina_es95_premium": 1.67, "ina_ed_premium": 2.02, "ina_plavi": 1.26}


def podaci_mzoe(ina_postaja=60, autocesta=10, cijene=None, bez=None):
    """Umjetni JSON u obliku podataka mzoe-gor.hr."""
    cijene = cijene or CIJENE
    obvezniks = [{"id": 6, "naziv": "INA – Industrija nafte d.d."}, {"id": 9, "naziv": "Tifon d.o.o."}]
    gorivos, gid = [], {}
    for i, (vrsta, naziv) in enumerate(INA_GORIVA.items(), start=1):
        if vrsta == bez:
            continue
        gorivos.append({"id": i, "naziv": naziv, "obveznik_id": 6})
        gid[vrsta] = i
    gorivos.append({"id": 99, "naziv": "EUROSUPER 95", "obveznik_id": 9})
    postajas = []
    for n in range(ina_postaja + autocesta):
        doplata = 0.15 if n >= ina_postaja else 0  # postaje na autocesti su skuplje
        postajas.append({"obveznik_id": 6, "cjenici": [
            {"gorivo_id": gid[v], "cijena": round(c + doplata, 2)} for v, c in cijene.items() if v in gid]})
    postajas += [{"obveznik_id": 9, "cjenici": [{"gorivo_id": 99, "cijena": 1.49}]} for _ in range(30)]
    return {"obvezniks": obvezniks, "gorivos": gorivos, "postajas": postajas}


HEP_HTML = """<html><head><style>.x{}</style><script>var a=1;</script></head><body>
<p>Krajnji kupci kategorije poduzetništvo plaćaju cijenu radne energije u iznosu od 0,091324 EUR/kWh
(bez PDV-a) po&nbsp;jedinstvenoj tarifi, odnosno <b>0,097189 EUR/kWh u višoj tarifi</b> i
0,047688 EUR/kWh u nižoj tarifi, u razdoblju od 1. listopada 2026. do 31. ožujka 2027.</p></body></html>"""


class MzoeTest(SimpleTestCase):
    def test_najcesca_cijena_ina_postaja(self):
        r = obradi_mzoe(podaci_mzoe())
        self.assertEqual(set(r), set(INA_GORIVA))
        self.assertEqual(r["ina_es95"], (Decimal("1.53"), 60))
        self.assertEqual(r["ina_ed"][0], Decimal("1.79"))
        self.assertEqual(r["ina_plavi"][0], Decimal("1.26"))

    def test_autoceste_i_druge_tvrtke_ne_utjecu(self):
        r = obradi_mzoe(podaci_mzoe(autocesta=25))
        self.assertEqual(r["ina_es95"][0], Decimal("1.53"))

    def test_premalo_postaja(self):
        with self.assertRaises(GreskaIzvora):
            obradi_mzoe(podaci_mzoe(ina_postaja=30, autocesta=0))

    def test_cijena_nije_jednoznacna(self):
        p = podaci_mzoe(ina_postaja=60, autocesta=0)
        # polovica postaja ima jednu, polovica drugu cijenu u 6 razlicitih iznosa -> najcesca < 40 %
        for i, postaja in enumerate(p["postajas"][:60]):
            postaja["cjenici"][0]["cijena"] = 1.40 + (i % 6) / 100
        with self.assertRaisesRegex(GreskaIzvora, "jednoznačna"):
            obradi_mzoe(p)

    def test_nedostaje_gorivo(self):
        with self.assertRaisesRegex(GreskaIzvora, "PLAVI"):
            obradi_mzoe(podaci_mzoe(bez="ina_plavi"))

    def test_nevjerojatne_cijene_se_zanemaruju(self):
        p = podaci_mzoe()
        for postaja in p["postajas"][:5]:
            postaja["cjenici"][0]["cijena"] = 153  # greska u izvoru (centi umjesto eura)
        self.assertEqual(obradi_mzoe(p)["ina_es95"], (Decimal("1.53"), 55))

    def test_pokvaren_oblik_podataka(self):
        with self.assertRaises(GreskaIzvora):
            obradi_mzoe({"obvezniks": []})
        with self.assertRaises(GreskaIzvora):
            obradi_mzoe(None)

    def _odgovor(self, sadrzaj):
        o = mock.Mock(content=sadrzaj)
        o.raise_for_status.return_value = None
        return o

    def test_preuzmi_gorivo_gzip(self):
        sirovo = gzip.compress(json.dumps(podaci_mzoe()).encode())
        with mock.patch.object(izvori.requests, "get", return_value=self._odgovor(sirovo)) as get:
            r = izvori.preuzmi_gorivo()
        self.assertEqual(get.call_args.args[0], izvori.MZOE_URL)
        self.assertEqual(r["ina_ed_premium"][0], Decimal("2.02"))

    def test_preuzmi_gorivo_vec_raspakirano(self):
        sirovo = json.dumps(podaci_mzoe()).encode()
        with mock.patch.object(izvori.requests, "get", return_value=self._odgovor(sirovo)):
            self.assertIn("ina_es95", izvori.preuzmi_gorivo())

    def test_preuzmi_gorivo_neispravan_json(self):
        with mock.patch.object(izvori.requests, "get", return_value=self._odgovor(b"<html>greska</html>")):
            with self.assertRaises(GreskaIzvora):
                izvori.preuzmi_gorivo()


class HepTest(SimpleTestCase):
    def test_tarife_i_razdoblje(self):
        r = obradi_hep(HEP_HTML)
        self.assertEqual(r["jedinstvena_tarifa"], Decimal("0.091324"))
        self.assertEqual(r["visa_tarifa"], Decimal("0.097189"))
        self.assertEqual(r["niza_tarifa"], Decimal("0.047688"))
        self.assertEqual(r["vrijedi_od"], datetime.date(2026, 10, 1))
        self.assertEqual(r["vrijedi_do"], datetime.date(2027, 3, 31))

    def test_bez_razdoblja(self):
        html = HEP_HTML.split(", u razdoblju")[0] + ".</p>"
        r = obradi_hep(html)
        self.assertIsNone(r["vrijedi_od"])
        self.assertEqual(r["niza_tarifa"], Decimal("0.047688"))

    def test_stranica_promijenjena(self):
        with self.assertRaises(GreskaIzvora):
            obradi_hep("<p>Stranica je u izradi.</p>")

    def test_nevjerojatna_vrijednost(self):
        with self.assertRaisesRegex(GreskaIzvora, "Nevjerojatna"):
            obradi_hep(HEP_HTML.replace("0,097189", "9,7189"))

    def test_datum(self):
        self.assertEqual(izvori._datum("1. listopada 2026"), datetime.date(2026, 10, 1))
        self.assertEqual(izvori._datum("15. studenog 2026"), datetime.date(2026, 11, 15))
        self.assertIsNone(izvori._datum("1. mjeseca 2026"))

    def test_broj(self):
        self.assertEqual(izvori._broj("1.234,5"), Decimal("1234.5"))
        self.assertEqual(izvori._broj("0.5"), Decimal("0.5"))

    def test_preuzmi_struju(self):
        o = mock.Mock(text=HEP_HTML, encoding="utf-8")
        o.raise_for_status.return_value = None
        with mock.patch.object(izvori.requests, "get", return_value=o) as get:
            r = izvori.preuzmi_struju()
        self.assertEqual(get.call_args.args[0], izvori.HEP_URL)
        self.assertEqual(r["jedinstvena_tarifa"], Decimal("0.091324"))
