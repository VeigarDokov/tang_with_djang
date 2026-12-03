"""Pretvara project/Elektroinstalacije.dc.html (platno) u Django predlozak templates/rango/elektroinstalacije.html.
Zaglavlje, traka, podnozje, prozori, nocni nacin i HR/EN isti su kao na pocetnoj (convert_django.py)."""
import re, sys
sys.path.insert(0, '/home/claude/design')
import trazilica
from blokovi import hr_granice, en_granice

V = '20261203a'
s = open('/home/claude/design/project/Elektroinstalacije.dc.html', encoding='utf8').read()
a, b = hr_granice(s); c, d = en_granice(s)
hr, en = s[a:b], s[c:d]

def conv(b, lang):
    sfx = '-en' if lang == 'en' else ''
    b = re.sub(r'<div class="sr-search".*?</ul></div>\n?', '', b, flags=re.S)
    b = b.replace('/_blob/6e4bbfda8890aebb11af5fbbde92e6da', "{% static 'smart_relay/logo.png' %}")
    b = b.replace('/_blob/73365ff69d0b673718370b45f9201ba3', "{% static 'smart_relay/bulb_yellow.png' %}")
    b = b.replace('/_blob/6718ad400c38184dcdd5bc13bb88e8f0', "{% static 'sufinancira_eu.png' %}")
    b = b.replace('/_blob/398d16a56f93b599f42d6fcbe377d674', "{% static 'hmb.png' %}")
    assert '/_blob/' not in b
    b = b.replace('onClick="{{ setHr }}"', 'data-set-lang="hr"').replace('onClick="{{ setEn }}"', 'data-set-lang="en"')
    b = b.replace(' {{ temaKlasa }}', '').replace('onClick="{{ toggleTema }}"', 'data-tema-gumb').replace('aria-pressed="{{ temaPritisnut }}"', 'aria-pressed="false"')
    b = b.replace('© 2026', '© {% now "Y" %}')
    b = b.replace('<a href="#" style="color: #A9BC9C">', '<a href="/rango/login/" style="color: #A9BC9C">')
    b = b.replace('<a href="#" class="sr-login"', '<a href="/prijava/" class="sr-login"')
    if lang == 'en':
        b = b.replace('<div style="font-family: \'IBM Plex Sans\', system-ui, sans-serif; color: #2A2E2B; font-size: 15px', '<div lang="en" style="font-family: \'IBM Plex Sans\', system-ui, sans-serif; color: #2A2E2B; font-size: 15px', 1)
        b = re.sub(r'id="([\w-]+)"', lambda m: f'id="{m.group(1)}-en"', b)
        b = re.sub(r'href="#([\w-]+)"', lambda m: f'href="#{m.group(1)}-en"', b)
        b = re.sub(r'url\(#([\w-]+)\)', lambda m: f'url(#{m.group(1)}-en)', b)
        b = re.sub(r'aria-labelledby="([\w-]+)"', lambda m: f'aria-labelledby="{m.group(1)}-en"', b)
    # poveznice izmedu stranica
    b = re.sub(r'href="Main\.dc\.html#([\w-]+)"', lambda m: f'href="/#{m.group(1)}{sfx}"', b)
    b = b.replace('href="Main.dc.html"', 'href="/"').replace('href="Elektroinstalacije.dc.html"', 'href="/elektroinstalacije/"')
    assert '.dc.html' not in b
    # prozori: web trgovina i kolacici (isto kao na pocetnoj)
    b = re.sub(r'<sc-if value="\{\{ (?:shopOpen|cookieOpen) \}\}"[^>]*>\n?', '', b)
    b = b.replace('<div class="sr-kol" role="dialog"', '<div class="sr-kol" hidden role="dialog"')
    b = b.replace('onClick="{{ openCookies }}"', 'data-kol-open').replace('onClick="{{ closeCookies }}"', 'data-kol')
    b = b.replace('\n</sc-if>', '').replace('</sc-if>', '')
    assert b.count('<div class="sr-wt" role="dialog"') == 1
    b = b.replace('<div class="sr-wt" role="dialog"', '<div class="sr-wt" hidden role="dialog"')
    b = b.replace('onClick="{{ openShop }}"', 'data-wt-open').replace('onClick="{{ closeShop }}"', 'data-wt-close')
    assert '{{' not in b and '<sc-if' not in b, re.findall(r'\{\{[^}]*\}\}', b)[:5]
    # traka s cijenama goriva i struje iz baze
    m = re.search(r'<div class="sr-ticker"', b); i = m.start(); j = b.index('</div>\n</div>\n</div>', i) + len('</div>\n</div>\n</div>')
    b = b[:i] + '{% include "rango/partials/sr_traka.html" with d=sr.' + lang + ' lang="' + lang + '" %}' + b[j:]
    # poveznice na Karijeru samo dok ima otvorenih oglasa
    uvjet = '{% if sr.' + lang + '.oglasi %}'
    b, n1 = re.subn(r'<a [^>]*class="sr-kar-nav"[^>]*>.*?</a>', lambda m: uvjet + m.group(0) + '{% endif %}', b)
    b, n2 = re.subn(r'<a href="/#karijera(?:-en)?" style="color: #DCE6D4; text-decoration: underline">[^<]*</a>', lambda m: uvjet + m.group(0) + '{% endif %}', b)
    assert n1 == 2 and n2 == 1, (n1, n2)
    b = trazilica.ubaci(b, lang)
    return b

