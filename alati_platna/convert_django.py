import re
import trazilica
s=open('/home/claude/design/project/Main.dc.html',encoding='utf8').read()
css=s[s.index('<style>')+7:s.index('</style>')].strip()
import sys; sys.path.insert(0,'/home/claude/design'); from blokovi import hr_granice, en_granice
_a,_b=hr_granice(s); hr=s[_a:_b]
_c,_d=en_granice(s); en=s[_c:_d]

def _izrezi(b, start_pat, kraj):
    m=re.search(start_pat,b)
    assert m, start_pat
    i=m.start(); j=b.index(kraj,i)+len(kraj)
    return b[:i], b[j:]

def dinamicno(b, lang):
    inc=lambda ime: '{% include "rango/partials/'+ime+'.html" with d=sr.'+lang+' lang="'+lang+'" %}'
    a,z=_izrezi(b, r'<div class="sr-ticker"', '</div>\n</div>\n</div>')
    b=a+inc('sr_traka')+z
    a,z=_izrezi(b, r'<section id="financije(-en)?"', '</section>')
    b=a+inc('sr_financije')+z
    a,z=_izrezi(b, r'<section id="novosti(-en)?"', '</section>')
    b=a+inc('sr_novosti')+z
    # broj zaposlenih je u Financijama (partial sr_financije), u uvodu ostaje samo 'Tim od ...'
    tim={'hr':('Tim od 14 zaposlenih','Tim od {{ sr.hr.zaposleni.tim }}'),'en':('Our team of 14 employees','Our team of {{ sr.en.zaposleni.tim }}')}[lang]
    assert b.count(tim[0])==1, tim[0]
    b=b.replace(tim[0],tim[1])
    return b

