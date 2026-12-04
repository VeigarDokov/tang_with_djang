"""Podaci za pocetnu stranicu: cijene goriva i struje, financije i novosti."""
import datetime
import os
import uuid
from decimal import Decimal

from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.db import models
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.utils import timezone
from django.utils.text import get_valid_filename


class CijenaGoriva(models.Model):
    """Jedno ocitanje cijene goriva. Najnovije po vrsti prikazuje se na stranici."""

    # Goriva s INA-inih benzinskih postaja (cijene izvan autocesta)
    ES95 = "ina_es95"
    ED = "ina_ed"
    ES95_PREMIUM = "ina_es95_premium"
    ED_PREMIUM = "ina_ed_premium"
    PLAVI = "ina_plavi"
    VRSTE = [
        (ES95, "Eurosuper 95 Class Plus"),
        (ED, "Eurodizel Class Plus"),
        (ES95_PREMIUM, "Eurosuper 95 Class Plus Premium"),
        (ED_PREMIUM, "Eurodizel Class Plus Premium"),
        (PLAVI, "Eurodizel plavi"),
    ]

    vrsta = models.CharField("vrsta goriva", max_length=20, choices=VRSTE)
    cijena = models.DecimalField("cijena (€/l)", max_digits=6, decimal_places=3)
    promjena = models.DecimalField(
        "zadnja promjena (€/l)", max_digits=6, decimal_places=3, default=Decimal("0"),
        help_text="Razlika u odnosu na prethodnu različitu cijenu. Negativno = pojeftinjenje.")
    datum = models.DateField("datum podatka")
    izvor = models.CharField("izvor", max_length=200, default="INA – Ministarstvo gospodarstva (mzoe-gor.hr)")
    preuzeto = models.DateTimeField("spremljeno", auto_now_add=True)

    class Meta:
        verbose_name = "cijena goriva"
        verbose_name_plural = "cijene goriva"
        ordering = ["-datum", "-preuzeto"]

    def __str__(self):
        return f"{self.get_vrsta_display()}: {self.cijena} €/l ({self.datum:%d.%m.%Y.})"


class CijenaStruje(models.Model):
    """Cijena radne energije HEP Elektre za kategoriju poduzetnistvo."""

    naziv = models.CharField("naziv", max_length=120, default="HEP Elektra – poduzetništvo")
    jedinstvena_tarifa = models.DecimalField("jedinstvena tarifa (€/kWh)", max_digits=8, decimal_places=6)
    visa_tarifa = models.DecimalField("viša tarifa VT (€/kWh)", max_digits=8, decimal_places=6)
    niza_tarifa = models.DecimalField("niža tarifa NT (€/kWh)", max_digits=8, decimal_places=6)
    vrijedi_od = models.DateField("vrijedi od", null=True, blank=True)
    vrijedi_do = models.DateField("vrijedi do", null=True, blank=True)
    izvor = models.URLField("izvor", default="https://www.hep.hr/elektra/poduzetnistvo/tarifne-stavke-cijene/1578")
    preuzeto = models.DateTimeField("spremljeno", auto_now_add=True)

    class Meta:
        verbose_name = "cijena struje"
        verbose_name_plural = "cijene struje"
        ordering = ["-preuzeto"]

    def __str__(self):
        return f"{self.naziv}: {self.jedinstvena_tarifa} €/kWh"


class FinancijskaGodina(models.Model):
    """Godisnji rezultati. Admin unosi jednom godisnje nakon predaje GFI-ja."""

    godina = models.PositiveSmallIntegerField("godina", unique=True)
    prihodi = models.DecimalField("ukupni prihodi (€)", max_digits=14, decimal_places=2)
    rashodi = models.DecimalField("ukupni rashodi (€)", max_digits=14, decimal_places=2)
    napomena = models.CharField("napomena", max_length=200, blank=True)

    class Meta:
        verbose_name = "financijska godina"
        verbose_name_plural = "financijske godine"
        ordering = ["godina"]

    def __str__(self):
        return str(self.godina)

    @property
    def dobit(self):
        """Dobit prije poreza = ukupni prihodi - ukupni rashodi."""
        return self.prihodi - self.rashodi

    @property
    def marza(self):
        if not self.prihodi:
            return None
        return self.dobit / self.prihodi * 100