OPIS = 'Elektroinstalacije jake i slabe struje za srednje i velike projekte u Splitsko-dalmatinskoj i Zagrebačkoj županiji: razvodni ormari, rasvjeta, uzemljenje, ispitivanja, KNX, solarne elektrane i videonadzor.'
NASLOV = 'Elektroinstalacije Split i Zagreb – Smart Relay d.o.o.'
tpl = '''<!DOCTYPE html>
{% load static %}
<html lang="hr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1">
<title>''' + NASLOV + '''</title>
<meta name="description" content="''' + OPIS + '''">
<meta name="theme-color" content="#1F3D12">
<script>try{if(localStorage.getItem('sr-tema')==='tamna'){document.documentElement.classList.add('sr-tamno')}}catch(e){}</script>
{% include "rango/partials/sr_seo.html" with seo_naslov="''' + NASLOV + '''" seo_opis="''' + OPIS + '''" seo_usluga=True %}
<link rel="icon" href="/favicon.ico" sizes="48x48">
<link rel="icon" type="image/png" sizes="192x192" href="{% static 'smart_relay/ikone/ikona-192.png' %}">
<link rel="apple-touch-icon" href="{% static 'smart_relay/ikone/apple-touch-icon.png' %}">
<link rel="preload" href="{% static 'smart_relay/fonts/ibm-plex-sans-400.woff2' %}" as="font" type="font/woff2" crossorigin>
<link href="{% static 'smart_relay/css/fontovi.css' %}?v=''' + V + '''" rel="stylesheet">
<link href="{% static 'smart_relay/css/smart_relay.css' %}?v=''' + V + '''" rel="stylesheet">
<!-- Google Analytics: ucitava ga smart_relay.js tek nakon pristanka na kolacice -->
<meta name="sr-ga" content="G-T6SLF6GEFX">
</head>
<body>
<div class="sr-lang" data-lang="hr">
''' + conv(hr, 'hr') + '''
</div>
<div class="sr-lang" data-lang="en" hidden>
''' + conv(en, 'en') + '''
</div>
<script src="{% static 'smart_relay/js/smart_relay.js' %}?v=''' + V + '''"></script>
</body>
</html>
'''
open('/mnt/user-data/outputs/sr/elektroinstalacije.html', 'w', encoding='utf8').write(tpl)
print('ok', len(tpl))