def conv(b,lang):
    # Karijera: sekcija i skocni obrazac dolaze iz baze (partiali sr_karijera i sr_prijava)
    a_,z_=_izrezi(b, r'<section id="karijera"', '</section>'); b=a_+'@@KARIJERA@@'+z_
    k=b.index('<sc-if value="{{ prijavaOpen }}"'); k2=b.index('</sc-if>',k)+len('</sc-if>'); b=b[:k]+'@@PRIJAVA@@'+b[k2:]
    # trazilica iz dizajna se zamjenjuje Django verzijom (ispravni id-jevi po jeziku)
    b=re.sub(r'<div class="sr-search".*?</ul></div>\n?','',b,flags=re.S)
    b=b.replace('/_blob/6e4bbfda8890aebb11af5fbbde92e6da',"{% static 'smart_relay/logo.png' %}")
    b=b.replace('/_blob/73365ff69d0b673718370b45f9201ba3',"{% static 'smart_relay/bulb_yellow.png' %}")
    b=b.replace('/_blob/6718ad400c38184dcdd5bc13bb88e8f0',"{% static 'sufinancira_eu.png' %}")
    b=b.replace('/_blob/398d16a56f93b599f42d6fcbe377d674',"{% static 'hmb.png' %}")
    assert '/_blob/' not in b
    b=b.replace('onClick="{{ setHr }}"','data-set-lang="hr"').replace('onClick="{{ setEn }}"','data-set-lang="en"')
    # nocni nacin: klasu sr-tamno na <html> postavlja skripta (zapamceni izbor), gumb radi preko data-tema-gumb
    b=b.replace(' {{ temaKlasa }}','').replace('onClick="{{ toggleTema }}"','data-tema-gumb').replace('aria-pressed="{{ temaPritisnut }}"','aria-pressed="false"')
    b=b.replace('<a href="#" style="display: flex; align-items: center; gap: 14px">','<a href="/" style="display: flex; align-items: center; gap: 14px">')
    b=b.replace('© 2026','© {% now "Y" %}')
    b=b.replace('<a href="#" style="color: #A9BC9C">','<a href="/rango/login/" style="color: #A9BC9C">')
    b=b.replace('<a href="#" class="sr-login"','<a href="/prijava/" class="sr-login"')
    # podstranica Elektroinstalacije (gumb Saznajte vise u sekciji)
    b=b.replace('href="Elektroinstalacije.dc.html"','href="/elektroinstalacije/"')
    assert '.dc.html' not in b
    if lang=='en':
        b=b.replace('<div style="font-family: \'IBM Plex Sans\', system-ui, sans-serif; color: #2A2E2B; font-size: 15px','<div lang="en" style="font-family: \'IBM Plex Sans\', system-ui, sans-serif; color: #2A2E2B; font-size: 15px',1)
        b=re.sub(r'id="([\w-]+)"',lambda m:f'id="{m.group(1)}-en"',b)
        b=re.sub(r'href="#([\w-]+)"',lambda m:f'href="#{m.group(1)}-en"',b)
        b=re.sub(r'url\(#([\w-]+)\)',lambda m:f'url(#{m.group(1)}-en)',b)
        b=re.sub(r'aria-labelledby="([\w-]+)"',lambda m:f'aria-labelledby="{m.group(1)}-en"',b)
    names=['company','oib','name','email','phone','work_type']; i=[0]
    def inp(m):
        n=names[i[0]]; i[0]+=1
        req=' required' if n in ('company','name','email') else ''
        return m.group(0).replace('<input ',f'<input name="{n}"{req} ',1)
    b=re.sub(r'<input [^>]*>',inp,b); assert i[0]==6
    b=b.replace('<textarea rows="5"','<textarea name="message" required rows="5"')
    b=re.sub(r'<form ([^>]*)>',lambda m:'<form method="post" action="#kontakt'+('-en' if lang=='en' else '')+'" '+m.group(1)+'>\n{% csrf_token %}\n{% if form.errors %}<div style="grid-column: 1 / -1; background: #FDECEA; color: #8A1C12; border-radius: 6px; padding: 12px 14px; font-size: 14px">'+('Molimo provjerite unesene podatke.' if lang=='hr' else 'Please check the details you entered.')+'</div>{% endif %}{% if poslano %}<div role="status" style="grid-column: 1 / -1; background: #E5F3DC; color: #1F3D12; border: 1px solid #B5D69B; border-radius: 6px; padding: 12px 14px; font-size: 14px; font-weight: 700">'+('Hvala! Vaš upit je zaprimljen, odgovorit ćemo u najkraćem mogućem roku.' if lang=='hr' else 'Thank you! Your enquiry has been received and we will reply as soon as possible.')+'</div>{% endif %}',b)
    b=b.replace('<button type="button" class="sr-btn" style="grid-column','<button type="submit" class="sr-btn"{% if obrazac_iskljucen %} disabled{% endif %} style="grid-column')
    # zastita od spama (rango/zastita.py): vrijeme otvaranja, skriveno polje-zamka, poruke o odbijanju i iskljucenom obrascu
    isk=('Obrazac je privremeno isključen. Upit nam pošaljite e-poštom na <a href="mailto:office@smart-relay.hr">office@smart-relay.hr</a>.' if lang=='hr'
         else 'The form is temporarily disabled. Please send your enquiry by e-mail to <a href="mailto:office@smart-relay.hr">office@smart-relay.hr</a>.')
    zamka='Ne ispunjavajte ovo polje' if lang=='hr' else 'Leave this field empty'
    b=b.replace('{% csrf_token %}\n','{% csrf_token %}\n<input type="hidden" name="t" value="{{ obrazac_token }}"><div class="sr-zamka" aria-hidden="true"><label>'+zamka+'<input type="text" name="web_adresa" tabindex="-1" autocomplete="off" value=""></label></div>\n'
        '{% if obrazac_iskljucen %}<div role="status" style="grid-column: 1 / -1; background: #FFF4CC; color: #5C4600; border: 1px solid #F1D98A; border-radius: 6px; padding: 12px 14px; font-size: 14px; font-weight: 600">'+isk+'</div>{% endif %}'
        '{% if odbijeno %}<div role="alert" style="grid-column: 1 / -1; background: #FDECEA; color: #8A1C12; border-radius: 6px; padding: 12px 14px; font-size: 14px">{{ odbijeno.'+lang+' }}</div>{% endif %}\n',1)
    b=b.replace('<textarea name="message" required rows="5"','<textarea name="message" required maxlength="3000" rows="5"')
    # Web trgovina: prozor iz dizajna (sc-if) postaje skriveni dijalog kojim upravlja smart_relay.js
    b=re.sub(r'<sc-if value="\{\{ (?:shopOpen|cookieOpen) \}\}"[^>]*>\n?','',b)
    # traka za kolacice: skrivena dok skripta ne utvrdi da posjetitelj jos nije odabrao
    if '<div class="sr-kol" role="dialog"' in b:
        b=b.replace('<div class="sr-kol" role="dialog"','<div class="sr-kol" hidden role="dialog"')
    b=b.replace('onClick="{{ openCookies }}"','data-kol-open').replace('onClick="{{ closeCookies }}"','data-kol')
    b=b.replace('\n</sc-if>','').replace('</sc-if>','')
    assert b.count('<div class="sr-wt" role="dialog"')==1
    b=b.replace('<div class="sr-wt" role="dialog"','<div class="sr-wt" hidden role="dialog"')
    b=b.replace('onClick="{{ openShop }}"','data-wt-open').replace('onClick="{{ closeShop }}"','data-wt-close')
    assert '{{' not in b.replace('{{ obrazac_token }}','').replace('{{ odbijeno.hr }}','').replace('{{ odbijeno.en }}','') and '<sc-if' not in b
    b=dinamicno(b,lang)
    inc_k='{% include "rango/partials/sr_karijera.html" with d=sr.'+lang+' lang="'+lang+'" %}'
    inc_p='{% include "rango/partials/sr_prijava.html" with d=sr.'+lang+' lang="'+lang+'" %}'
    assert b.count('@@KARIJERA@@')==1 and b.count('@@PRIJAVA@@')==1
    b=b.replace('@@KARIJERA@@',inc_k).replace('@@PRIJAVA@@',inc_p)
    # poveznice na Karijeru samo dok ima otvorenih oglasa
    uvjet='{% if sr.'+lang+'.oglasi %}'
    b,n1=re.subn(r'<a [^>]*class="sr-kar-nav"[^>]*>.*?</a>',lambda m:uvjet+m.group(0)+'{% endif %}',b)
    b,n2=re.subn(r'<a href="#karijera(?:-en)?" style="color: #DCE6D4; text-decoration: underline">[^<]*</a>',lambda m:uvjet+m.group(0)+'{% endif %}',b)
    assert n1==2 and n2==1, (n1,n2)
    b=trazilica.ubaci(b,lang)
    return b