class Novost(models.Model):
    PROJEKTI = "projekti"
    TVRTKA = "tvrtka"
    ZAPOSLJAVANJE = "zaposljavanje"
    PARTNERSTVO = "partnerstvo"
    UGOVORI = "ugovori"
    OSTALO = "ostalo"
    KATEGORIJE = [
        (PROJEKTI, "Projekti"),
        (TVRTKA, "Tvrtka"),
        (ZAPOSLJAVANJE, "Zapošljavanje"),
        (PARTNERSTVO, "Partnerstvo"),
        (UGOVORI, "Ugovori"),
        (OSTALO, "Ostalo"),
    ]
    KATEGORIJE_EN = {PROJEKTI: "Projects", TVRTKA: "Company", ZAPOSLJAVANJE: "Careers",
                     PARTNERSTVO: "Partnership", UGOVORI: "Contracts", OSTALO: "News"}

    naslov = models.CharField("naslov (HR)", max_length=200)
    naslov_en = models.CharField("naslov (EN)", max_length=200, blank=True)
    kategorija = models.CharField("kategorija", max_length=20, choices=KATEGORIJE, default=PROJEKTI)
    datum = models.DateField("datum")
    sazetak = models.TextField("tekst (HR)", help_text="Dva do četiri odlomka; prazan red odvaja odlomke.")
    sazetak_en = models.TextField("tekst (EN)", blank=True)
    podatak_1 = models.CharField("istaknuti podatak 1", max_length=40, blank=True, help_text="npr. ≈ 1,2 mil. €")
    podatak_1_opis = models.CharField("opis podatka 1 (HR)", max_length=80, blank=True)
    podatak_1_opis_en = models.CharField("opis podatka 1 (EN)", max_length=80, blank=True)
    podatak_2 = models.CharField("istaknuti podatak 2", max_length=40, blank=True)
    podatak_2_opis = models.CharField("opis podatka 2 (HR)", max_length=80, blank=True)
    podatak_2_opis_en = models.CharField("opis podatka 2 (EN)", max_length=80, blank=True)
    poveznica = models.URLField("poveznica na cijelu vijest", blank=True)
    poveznica_naziv = models.CharField("naziv izvora poveznice", max_length=60, blank=True, help_text="npr. solta.hr")
    objavljeno = models.BooleanField("objavljeno", default=True)
    na_traci = models.BooleanField("prikaži na pokretnoj traci", default=True)

    class Meta:
        verbose_name = "novost"
        verbose_name_plural = "novosti"
        ordering = ["-datum", "-id"]

    def __str__(self):
        return f"{self.datum:%d.%m.%Y.} – {self.naslov}"

    def kategorija_en(self):
        return self.KATEGORIJE_EN.get(self.kategorija, "News")

    @staticmethod
    def _odlomci(tekst):
        return [p.strip() for p in (tekst or "").replace("\r\n", "\n").split("\n\n") if p.strip()]

    def odlomci(self):
        return self._odlomci(self.sazetak)

    def odlomci_en(self):
        return self._odlomci(self.sazetak_en) or self.odlomci()



class ZaposleniQuerySet(models.QuerySet):
    def aktivni(self, dan=None):
        """Zaposlenici prijavljeni na zadani dan (danas): prijava do tog dana, odjava nije ili je taj dan ili kasnije."""
        dan = dan or timezone.localdate()
        return self.filter(datum_prijave__lte=dan).filter(
            models.Q(datum_odjave__isnull=True) | models.Q(datum_odjave__gte=dan))


