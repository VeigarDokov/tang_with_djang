from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import SetPasswordForm, UserCreationForm

from .datum import DatumWidget
from .models import Datoteka, FinancijskaGodina, Novost, OglasPosao, Ovlasti, Zaposlenik

User = get_user_model()
NAJVECA_DATOTEKA_MB = 50


class FinancijskaGodinaForm(forms.ModelForm):
    class Meta:
        model = FinancijskaGodina
        fields = ["godina", "prihodi", "rashodi", "napomena"]
        labels = {"prihodi": "Ukupni prihodi (€)", "rashodi": "Ukupni rashodi (€)"}
        help_texts = {
            "prihodi": "Iz godišnjeg financijskog izvještaja (GFI), u eurima, npr. 723000",
            "rashodi": "Iz godišnjeg financijskog izvještaja (GFI), u eurima, npr. 661000",
            "napomena": "Nije obavezno, npr. izvor podatka",
        }
        widgets = {
            "godina": forms.NumberInput(attrs={"min": 2023, "max": 2100}),
            "prihodi": forms.NumberInput(attrs={"step": "0.01", "min": 0}),
            "rashodi": forms.NumberInput(attrs={"step": "0.01", "min": 0}),
        }

    def clean_godina(self):
        g = self.cleaned_data["godina"]
        if not 2000 <= g <= 2100:
            raise forms.ValidationError("Upišite ispravnu godinu.")
        return g

    def clean(self):
        d = super().clean()
        for k in ("prihodi", "rashodi"):
            if d.get(k) is not None and d[k] < 0:
                self.add_error(k, "Iznos ne može biti negativan.")
        return d


class NovostForm(forms.ModelForm):
    class Meta:
        model = Novost
        fields = ["naslov", "kategorija", "datum", "sazetak", "podatak_1", "podatak_1_opis", "podatak_2",
                  "podatak_2_opis", "poveznica", "poveznica_naziv", "objavljeno", "na_traci",
                  "naslov_en", "sazetak_en", "podatak_1_opis_en", "podatak_2_opis_en"]
        labels = {"naslov": "Naslov", "sazetak": "Tekst vijesti", "podatak_1": "Istaknuti podatak 1",
                  "podatak_2": "Istaknuti podatak 2", "podatak_1_opis": "Opis podatka 1",
                  "podatak_2_opis": "Opis podatka 2", "naslov_en": "Naslov (engleski)",
                  "sazetak_en": "Tekst vijesti (engleski)", "podatak_1_opis_en": "Opis podatka 1 (engleski)",
                  "podatak_2_opis_en": "Opis podatka 2 (engleski)", "objavljeno": "Objavi na stranici",
                  "na_traci": "Prikaži na pokretnoj traci"}
        help_texts = {"sazetak": "Prazan red između odlomaka odvaja odlomke.",
                      "sazetak_en": "Nije obavezno – ako ostane prazno, prikazuje se hrvatski tekst."}
        widgets = {
            "datum": DatumWidget(),
            "sazetak": forms.Textarea(attrs={"rows": 7}),
            "sazetak_en": forms.Textarea(attrs={"rows": 5}),
        }


class NoviKorisnikForm(UserCreationForm):
    first_name = forms.CharField(label="Ime", max_length=150, required=False)
    last_name = forms.CharField(label="Prezime", max_length=150, required=False)
    tvrtka = forms.CharField(label="Tvrtka / naručitelj", max_length=150, required=False,
                             help_text="Nije obavezno, npr. naziv tvrtke ili javnog naručitelja.")
    email = forms.EmailField(label="E-pošta", required=False)

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "first_name", "last_name", "email")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Korisničko ime"
        self.fields["username"].help_text = "Do 150 znakova: slova, brojke i @ . + - _"
        self.fields["password1"].label = "Lozinka"
        self.fields["password1"].help_text = "Najmanje 8 znakova, ne smije biti samo brojke ni preslična korisničkom imenu."
        self.fields["password2"].label = "Ponovite lozinku"
        self.fields["password2"].help_text = ""
        for k in ("usable_password",):
            self.fields.pop(k, None)

    def save(self, commit=True):
        u = super().save(commit=False)
        u.is_staff = False
        u.is_superuser = False
        tvrtka = self.cleaned_data.get("tvrtka", "").strip()
        if tvrtka:
            # naziv tvrtke cuva se u prezimenu ako prezime nije upisano, inace uz ime
            u.last_name = (u.last_name + " · " + tvrtka).strip(" ·")[:150] if u.last_name else tvrtka[:150]
        if commit:
            u.save()
        return u


class UrediKorisnikaForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ("first_name", "last_name", "email", "is_active")
        labels = {"first_name": "Ime", "last_name": "Prezime / tvrtka", "email": "E-pošta",
                  "is_active": "Račun je aktivan (korisnik se može prijaviti)"}


class NovaLozinkaForm(SetPasswordForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["new_password1"].label = "Nova lozinka"
        self.fields["new_password1"].help_text = "Najmanje 8 znakova."
        self.fields["new_password2"].label = "Ponovite novu lozinku"


class DatotekaForm(forms.ModelForm):
    class Meta:
        model = Datoteka
        fields = ("datoteka", "naziv", "opis")
        labels = {"datoteka": "Datoteka", "naziv": "Naziv (nije obavezno)", "opis": "Opis (nije obavezno)"}
        help_texts = {"datoteka": f"Bilo koja vrsta datoteke (PDF, DOCX, XLSX, DWG, ZIP…), najviše {NAJVECA_DATOTEKA_MB} MB.",
                      "opis": "npr. Ponudbeni troškovnik, verzija 2"}

    def clean_datoteka(self):
        f = self.cleaned_data.get("datoteka")
        if f and f.size > NAJVECA_DATOTEKA_MB * 1024 * 1024:
            raise forms.ValidationError(f"Datoteka je veća od {NAJVECA_DATOTEKA_MB} MB.")
        if f:
            self.instance.ime_datoteke = f.name[:255]
            self.instance.velicina = f.size
        return f


class ZaposlenikForm(forms.ModelForm):
    """Podaci o radniku. Ime i prezime spremaju se u korisnički račun."""

    ime = forms.CharField(label="Ime", max_length=150)
    prezime = forms.CharField(label="Prezime", max_length=150)
    racun_aktivan = forms.BooleanField(label="Račun je aktivan (radnik se može prijaviti i preuzimati datoteke)",
                                       required=False, initial=True)

    class Meta:
        model = Zaposlenik
        fields = ("redni_broj", "funkcija", "datum_rodenja", "datum_prijave", "radno_vrijeme", "neto_placa",
                  "bruto_placa", "trosak_poslodavca", "datum_odjave", "napomena")
        help_texts = {"bruto_placa": "Mjesečna bruto plaća za puni mjesec: osnovna plaća iz ugovora uvećana za minuli rad, bez nagrada i naknada, npr. 2444.20",
                      "neto_placa": "Neto za puni mjesec iz obračuna plaće, bez naknada (prehrana, terenski dodatak, nagrade).",
                      "trosak_poslodavca": "Bruto + 16,5 % zdravstvenog osiguranja, bez naknada."}
        widgets = {
            "datum_rodenja": DatumWidget(),
            "datum_prijave": DatumWidget(),
            "datum_odjave": DatumWidget(),
            "bruto_placa": forms.NumberInput(attrs={"step": "0.01", "min": 0}),
            "neto_placa": forms.NumberInput(attrs={"step": "0.01", "min": 0}),
            "trosak_poslodavca": forms.NumberInput(attrs={"step": "0.01", "min": 0}),
            "redni_broj": forms.NumberInput(attrs={"min": 1, "max": 999}),
        }

    OSJETLJIVA_POLJA = ("datum_rodenja", "neto_placa", "bruto_placa", "trosak_poslodavca")

    def __init__(self, *args, osjetljivo=True, **kwargs):
        super().__init__(*args, **kwargs)
        if not osjetljivo:
            # bez ovlasti za place i datume rodenja ta polja se ne prikazuju i ne mijenjaju
            for f in self.OSJETLJIVA_POLJA:
                self.fields.pop(f, None)
        k = getattr(self.instance, "korisnik", None) if self.instance.pk else None
        if k is not None:
            self.fields["ime"].initial = k.first_name
            self.fields["prezime"].initial = k.last_name
            self.fields["racun_aktivan"].initial = k.is_active
        # redoslijed u obrascu
        self.order_fields([f for f in ["ime", "prezime", "redni_broj", "funkcija", "datum_rodenja", "datum_prijave",
                           "radno_vrijeme", "neto_placa", "bruto_placa", "trosak_poslodavca", "datum_odjave", "napomena",
                           "racun_aktivan"]
                           if f in self.fields])

    def clean(self):
        d = super().clean()
        rod, prij, odj, pl = (d.get(k) for k in ("datum_rodenja", "datum_prijave", "datum_odjave", "bruto_placa"))
        for polje in ("neto_placa", "bruto_placa", "trosak_poslodavca"):
            if d.get(polje) is not None and d[polje] < 0:
                self.add_error(polje, "Iznos ne može biti negativan.")
        neto, tr = d.get("neto_placa"), d.get("trosak_poslodavca")
        if neto is not None and pl is not None and neto > pl:
            self.add_error("neto_placa", "Neto plaća ne može biti veća od bruto plaće.")
        if tr is not None and pl is not None and tr < pl:
            self.add_error("trosak_poslodavca", "Trošak poslodavca ne može biti manji od bruto plaće.")
        if rod and prij and (prij.year - rod.year) < 15:
            self.add_error("datum_rodenja", "Provjerite datum rođenja – radnik mora imati barem 15 godina.")
        if prij and odj and odj < prij:
            self.add_error("datum_odjave", "Datum odjave ne može biti prije datuma prijave.")
        return d

    def spremi(self, korisnik):
        """Sprema radnika uz zadani korisnički račun i ažurira ime, prezime i status računa."""
        korisnik.first_name = self.cleaned_data["ime"].strip()
        korisnik.last_name = self.cleaned_data["prezime"].strip()
        korisnik.is_active = self.cleaned_data.get("racun_aktivan", False)
        korisnik.is_staff = False
        korisnik.is_superuser = False
        korisnik.save()
        z = self.save(commit=False)
        z.korisnik = korisnik
        z.save()
        return z


class RacunZaposlenikaForm(UserCreationForm):
    """Korisničko ime i lozinka novog radnika."""

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username",)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Korisničko ime"
        self.fields["username"].help_text = "npr. ime.prezime – slova, brojke i @ . + - _"
        self.fields["password1"].label = "Lozinka"
        self.fields["password1"].help_text = "Najmanje 8 znakova."
        self.fields["password2"].label = "Ponovite lozinku"
        self.fields["password2"].help_text = ""
        self.fields.pop("usable_password", None)


class OvlastiForm(forms.ModelForm):
    """Uloga korisnika i razina pristupa za svaki dio upravljanja (koristi se kod uloge „Prilagođeno”)."""

    class Meta:
        model = Ovlasti
        fields = ["uloga"] + [d for d, _, _ in Ovlasti.DIJELOVI]
        widgets = {"uloga": forms.RadioSelect,
                   **{d: forms.RadioSelect for d, _, _ in Ovlasti.DIJELOVI}}

    def redovi(self):
        """Za tablicu u predlosku: (naziv, opis, polje)."""
        return [(naziv, opis, self[dio]) for dio, naziv, opis in Ovlasti.DIJELOVI]

    def save(self, commit=True):
        o = super().save(commit=False)
        if o.uloga != Ovlasti.PRILAGODENO:
            # razine vrijede samo za "Prilagođeno"; kod drugih uloga se ne pamte
            for d, _, _ in Ovlasti.DIJELOVI:
                setattr(o, d, Ovlasti.NEMA)
        u = o.korisnik
        u.is_staff = o.uloga != Ovlasti.KORISNIK
        u.is_superuser = False  # glavnog administratora nije moguce dodijeliti kroz sucelje
        if commit:
            u.save(update_fields=["is_staff", "is_superuser"])
            o.save()
        return o


class OglasForm(forms.ModelForm):
    """Otvoreno radno mjesto u sekciji Karijera."""

    class Meta:
        model = OglasPosao
        fields = ["naziv", "opis", "oznake", "otvoren", "redoslijed", "naziv_en", "opis_en", "oznake_en"]
        labels = {"naziv": "Naziv radnog mjesta", "opis": "Kratki opis", "otvoren": "Oglas je otvoren (prikazuje se na stranici)",
                  "redoslijed": "Redoslijed na stranici", "naziv_en": "Naziv (engleski)", "opis_en": "Kratki opis (engleski)",
                  "oznake_en": "Oznake (engleski)"}
        help_texts = {"redoslijed": "Manji broj = prikazuje se prije.",
                      "opis": "Jedna do dvije rečenice, npr. što radnik radi i je li iskustvo uvjet."}
        widgets = {"opis": forms.Textarea(attrs={"rows": 3}), "opis_en": forms.Textarea(attrs={"rows": 3}),
                   "redoslijed": forms.NumberInput(attrs={"min": 0, "max": 99})}