tpl='''<!DOCTYPE html>
{% load static %}
<html lang="hr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1">
<title>Smart Relay – građenje zgrada i elektroinstalacije, Sinj</title>
<meta name="description" content="Smart Relay d.o.o. iz Sinja: elektroinstalacije jake i slabe struje, razvodni ormari, rasvjeta, KNX, solarne elektrane i videonadzor te građenje stambenih i nestambenih zgrada za tvrtke i javni sektor diljem Hrvatske.">
<meta name="theme-color" content="#1F3D12">
<script>try{if(localStorage.getItem('sr-tema')==='tamna'){document.documentElement.classList.add('sr-tamno')}}catch(e){}</script>
{% include "rango/partials/sr_seo.html" with seo_naslov="Smart Relay – građenje zgrada i elektroinstalacije, Sinj" seo_opis="Elektroinstalacije jake i slabe struje, razvodni ormari, rasvjeta, KNX, solarne elektrane i videonadzor te građenje zgrada za tvrtke i javni sektor diljem Hrvatske." seo_tvrtka=True %}
<link rel="icon" href="/favicon.ico" sizes="48x48">
<link rel="icon" type="image/png" sizes="192x192" href="{% static 'smart_relay/ikone/ikona-192.png' %}">
<link rel="apple-touch-icon" href="{% static 'smart_relay/ikone/apple-touch-icon.png' %}">
<!-- IBM Plex Sans je na vlastitom posluzitelju (static/smart_relay/fonts), bez poziva prema Googleu -->
<link rel="preload" href="{% static 'smart_relay/fonts/ibm-plex-sans-400.woff2' %}" as="font" type="font/woff2" crossorigin>
<link href="{% static 'smart_relay/css/fontovi.css' %}?v=20261203a" rel="stylesheet">
<link href="{% static 'smart_relay/css/smart_relay.css' %}?v=20261203a" rel="stylesheet">
<!-- Google Analytics: ucitava ga smart_relay.js tek nakon pristanka na kolacice -->
<meta name="sr-ga" content="G-T6SLF6GEFX">
</head>
<body>
<div class="sr-lang" data-lang="hr">
'''+conv(hr,'hr')+'''
</div>
<div class="sr-lang" data-lang="en" hidden>
'''+conv(en,'en')+'''
</div>
<script src="{% static 'smart_relay/js/smart_relay.js' %}?v=20261203a"></script>
</body>
</html>
'''
open('/mnt/user-data/outputs/sr/index.html','w',encoding='utf8').write(tpl)
css_out='/* Smart Relay – novi izgled (2026) */\n'+css.replace('input,textarea{font:inherit;font-size:16px}','input,textarea{font:inherit;font-size:16px;box-sizing:border-box}')+'\n[hidden]{display:none !important}\n'
open('/mnt/user-data/outputs/sr/smart_relay.css','w',encoding='utf8').write(css_out)
print('ok',len(tpl))