class Zaposlenik(models.Model):
    """Radnik tvrtke. Ima korisnički račun (za preuzimanje datoteka); broj aktivnih prikazuje se na stranici.

    Datum rođenja i bruto plaća vide se samo u sučelju za upravljanje, nikad na javnoj stranici.
    """

    PUNO, NEPUNO = "puno", "nepuno"
    RADNO_VRIJEME = [(PUNO, "Puno radno vrijeme"), (NEPUNO, "Nepuno radno vrijeme")]

    korisnik = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="zaposlenik",
                                    verbose_name="korisnički račun")
    redni_broj = models.PositiveSmallIntegerField("redni broj", null=True, blank=True,
                                                  help_text="Nije obavezno, npr. broj iz popisa zaposlenika.")
    datum_rodenja = models.DateField("datum rođenja")
    funkcija = models.CharField("funkcija / radno mjesto", max_length=150)
    datum_prijave = models.DateField("datum prijave")
    radno_vrijeme = models.CharField("radno vrijeme", max_length=6, choices=RADNO_VRIJEME, default=PUNO)
    neto_placa = models.DecimalField("neto plaća (€)", max_digits=9, decimal_places=2, null=True, blank=True,
                                     help_text="Iz obračuna plaće. Nije obavezno.")
    bruto_placa = models.DecimalField("prijavljena bruto plaća (€)", max_digits=9, decimal_places=2)
    trosak_poslodavca = models.DecimalField("trošak poslodavca (€)", max_digits=9, decimal_places=2, null=True,
                                            blank=True, help_text="Bruto 2 – ukupni trošak plaće za poslodavca. Nije obavezno.")
    datum_odjave = models.DateField("datum odjave", null=True, blank=True,
                                    help_text="Prazno dok je radnik zaposlen. Zadnji dan rada.")
    napomena = models.CharField("napomena", max_length=300, blank=True)

    objects = ZaposleniQuerySet.as_manager()

    class Meta:
        verbose_name = "zaposlenik"
        verbose_name_plural = "zaposlenici"
        ordering = ["datum_odjave", "redni_broj", "korisnik__last_name", "korisnik__first_name"]

    def __str__(self):
        return f"{self.ime_prezime} – {self.funkcija}"

    @property
    def ime_prezime(self):
        return self.korisnik.get_full_name() or self.korisnik.get_username()

    def aktivan(self, dan=None):
        dan = dan or timezone.localdate()
        return self.datum_prijave <= dan and (self.datum_odjave is None or self.datum_odjave >= dan)

    @property
    def nepuno(self):
        return self.radno_vrijeme == self.NEPUNO

    # ---------- Radni staz kod poslodavca i minuli rad ----------
    MINULI_RAD_PO_GODINI = Decimal("0.5")  # posto za svaku napunjenu godinu rada kod poslodavca

    def staz(self, dan=None):
        """(godine, mjeseci, dani) rada kod poslodavca, racunajuci i prvi i zadnji dan.

        Za zaposlene se racuna do danas, za odjavljene do datuma odjave. Prije pocetka rada je (0, 0, 0)."""
        dan = dan or timezone.localdate()
        kraj = self.datum_odjave if self.datum_odjave and self.datum_odjave < dan else dan
        if not self.datum_prijave or kraj < self.datum_prijave:
            return (0, 0, 0)
        poc = self.datum_prijave
        do = kraj + datetime.timedelta(days=1)  # zadnji dan rada se racuna
        g, m, d = do.year - poc.year, do.month - poc.month, do.day - poc.day
        if d < 0:
            m -= 1
            prethodni = (do.replace(day=1) - datetime.timedelta(days=1))
            d += prethodni.day
        if m < 0:
            g -= 1
            m += 12
        return (g, m, d)

    @property
    def staz_dani(self):
        """Ukupni broj dana rada kod poslodavca (za razvrstavanje)."""
        dan = timezone.localdate()
        kraj = self.datum_odjave if self.datum_odjave and self.datum_odjave < dan else dan
        if not self.datum_prijave or kraj < self.datum_prijave:
            return 0
        return (kraj - self.datum_prijave).days + 1

    @property
    def napunjene_godine(self):
        return self.staz()[0]

    @property
    def staz_tekst(self):
        g, m, d = self.staz()
        if not (g or m or d):
            return "–"
        dijelovi = []
        if g:
            dijelovi.append(f"{g} god.")
        if m:
            dijelovi.append(f"{m} mj.")
        if d or not dijelovi:
            dijelovi.append(f"{d} {'dan' if d % 10 == 1 and d % 100 != 11 else 'dana'}")
        return " ".join(dijelovi)

    @property
    def staz_kratko(self):
        """Kraci zapis za tablicu, npr. '2 g. 10 mj. 26 d.'"""
        g, m, d = self.staz()
        if not (g or m or d):
            return "–"
        return " ".join(x for x in (f"{g} g." if g else "", f"{m} mj." if m else "", f"{d} d." if d else "") if x)

    @property
    def minuli_rad(self):
        """Postotak dodatka za minuli rad: 0,5 % za svaku napunjenu godinu rada kod poslodavca."""
        return self.MINULI_RAD_PO_GODINI * self.napunjene_godine

    @property
    def minuli_rad_tekst(self):
        t = f"{self.minuli_rad:.1f}".replace(".", ",")
        if t.endswith(",0"):
            t = t[:-2]
        return t + "\u00a0%"

    @property
    def minuli_rad_iznos(self):
        """Mjesecni iznos minulog rada sadrzan u upisanoj bruto placi (bruto ukljucuje minuli rad), ili None."""
        if not self.minuli_rad or self.bruto_placa is None:
            return None
        osnovna = self.bruto_placa * Decimal(100) / (Decimal(100) + self.minuli_rad)
        return (self.bruto_placa - osnovna).quantize(Decimal("0.01"))


