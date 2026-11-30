"""Polje za datum u obliku dan. mjesec. godina. (npr. 30. 11. 2026.) s kalendarom.

Preglednikov <input type="date"> prikazuje datum prema jeziku preglednika (npr. 11/30/2026),
pa se ovdje datum upisuje i prikazuje kao tekst, a gumb pokraj polja otvara kalendar preglednika.
"""
import datetime
import re

from django import forms
from django.utils.html import format_html

UZORAK = re.compile(r"^\s*(\d{1,2})\s*[.\-/]\s*(\d{1,2})\s*[.\-/]\s*(\d{4})\s*\.?\s*$")
ISO = re.compile(r"^\s*(\d{4})-(\d{1,2})-(\d{1,2})\s*$")


def u_tekst(d):
    """date -> '30. 11. 2026.'"""
    return f"{d.day}. {d.month}. {d.year}."


def procitaj(tekst):
    """'30. 11. 2026.', '30.11.2026', '30/11/2026' ili '2026-11-30' -> date; inace None."""
    if not tekst:
        return None
    m = UZORAK.match(tekst)
    if m:
        dan, mj, god = (int(x) for x in m.groups())
    else:
        m = ISO.match(tekst)
        if not m:
            return None
        god, mj, dan = (int(x) for x in m.groups())
    try:
        return datetime.date(god, mj, dan)
    except ValueError:
        return None


class DatumWidget(forms.TextInput):
    """Tekstualno polje dd. mm. gggg. + gumb koji otvara kalendar (skriveni input type=date)."""

    def __init__(self, attrs=None):
        osnovno = {"placeholder": "dd. mm. gggg.", "inputmode": "numeric", "autocomplete": "off",
                   "data-datum": "", "maxlength": "14"}
        osnovno.update(attrs or {})
        super().__init__(osnovno)

    def format_value(self, value):
        if isinstance(value, datetime.date):
            return u_tekst(value)
        if isinstance(value, str):
            d = procitaj(value)
            return u_tekst(d) if d else value
        return super().format_value(value)

    def value_from_datadict(self, data, files, name):
        tekst = data.get(name)
        d = procitaj(tekst)
        # pretvori u ISO oblik koji Djangovo polje za datum uvijek razumije; pogresan unos ostaje kakav jest
        return d.isoformat() if d else tekst

    def render(self, name, value, attrs=None, renderer=None):
        polje = super().render(name, value, attrs, renderer)
        oznaka = (attrs or {}).get("id", name)
        return format_html(
            '<span class="datum-polje">{}'
            '<button type="button" class="datum-gumb" data-datum-gumb aria-label="Odaberite datum u kalendaru" '
            'aria-controls="{}">'
            '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" '
            'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="5" width="18" height="16" '
            'rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/></svg></button>'
            '<input type="date" class="datum-kalendar" tabindex="-1" aria-hidden="true"></span>',
            polje, oznaka)
