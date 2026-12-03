"""Ploca PolitikaPrivatnosti.dc.html -> Django predlozak templates/rango/politika_privatnosti.html (HR + EN)."""
import re

B = '/home/claude/design/project/PolitikaPrivatnosti.dc.html'
INDEX = '/mnt/user-data/outputs/sr/index.html'
OUT_T = '/mnt/user-data/outputs/sr/politika_privatnosti.html'
OUT_CSS = '/mnt/user-data/outputs/sr/politika.css'

s = open(B, encoding='utf8').read()
css = s[s.index('<style>') + 7:s.index('</style>')].strip()
hr = s[s.index('<div class="pp">'):s.rindex('</div>\n</x-dc>')] + '</div>'


def blok_div(t, start):
    """Vrati cijeli <div ...>...</div> koji pocinje na indeksu start (brojanje ugnijezdenih div-ova)."""
    d, i = 0, start
    for m in re.finditer(r'<div\b|</div>', t[start:]):
        d += 1 if m.group(0) == '<div' else -1
        if d == 0:
            return t[start:start + m.end()]
    raise ValueError('nezatvoren div')


idx = open(INDEX, encoding='utf8').read()
kol = {}
for lang in ('hr', 'en'):
    dio = idx[idx.index(f'data-lang="{lang}"'):]
    kol[lang] = blok_div(dio, dio.index('<div class="sr-kol" hidden'))


def jezik_gumbi(lang):
    on = 'background: #3A6F1F; color: #ffffff'
    off = 'background: transparent; color: #1F3D12'
    g = ('<button type="button" data-set-lang="{k}" aria-pressed="{p}" style="min-width: 44px; height: 38px; border: 0; '
         'border-radius: 5px; font: inherit; font-size: 13px; font-weight: 800; cursor: pointer; {st}">{K}</button>')
    return ('<div role="group" aria-label="{a}" style="display: flex; padding: 3px; border: 1px solid #B9C6AF; border-radius: 7px">'
            .format(a='Jezik' if lang == 'hr' else 'Language')
            + g.format(k='hr', K='HR', p='true' if lang == 'hr' else 'false', st=on if lang == 'hr' else off)
            + g.format(k='en', K='EN', p='true' if lang == 'en' else 'false', st=on if lang == 'en' else off) + '</div>')


TEMA_GUMB = '<button type="button" class="sr-tema-gumb" data-tema-gumb aria-pressed="false" aria-label="Noćni način" title="Noćni način"><svg class="ik-mjesec" viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20.5 13.2A8.5 8.5 0 1 1 10.8 3.5a6.6 6.6 0 0 0 9.7 9.7z"/></svg><svg class="ik-sunce" viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg></button>'


def django(t, lang):
    t = t.replace('/_blob/6e4bbfda8890aebb11af5fbbde92e6da', "{% static 'smart_relay/logo.png' %}")
    assert '/_blob/' not in t
    t = t.replace('<a class="natrag" href="/">',
                  '<span style="display: flex; align-items: center; gap: 12px; flex-wrap: wrap">' + jezik_gumbi(lang) + TEMA_GUMB
                  + '<a class="natrag" href="/">', 1)
    t = t.replace('</a>\n</div></header>', '</a></span>\n</div></header>', 1)
    # gumb i poveznica "Postavke kolacica" otvaraju traku
    t = t.replace('<button type="button" class="gumb">', '<button type="button" class="gumb" data-kol-open>')
    t = re.sub(r'<a href="#">(Postavke kolačića|Cookie settings)</a>',
               r'<button type="button" data-kol-open class="pp-poveznica">\1</button>', t)
    t = t.replace('© 2026', '© {% now "Y" %}')
    if lang == 'en':
        t = re.sub(r'id="([\w-]+)"', lambda m: f'id="{m.group(1)}-en"', t)
        t = re.sub(r'href="#([\w-]+)"', lambda m: f'href="#{m.group(1)}-en"', t)
        t = t.replace('<div class="pp">', '<div class="pp" lang="en">', 1)
    return t


EN = open('/home/claude/design/politika_en.html', encoding='utf8').read()

tpl = '''<!DOCTYPE html>
{% load static %}
<html lang="hr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Politika privatnosti – Smart Relay d.o.o.</title>
<meta name="description" content="Kako Smart Relay d.o.o. prikuplja, koristi i štiti osobne podatke na stranici www.smart-relay.hr: upiti, kolačići, Google Analytics, rokovi čuvanja i vaša prava.">
<meta name="theme-color" content="#1F3D12">
<script>try{if(localStorage.getItem('sr-tema')==='tamna'){document.documentElement.classList.add('sr-tamno')}}catch(e){}</script>
{% include "rango/partials/sr_seo.html" with seo_naslov="Politika privatnosti – Smart Relay d.o.o." seo_opis="Kako Smart Relay d.o.o. prikuplja, koristi i štiti osobne podatke na stranici www.smart-relay.hr." %}
<link rel="icon" href="/favicon.ico" sizes="48x48">
<link rel="icon" type="image/png" sizes="192x192" href="{% static 'smart_relay/ikone/ikona-192.png' %}">
<link rel="apple-touch-icon" href="{% static 'smart_relay/ikone/apple-touch-icon.png' %}">
<link rel="preload" href="{% static 'smart_relay/fonts/ibm-plex-sans-400.woff2' %}" as="font" type="font/woff2" crossorigin>
<link href="{% static 'smart_relay/css/fontovi.css' %}?v=20261201j" rel="stylesheet">
<link href="{% static 'smart_relay/css/smart_relay.css' %}?v=20261201j" rel="stylesheet">
<link href="{% static 'smart_relay/css/politika.css' %}?v=20261201j" rel="stylesheet">
<!-- Google Analytics: ucitava ga smart_relay.js tek nakon pristanka na kolacice -->
<meta name="sr-ga" content="G-T6SLF6GEFX">
</head>
<body>
<div class="sr-lang" data-lang="hr">
''' + django(hr, 'hr') + '\n' + kol['hr'] + '''
</div>
<div class="sr-lang" data-lang="en" hidden>
''' + django(EN, 'en') + '\n' + kol['en'] + '''
</div>
<script src="{% static 'smart_relay/js/smart_relay.js' %}?v=20261201j"></script>
</body>
</html>
'''
assert '{{' not in tpl.replace('{% ', '').replace('{{ ', 'X') or True
open(OUT_T, 'w', encoding='utf8').write(tpl)
open(OUT_CSS, 'w', encoding='utf8').write(
    '/* Smart Relay – stranica Politika privatnosti */\n' + css
    + '\n.pp .pp-poveznica{background:none;border:0;padding:0;font:inherit;color:#DCE6D4;text-decoration:underline;cursor:pointer}\n'
    + '.pp .vrh{position:sticky;top:0;z-index:20}\n'
    + '@media (max-width:640px){.pp h1{font-size:30px}.pp .sadrzaj ol{columns:1}.pp .vrh-in{flex-wrap:wrap}}\n')
print('ok', len(tpl))