def privatno_spremiste():
    """Datoteke korisnika spremaju se izvan static/media mapa, pa ih nitko ne moze otvoriti izravnom adresom."""
    return FileSystemStorage(location=getattr(settings, "PRIVATNE_DATOTEKE_ROOT",
                                              os.path.join(settings.BASE_DIR, "privatne_datoteke")))


def _put_datoteke(instanca, ime):
    return f"korisnik_{instanca.korisnik_id}/{uuid.uuid4().hex[:10]}_{get_valid_filename(os.path.basename(ime))}"


class Datoteka(models.Model):
    """Datoteka koju administrator dodijeli jednom korisniku; samo taj korisnik je moze preuzeti."""

    korisnik = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="datoteke",
                                 verbose_name="korisnik")
    naziv = models.CharField("naziv", max_length=150, blank=True,
                             help_text="Nije obavezno – ako ostane prazno, koristi se ime datoteke.")
    opis = models.CharField("opis", max_length=300, blank=True)
    datoteka = models.FileField("datoteka", upload_to=_put_datoteke, storage=privatno_spremiste, max_length=300)
    ime_datoteke = models.CharField("izvorno ime datoteke", max_length=255, editable=False)
    velicina = models.PositiveBigIntegerField("veličina (B)", default=0, editable=False)
    dodano = models.DateTimeField("dodano", auto_now_add=True)

    class Meta:
        verbose_name = "datoteka"
        verbose_name_plural = "datoteke"
        ordering = ["-dodano", "-id"]

    def __str__(self):
        return f"{self.prikazni_naziv} ({self.korisnik})"

    @property
    def prikazni_naziv(self):
        return self.naziv or self.ime_datoteke

    @property
    def nastavak(self):
        return os.path.splitext(self.ime_datoteke)[1].lstrip(".").upper() or "DATOTEKA"

    def velicina_tekst(self):
        b = self.velicina
        for jed in ("B", "KB", "MB", "GB"):
            if b < 1024 or jed == "GB":
                return (f"{b:.0f} {jed}" if jed == "B" else f"{b:.1f} {jed}").replace(".", ",")
            b /= 1024

    def save(self, *args, **kwargs):
        if self.datoteka and not self.ime_datoteke:
            self.ime_datoteke = os.path.basename(self.datoteka.name)[:255]
        if self.datoteka and not self.velicina:
            try:
                self.velicina = self.datoteka.size
            except (OSError, ValueError):
                pass
        super().save(*args, **kwargs)


