"""Gradi Elektroinstalacije.dc.html iz Main.dc.html: isto zaglavlje, traka, podnozje, prozori,
nocni nacin i HR/EN; mijenja se samo sadrzaj izmedu zaglavlja i podnozja."""
import re, sys
sys.path.insert(0, '/home/claude/design')
from blokovi import hr_granice, en_granice
from trans import T
from elektro_tekst import T_EL, USLUGE, PITANJA

T2 = dict(T); T2.update(T_EL)
P = '/home/claude/design/project/'
s = open(P + 'Main.dc.html', encoding='utf8').read()

def kartice(lang):
    tr = (lambda x: x) if lang == 'hr' else (lambda x: T2[x])
    out = []
    for naslov, opis, ik in USLUGE:
        out.append('<div class="sr-card" style="background: #ffffff; border-radius: 12px; padding: 28px 26px; display: flex; flex-direction: column; gap: 12px">\n'
                   '<div style="width: 52px; height: 52px; border-radius: 50%; background: #3A6F1F; display: flex; align-items: center; justify-content: center">'
                   '<svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="#ffffff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + ik + '</svg></div>\n'
                   f'<h3 style="margin: 0; font-size: 16px; color: #1F3D12">{tr(naslov)}</h3>\n'
                   f'<p style="margin: 0; color: #4A5A42; font-size: 14px">{tr(opis)}</p>\n</div>')
    return '\n\n'.join(out)

def pitanja(lang):
    tr = (lambda x: x) if lang == 'hr' else (lambda x: T2[x])
    return '\n'.join(
        '<details class="sr-faq" style="background: #F4F7F1; border-radius: 12px; padding: 0 22px">'
        '<summary style="display: flex; justify-content: space-between; align-items: center; gap: 16px; min-height: 60px; font-weight: 700; color: #1F3D12">'
        f'{tr(q)}<span class="sr-faq-plus" aria-hidden="true" style="flex: none; font-size: 22px; color: #3A6F1F">+</span></summary>'
        f'<p style="margin: 0 0 20px; color: #4A5A42">{tr(a)}</p></details>' for q, a in PITANJA)

def prevedi(b):
    def tr(m):
        t = m.group(2).strip()
        return m.group(1) + m.group(2).replace(t, T2[t]) + m.group(3) if t in T2 else m.group(0)
    b = re.sub(r'(>)([^<>]+)(<)', tr, b)
    b = re.sub(r'((?:alt|placeholder|aria-label)=)"([^"]+)"', lambda m: m.group(1) + '"' + T2.get(m.group(2), m.group(2)) + '"', b)
    return b

tijelo = open('/home/claude/design/elektro/tijelo_hr.html', encoding='utf8').read()

def zamijeni(blok, lang):
    i = blok.index('<section style="background: #1F3D12; color: #ffffff; overflow: hidden">')
    f = blok.index('<footer')
    t = tijelo.replace('@@KARTICE@@', kartice(lang)).replace('@@PITANJA@@', pitanja(lang))
    if lang == 'en':
        t = prevedi(t)
    blok = blok[:i] + t + blok[f:]
    # prozor za prijavu na posao postoji samo na pocetnoj
    k = blok.index('<sc-if value="{{ prijavaOpen }}"'); k2 = blok.index('</sc-if>', k) + len('</sc-if>')
    blok = blok[:k] + blok[k2:].lstrip('\n')
    # izbornik: Elektroinstalacije je ova stranica, ostale poveznice vode na sekcije pocetne
    pre_end = blok.index('<section class="sr-el-hero"')
    zag = blok[:pre_end]
    zag = zag.replace('href="#elektro"', 'href="Elektroinstalacije.dc.html" aria-current="page"')
    zag = re.sub(r'href="#([\w-]+)"', r'href="Main.dc.html#\1"', zag)
    zag = zag.replace('href="#"', 'href="Main.dc.html"')
    ost = blok[pre_end:]
    fi = ost.index('<footer')
    pod = re.sub(r'href="#(karijera|kontakt)"', r'href="Main.dc.html#\1"', ost[fi:])
    return zag + ost[:fi] + pod

a, b = hr_granice(s); c, d = en_granice(s)
novi = s[:a] + zamijeni(s[a:b], 'hr') + s[b:c] + zamijeni(s[c:d], 'en') + s[d:]
novi = novi.replace('<title>Smart Relay – početna</title>', '<title>Elektroinstalacije – Smart Relay d.o.o.</title>', 1)
# stilovi samo za ovu stranicu (cesta pitanja)
CSS = ('\n/* Podstranica Elektroinstalacije: cesta pitanja */\n'
       '.sr-faq summary{list-style:none;cursor:pointer}.sr-faq summary::-webkit-details-marker{display:none}\n'
       '.sr-faq .sr-faq-plus{transition:transform .2s}.sr-faq[open] .sr-faq-plus{transform:rotate(45deg)}\n'
       '.sr-tamno .sr-faq summary,.sr-tamno .sr-faq .sr-faq-plus{color:#C2E0A8 !important}\n')
k = novi.index('</style>'); novi = novi[:k] + CSS + novi[k:]
# provjera: nista hrvatsko ne smije ostati u EN dijelu nove stranice
c2, d2 = en_granice(novi)
en = novi[c2:d2]
e0 = en.index('<section class="sr-el-hero"'); e1 = en.index('<footer')
body = re.sub(r'<svg.*?</svg>', '', en[e0:e1], flags=re.S)
ost = [t.strip() for t in re.findall(r'>([^<>]+)<', body) if t.strip() and re.search(r'[čćšđžČĆŠĐŽ]|\b(i|je|za|na|od|s|te)\b', t)]
assert not ost, ost
open(P + 'Elektroinstalacije.dc.html', 'w', encoding='utf8').write(novi)
open('/home/claude/design/elektro/css_dodatak.css', 'w', encoding='utf8').write(CSS)
print('ok', len(novi))
