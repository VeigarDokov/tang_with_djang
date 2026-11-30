"""Upiti poslani kontakt obrascem na pocetnoj stranici."""
import datetime

from django.db import models
from django.utils import timezone

# koliko dugo se cuvaju upiti s obrasca (navedeno u politici privatnosti i uz obrazac)
CUVANJE_UPITA_DANA = 2 * 365


class ContactMessage(models.Model):
    """Jedan upit s web stranice."""
    name = models.CharField("ime i prezime", max_length=40)
    email = models.EmailField("e-pošta")
    subject = models.CharField("tvrtka / predmet", max_length=100)
    message = models.TextField("poruka")
    datetime_submitted = models.DateTimeField("zaprimljeno", auto_now_add=True)

    class Meta:
        verbose_name = "upit s web stranice"
        verbose_name_plural = "upiti s web stranice"
        ordering = ["-datetime_submitted", "-id"]

    def __str__(self):
        return f"{self.name} – {self.subject}"

    @classmethod
    def obrisi_stare(cls, dana=CUVANJE_UPITA_DANA):
        """Obrisi upite starije od roka cuvanja. Vraca broj obrisanih."""
        granica = timezone.now() - datetime.timedelta(days=dana)
        return cls.objects.filter(datetime_submitted__lt=granica).delete()[0]


class PostavkeObrasca(models.Model):
    """Prekidac (kill switch) za kontakt obrazac – jedan redak (pk=1), mijenja se u /upravljanje/."""
    ukljucen = models.BooleanField("obrazac je uključen", default=True)
    promijenio = models.CharField("zadnju promjenu napravio", max_length=150, blank=True)
    promijenjeno = models.DateTimeField("zadnja promjena", null=True, blank=True)
    upozorenje_poslano = models.DateField("upozorenje o dnevnom limitu poslano", null=True, blank=True)

    class Meta:
        verbose_name = "postavke kontakt obrasca"
        verbose_name_plural = "postavke kontakt obrasca"

    def __str__(self):
        return "Kontakt obrazac: " + ("uključen" if self.ukljucen else "isključen")

    @classmethod
    def trenutne(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class PokusajSlanja(models.Model):
    """Biljeska o slanju obrasca za ogranicenje broja upita. IP adresa se ne sprema – samo njezin sazetak,
    a zapisi se brisu nakon 2 dana."""
    PRIHVACEN, ODBIJEN, BOT = "prihvacen", "odbijen", "bot"
    ISHOD = [(PRIHVACEN, "prihvaćen"), (ODBIJEN, "odbijen (ograničenje)"), (BOT, "odbačen (automatsko slanje)")]

    ip_sazetak = models.CharField("sažetak IP adrese", max_length=64, db_index=True)
    vrijeme = models.DateTimeField("vrijeme", auto_now_add=True, db_index=True)
    ishod = models.CharField("ishod", max_length=10, choices=ISHOD, default=PRIHVACEN)
    razlog = models.CharField("razlog", max_length=40, blank=True)

    class Meta:
        verbose_name = "pokušaj slanja obrasca"
        verbose_name_plural = "pokušaji slanja obrasca"
        ordering = ["-vrijeme"]
