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
