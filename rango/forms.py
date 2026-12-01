"""Kontakt obrazac pocetne stranice."""
import re

from django import forms

from rango.models import ContactMessage


class ContactForm(forms.ModelForm):
    """Kontakt obrazac (B2B / B2G).

    Dodatna polja (tvrtka, OIB, telefon, vrsta radova) ne traze promjenu
    baze: spremaju se u postojeca polja 'subject' i 'message'.
    """
    company = forms.CharField(max_length=100)
    oib = forms.CharField(max_length=20, required=False)
    phone = forms.CharField(max_length=40, required=False)
    work_type = forms.CharField(max_length=100, required=False)

    class Meta:
        """Connect with  ContactMessage model"""
        model = ContactMessage
        fields = ['name', 'email', 'message']

    NAJVISE_ZNAKOVA = 3000
    NAJVISE_POVEZNICA = 3

    def clean_message(self):
        poruka = self.cleaned_data["message"]
        if len(poruka) > self.NAJVISE_ZNAKOVA:
            raise forms.ValidationError(f"Poruka može imati najviše {self.NAJVISE_ZNAKOVA} znakova.")
        if len(re.findall(r"https?://|www\.", poruka, re.I)) > self.NAJVISE_POVEZNICA:
            raise forms.ValidationError("Poruka sadrži previše poveznica.")
        return poruka

    def save(self, commit=True):
        obj = super().save(commit=False)
        d = self.cleaned_data
        subject = d['company']
        if d.get('oib'):
            subject += ' (OIB ' + d['oib'] + ')'
        if d.get('work_type'):
            subject += ' - ' + d['work_type']
        obj.subject = subject[:100]
        if d.get('phone'):
            obj.message = 'Telefon: ' + d['phone'] + '\n\n' + obj.message
        if commit:
            obj.save()
        return obj


class PrijavaPosaoForm(forms.ModelForm):
    """Prijava za posao iz sekcije Karijera (skocni prozor na pocetnoj stranici)."""
    oglas = forms.ModelChoiceField(queryset=None, required=False)

    class Meta:
        from sadrzaj.models import PrijavaPosao
        model = PrijavaPosao
        fields = ["ime", "telefon", "email", "oglas", "poruka"]

    NAJVISE_ZNAKOVA = 1500
    NAJVISE_POVEZNICA = 2

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from sadrzaj.models import OglasPosao
        self.fields["oglas"].queryset = OglasPosao.objects.filter(otvoren=True)

    def clean_telefon(self):
        t = self.cleaned_data["telefon"].strip()
        if len(re.sub(r"\D", "", t)) < 6:
            raise forms.ValidationError("Upišite ispravan broj telefona.")
        return t

    def clean_poruka(self):
        p = self.cleaned_data.get("poruka", "")
        if len(p) > self.NAJVISE_ZNAKOVA:
            raise forms.ValidationError(f"Tekst može imati najviše {self.NAJVISE_ZNAKOVA} znakova.")
        if len(re.findall(r"https?://|www\.", p, re.I)) > self.NAJVISE_POVEZNICA:
            raise forms.ValidationError("Tekst sadrži previše poveznica.")
        return p

    def save(self, commit=True):
        obj = super().save(commit=False)
        obj.mjesto = obj.oglas.naziv if obj.oglas else obj.OTVORENA
        if commit:
            obj.save()
        return obj
