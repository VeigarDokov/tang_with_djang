from django.contrib import admin

from .models import CijenaGoriva, CijenaStruje, Datoteka, FinancijskaGodina, Novost, Ovlasti, Zaposlenik
from .models import OglasPosao, PrijavaPosao


@admin.register(CijenaGoriva)
class CijenaGorivaAdmin(admin.ModelAdmin):
    list_display = ("vrsta", "cijena", "promjena", "datum", "izvor", "preuzeto")
    list_filter = ("vrsta",)
    date_hierarchy = "datum"


@admin.register(CijenaStruje)
class CijenaStrujeAdmin(admin.ModelAdmin):
    list_display = ("naziv", "jedinstvena_tarifa", "visa_tarifa", "niza_tarifa", "vrijedi_od", "vrijedi_do", "preuzeto")


@admin.register(FinancijskaGodina)
class FinancijskaGodinaAdmin(admin.ModelAdmin):
    list_display = ("godina", "prihodi", "rashodi", "prikaz_dobiti", "prikaz_marze", "napomena")
    ordering = ("-godina",)

    @admin.display(description="dobit prije poreza (€)")
    def prikaz_dobiti(self, obj):
        return obj.dobit

    @admin.display(description="marža")
    def prikaz_marze(self, obj):
        return "–" if obj.marza is None else f"{obj.marza:.1f} %"


@admin.register(Novost)
class NovostAdmin(admin.ModelAdmin):
    list_display = ("naslov", "kategorija", "datum", "objavljeno", "na_traci")
    list_filter = ("kategorija", "objavljeno")
    list_editable = ("objavljeno", "na_traci")
    search_fields = ("naslov", "sazetak")
    fieldsets = (
        (None, {"fields": ("naslov", "kategorija", "datum", "sazetak", "objavljeno", "na_traci")}),
        ("Istaknuti podaci (nije obavezno)", {"fields": (("podatak_1", "podatak_1_opis"), ("podatak_2", "podatak_2_opis"))}),
        ("Poveznica (nije obavezno)", {"fields": ("poveznica", "poveznica_naziv")}),
        ("Engleska verzija", {"classes": ("collapse",), "fields": ("naslov_en", "sazetak_en", "podatak_1_opis_en", "podatak_2_opis_en")}),
    )


@admin.register(Datoteka)
class DatotekaAdmin(admin.ModelAdmin):
    list_display = ("prikazni_naziv", "korisnik", "ime_datoteke", "velicina", "dodano")
    list_filter = ("korisnik",)
    search_fields = ("naziv", "ime_datoteke", "opis", "korisnik__username")
    readonly_fields = ("ime_datoteke", "velicina", "dodano")



@admin.register(Zaposlenik)
class ZaposlenikAdmin(admin.ModelAdmin):
    list_display = ("redni_broj", "ime_prezime", "funkcija", "radno_vrijeme", "datum_prijave", "datum_odjave")
    list_filter = ("radno_vrijeme",)
    search_fields = ("korisnik__first_name", "korisnik__last_name", "korisnik__username", "funkcija")


@admin.register(Ovlasti)
class OvlastiAdmin(admin.ModelAdmin):
    list_display = ("korisnik", "uloga", "upiti", "korisnici", "zaposleni", "zaposleni_osjetljivo", "financije",
                    "novosti", "cijene", "azurirano")
    list_filter = ("uloga",)


admin.site.site_header = "Smart Relay d.o.o. – administracija"
admin.site.site_title = "Smart Relay admin"
admin.site.index_title = "Upravljanje sadržajem"



@admin.register(OglasPosao)
class OglasPosaoAdmin(admin.ModelAdmin):
    list_display = ("naziv", "otvoren", "redoslijed", "dodano")
    list_editable = ("otvoren", "redoslijed")


@admin.register(PrijavaPosao)
class PrijavaPosaoAdmin(admin.ModelAdmin):
    list_display = ("ime", "telefon", "mjesto", "zaprimljeno")
    search_fields = ("ime", "telefon", "email", "mjesto", "poruka")
    readonly_fields = ("zaprimljeno",)


from .models import Posjetitelj, PregledStranice  # noqa: E402


@admin.register(Posjetitelj)
class PosjetiteljAdmin(admin.ModelAdmin):
    list_display = ("datum", "sat", "grad", "drzava", "izvor", "uredaj", "preglednik")
    list_filter = ("datum", "uredaj", "preglednik")
    exclude = ("otisak",)


@admin.register(PregledStranice)
class PregledStraniceAdmin(admin.ModelAdmin):
    list_display = ("datum", "stranica", "broj")