@receiver(post_delete, sender=Datoteka)
def _obrisi_s_diska(sender, instance, **kwargs):
    """Kad se zapis obrise (i kad se obrise korisnik), obrisi i datoteku s diska."""
    if instance.datoteka:
        instance.datoteka.delete(save=False)


class Ovlasti(models.Model):
    """Što korisnik smije u sučelju za upravljanje (/upravljanje/).

    Glavni administrator (superuser) uvijek smije sve i nitko ga ne može mijenjati ni obrisati.
    Administrator vidi i uređuje sve, dodaje korisnike i dodjeljuje ovlasti.
    Prilagođeno: za svaki dio upravljanja razina 0 = nema pristupa, 1 = samo pregled, 2 = pregled i uređivanje.
    """

    KORISNIK, PRILAGODENO, ADMINISTRATOR = "korisnik", "prilagodeno", "administrator"
    ULOGE = [(KORISNIK, "Korisnik"), (PRILAGODENO, "Prilagođeno"), (ADMINISTRATOR, "Administrator")]
    NEMA, PREGLED, UREDIVANJE = 0, 1, 2
    RAZINE = [(NEMA, "Nema pristupa"), (PREGLED, "Samo pregled"), (UREDIVANJE, "Pregled i uređivanje")]
    # (polje, naziv, opis) – redoslijed kao u upravljanju
    DIJELOVI = [
        ("posjeti", "Posjeti stranice", "statistika posjeta; uređivanje = i tajna poveznica za označavanje uređaja koji se ne broje"),
        ("upiti", "Upiti s web stranice", "čitanje upita; uređivanje = brisanje upita"),
        ("korisnici", "Korisnici i datoteke", "uređivanje = dodavanje korisnika i datoteka (bez dodjele ovlasti)"),
        ("zaposleni", "Zaposleni", "ime, funkcija, datum prijave, radno vrijeme, datoteke"),
        ("zaposleni_osjetljivo", "Zaposleni – plaće i datumi rođenja", "osjetljivi podaci; samo uz pristup „Zaposleni”"),
        ("financije", "Financije", "prihodi i rashodi po godinama"),
        ("novosti", "Novosti", ""),
        ("karijera", "Karijera – oglasi i prijave za posao", "čitanje prijava; uređivanje = oglasi i brisanje prijava"),
        ("cijene", "Cijene goriva i struje", "pregled i ručno osvježavanje"),
    ]

    korisnik = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="ovlasti",
                                    verbose_name="korisnik")
    uloga = models.CharField("uloga", max_length=15, choices=ULOGE, default=KORISNIK)
    posjeti = models.PositiveSmallIntegerField("posjeti stranice", choices=RAZINE, default=NEMA)
    upiti = models.PositiveSmallIntegerField("upiti s web stranice", choices=RAZINE, default=NEMA)
    korisnici = models.PositiveSmallIntegerField("korisnici i datoteke", choices=RAZINE, default=NEMA)
    zaposleni = models.PositiveSmallIntegerField("zaposleni", choices=RAZINE, default=NEMA)
    zaposleni_osjetljivo = models.PositiveSmallIntegerField("zaposleni – plaće i datumi rođenja", choices=RAZINE,
                                                            default=NEMA)
    financije = models.PositiveSmallIntegerField("financije", choices=RAZINE, default=NEMA)
    novosti = models.PositiveSmallIntegerField("novosti", choices=RAZINE, default=NEMA)
    karijera = models.PositiveSmallIntegerField("karijera – oglasi i prijave", choices=RAZINE, default=NEMA)
    cijene = models.PositiveSmallIntegerField("cijene goriva i struje", choices=RAZINE, default=NEMA)
    azurirano = models.DateTimeField("ažurirano", auto_now=True)

    class Meta:
        verbose_name = "ovlasti korisnika"
        verbose_name_plural = "ovlasti korisnika"

    def __str__(self):
        return f"{self.korisnik} – {self.get_uloga_display()}"


def razina(korisnik, dio):
    """Razina pristupa (0, 1, 2) korisnika za dio upravljanja."""
    if not (korisnik and korisnik.is_authenticated and korisnik.is_active):
        return Ovlasti.NEMA
    if korisnik.is_superuser:
        return Ovlasti.UREDIVANJE
    if not korisnik.is_staff:
        return Ovlasti.NEMA
    o = getattr(korisnik, "ovlasti", None) if _ima_ovlasti(korisnik) else None
    # osoblje bez zapisa o ovlastima (stari racuni) ima puni pristup, kao administrator
    if o is None or o.uloga == Ovlasti.ADMINISTRATOR:
        return Ovlasti.UREDIVANJE
    if o.uloga != Ovlasti.PRILAGODENO:
        return Ovlasti.NEMA
    r = getattr(o, dio)
    if dio == "zaposleni_osjetljivo":
        r = min(r, o.zaposleni)
    return r


def _ima_ovlasti(korisnik):
    try:
        korisnik.ovlasti
        return True
    except Ovlasti.DoesNotExist:
        return False


def je_administrator(korisnik):
    """Smije li korisnik dodavati korisnike s pristupom upravljanju i dodjeljivati ovlasti."""
    if not (korisnik and korisnik.is_authenticated and korisnik.is_active):
        return False
    if korisnik.is_superuser:
        return True
    if not korisnik.is_staff:
        return False
    return not _ima_ovlasti(korisnik) or korisnik.ovlasti.uloga == Ovlasti.ADMINISTRATOR


def prava(korisnik):
    """Sve razine korisnika na jednom mjestu (za predloske): prava.financije, prava.admin, prava.ikakav_pristup."""
    p = {dio: razina(korisnik, dio) for dio, _, _ in Ovlasti.DIJELOVI}
    p["admin"] = je_administrator(korisnik)
    p["ikakav_pristup"] = any(v for k, v in p.items() if k != "admin") or p["admin"]
    return p


def opis_ovlasti(korisnik):
    """(oznaka, css klasa, detalj) za popis korisnika."""
    if korisnik.is_superuser:
        return "Glavni administrator", "glavni", ""
    if not korisnik.is_staff:
        return "Korisnik", "siva", "samo svoje datoteke"
    if je_administrator(korisnik):
        return "Administrator", "admin", ""
    o = korisnik.ovlasti
    dijelovi = []
    for dio, naziv, _ in Ovlasti.DIJELOVI:
        r = getattr(o, dio)
        if r:
            dijelovi.append(naziv.replace("Zaposleni – plaće i datumi rođenja", "plaće")
                            + (" (pregled)" if r == Ovlasti.PREGLED else ""))
    return "Prilagođeno", "prilag", ", ".join(dijelovi) or "bez pristupa"



class OglasPosao(models.Model):
    """Otvoreno radno mjesto u sekciji Karijera na pocetnoj stranici."""

    naziv = models.CharField("naziv radnog mjesta", max_length=100)
    naziv_en = models.CharField("naziv (engleski)", max_length=100, blank=True,
                                help_text="Nije obavezno – ako ostane prazno, prikazuje se hrvatski naziv.")
    opis = models.CharField("kratki opis", max_length=300)
    opis_en = models.CharField("kratki opis (engleski)", max_length=300, blank=True)
    oznake = models.CharField("oznake", max_length=150, default="Puno radno vrijeme, Teren", blank=True,
                              help_text="Odvojene zarezom, npr. Puno radno vrijeme, Teren")
    oznake_en = models.CharField("oznake (engleski)", max_length=150, default="Full time, On site", blank=True)
    otvoren = models.BooleanField("oglas je otvoren", default=True,
                                  help_text="Zatvoreni oglas se ne prikazuje na stranici.")
    redoslijed = models.PositiveSmallIntegerField("redoslijed", default=0)
    dodano = models.DateTimeField("dodano", auto_now_add=True)

    class Meta:
        verbose_name = "oglas za posao"
        verbose_name_plural = "oglasi za posao"
        ordering = ["redoslijed", "id"]

    def __str__(self):
        return self.naziv + ("" if self.otvoren else " (zatvoren)")

    def prikaz(self, lang="hr"):
        en = lang == "en"
        oznake = (self.oznake_en if en and self.oznake_en else self.oznake) or ""
        return {"pk": self.pk, "naziv": (self.naziv_en if en and self.naziv_en else self.naziv),
                "opis": (self.opis_en if en and self.opis_en else self.opis),
                "oznake": [o.strip() for o in oznake.split(",") if o.strip()]}


class PrijavaPosao(models.Model):
    """Prijava za posao poslana obrascem u sekciji Karijera. Cuva se najdulje 6 mjeseci."""

    CUVANJE_DANA = 183
    OTVORENA = "Otvorena prijava"

    ime = models.CharField("ime i prezime", max_length=80)
    telefon = models.CharField("telefon", max_length=40)
    email = models.EmailField("e-pošta", blank=True)
    mjesto = models.CharField("radno mjesto", max_length=100)
    oglas = models.ForeignKey(OglasPosao, on_delete=models.SET_NULL, null=True, blank=True, related_name="prijave",
                              verbose_name="oglas")
    poruka = models.TextField("ukratko o sebi", blank=True)
    zaprimljeno = models.DateTimeField("zaprimljeno", auto_now_add=True)

    class Meta:
        verbose_name = "prijava za posao"
        verbose_name_plural = "prijave za posao"
        ordering = ["-zaprimljeno", "-id"]

    def __str__(self):
        return f"{self.ime} – {self.mjesto}"

    @classmethod
    def obrisi_stare(cls, dana=None):
        granica = timezone.now() - datetime.timedelta(days=dana or cls.CUVANJE_DANA)
        return cls.objects.filter(zaprimljeno__lt=granica).delete()[0]


class Posjetitelj(models.Model):
    """Jedan posjetitelj javne stranice u jednom danu (zbirni podaci, bez IP adrese)."""
    datum = models.DateField("dan", db_index=True)
    sat = models.PositiveSmallIntegerField("sat prvog posjeta", default=0)
    # jednosmjerni otisak za brojanje razlicitih posjetitelja u danu; brise se nakon dva dana
    otisak = models.CharField(max_length=24, blank=True, db_index=True)
    grad = models.CharField("mjesto", max_length=100, blank=True)
    drzava = models.CharField("država", max_length=100, blank=True)
    izvor = models.CharField("izvor", max_length=120, blank=True)
    uredaj = models.CharField("uređaj", max_length=20, blank=True)
    preglednik = models.CharField("preglednik", max_length=30, blank=True)

    class Meta:
        verbose_name = "posjetitelj (dan)"
        verbose_name_plural = "posjetitelji (po danu)"
        ordering = ["-datum", "-sat"]

    def __str__(self):
        return f"{self.datum} {self.grad or self.drzava}"


class PregledStranice(models.Model):
    """Broj pregleda jedne javne stranice u jednom danu."""
    datum = models.DateField("dan", db_index=True)
    stranica = models.CharField(max_length=60)
    broj = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = "pregled stranice (dan)"
        verbose_name_plural = "pregledi stranica (po danu)"
        ordering = ["-datum", "stranica"]
        constraints = [models.UniqueConstraint(fields=["datum", "stranica"], name="pregled_dan_stranica")]

    def __str__(self):
        return f"{self.datum} {self.stranica}: {self.broj}"
