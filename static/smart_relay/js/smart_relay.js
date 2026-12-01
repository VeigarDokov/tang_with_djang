// Smart Relay – odabir jezika HR / EN i skok na dijelove stranice
(function () {
  var KEY = 'sr-lang';
  function setLang(lang) {
    document.querySelectorAll('.sr-lang').forEach(function (el) {
      el.hidden = el.getAttribute('data-lang') !== lang;
    });
    document.documentElement.lang = lang;
    document.querySelectorAll('[data-set-lang]').forEach(function (btn) {
      var on = btn.getAttribute('data-set-lang') === lang;
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
      btn.style.background = on ? '#3A6F1F' : 'transparent';
      btn.style.color = on ? '#ffffff' : '#1F3D12';
    });
    try { localStorage.setItem(KEY, lang); } catch (e) {}
    ograniciNovosti();
  }

  // Novosti: visina popisa tocno do kraja trece kartice, starije se dosezu pomicanjem
  function ograniciNovosti() {
    document.querySelectorAll('.sr-novosti-lista.sr-vise').forEach(function (lista) {
      if (lista.offsetParent === null) { return; } // skrivena jezicna verzija
      var n = parseInt(lista.getAttribute('data-vidljivo'), 10) || 3;
      var kartica = lista.querySelectorAll(':scope > article:not(.sr-klon)')[n - 1];
      if (!kartica) { return; }
      lista.style.maxHeight = (kartica.offsetTop + kartica.offsetHeight + 6) + 'px';
    });
  }

  // Skok na dio stranice tocno ispod zalijepljenog zaglavlja
  function scrollToSection(id) {
    var target = document.getElementById(id);
    if (!target) { return false; }
    var header = document.querySelector('.sr-lang:not([hidden]) header');
    // zaglavlje (i na mobitelu gornja traka iznad njega) ostaje na vrhu: odmak = visina + njegov 'top'
    var offset = (header ? header.getBoundingClientRect().height + (parseFloat(getComputedStyle(header).top) || 0) : 0) + 8;
    var top = target.getBoundingClientRect().top + window.pageYOffset - offset;
    var smooth = !window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    window.scrollTo({ top: Math.max(top, 0), behavior: smooth ? 'smooth' : 'auto' });
    if (history.replaceState) { history.replaceState(null, '', '#' + id); }
    return true;
  }

  document.addEventListener('click', function (e) {
    var btn = e.target.closest('[data-set-lang]');
    if (btn) { setLang(btn.getAttribute('data-set-lang')); return; }
    var link = e.target.closest('a[href^="#"]');
    if (!link) { return; }
    var details = link.closest('.sr-mnav');
    if (details) { details.open = false; }
    var id = link.getAttribute('href').slice(1);
    if (id && scrollToSection(id)) { e.preventDefault(); }
  });

  var saved = null;
  try { saved = localStorage.getItem(KEY); } catch (e) {}
  if (saved === 'en' || saved === 'hr') { setLang(saved); }

  // Ako se stranica otvori s #oznakom u adresi, poravnaj nakon ucitavanja
  window.addEventListener('resize', ograniciNovosti);
  window.addEventListener('load', function () {
    ograniciNovosti();
    if (location.hash.length > 1) { scrollToSection(location.hash.slice(1)); }
  });

  // ---------- Trazilica u zaglavlju: pretrazuje sadrzaj stranice na odabranom jeziku ----------
  var POR = {
    hr: { nema: 'Nema rezultata za „{q}”. Pokušajte drugu riječ.', ostalo: 'Smart Relay',
          vrh: 'Kontakt podaci', dno: 'Podnožje stranice' },
    en: { nema: 'No results for “{q}”. Try another word.', ostalo: 'Smart Relay',
          vrh: 'Contact details', dno: 'Footer' }
  };

  function normaliziraj(s) {
    return (s || '').toLowerCase().replace(/đ/g, 'd').normalize('NFD').replace(/[\u0300-\u036f]/g, '');
  }

  // Korijen rijeci: odbaci uobicajene padezne nastavke (opcina -> opcin, pa nalazi i "Opcinom")
  function korijen(r) {
    return r.length >= 5 ? r.replace(/(ama|ima|om|em|og|oj|a|e|i|o|u)$/, '') : r;
  }

  function rijeciUpita(upit) {
    return normaliziraj(upit).split(/\s+/).filter(function (r) { return r.length > 0; }).map(korijen);
  }

  function cistiTekst(el) {
    return (el.textContent || '').replace(/\s+/g, ' ').trim();
  }

  // Popis blokova teksta na stranici (naslovi, odlomci, stavke, adresa, radno vrijeme…)
  var PRESKOCI = 'header, .sr-top-mob, svg, form, script, style, button, .sr-wt, .sr-pp, .sr-kol, .sr-btn, .sr-ghost, a[href^="#"], .sr-search, .sr-ticker, [aria-hidden="true"]';
  var BLOK = 'h1, h2, h3, h4, p, li, dt, dd, address, td, th, figcaption';

  function nazivDijela(el, lang) {
    var sek = el.closest('section');
    var h2 = sek && sek.querySelector('h2');
    if (h2) { return cistiTekst(h2); }
    if (el.closest('footer')) { return POR[lang].dno; }
    if (!sek) { return POR[lang].vrh; }
    return POR[lang].ostalo;
  }

  function izgradiIndeks(korijen, lang) {
    var blokovi = [];
    var uzeti = [];
    // nazivi iz izbornika (Gradnja, Financije, Novosti…) vode na pocetak svog dijela
    var vidjeniLinkovi = {};
    korijen.querySelectorAll('header a[href^="#"]').forEach(function (a) {
      var id = a.getAttribute('href').slice(1);
      var cilj = id && document.getElementById(id);
      var naziv = cistiTekst(a);
      if (!cilj || !naziv || vidjeniLinkovi[id]) { return; }
      vidjeniLinkovi[id] = true;
      var h2 = cilj.querySelector('h2');
      blokovi.push({
        el: h2 || cilj, sekcija: naziv, naslov: naziv, tekst: naziv,
        n: normaliziraj(naziv), nNaslov: normaliziraj(naziv), jeNaslov: true
      });
    });
    korijen.querySelectorAll('*').forEach(function (el) {
      if (el.closest(PRESKOCI)) { return; }
      var imaTekst = Array.prototype.some.call(el.childNodes, function (n) {
        return n.nodeType === 3 && n.textContent.trim().length > 1;
      });
      if (!imaTekst) { return; }
      var blok = el.matches(BLOK) ? el : (el.closest(BLOK) || el);
      for (var j = 0; j < uzeti.length; j++) {
        if (uzeti[j] === blok || uzeti[j].contains(blok)) { return; }
      }
      var tekst = cistiTekst(blok);
      if (tekst.length < 3) { return; }
      uzeti.push(blok);
      var jeNaslov = /^H[1-4]$/.test(blok.tagName);
      var kartica = blok.closest('article, .sr-card');
      var naslovEl = jeNaslov ? blok : (kartica && kartica.querySelector('h3, h4')) || null;
      var sekcija = nazivDijela(blok, lang);
      var naslov = naslovEl ? cistiTekst(naslovEl) : sekcija;
      blokovi.push({
        el: blok, sekcija: sekcija, naslov: naslov, tekst: tekst,
        n: normaliziraj(tekst), nNaslov: normaliziraj(naslov), jeNaslov: jeNaslov
      });
    });
    return blokovi;
  }

  function trazi(indeks, upit) {
    var rijeci = rijeciUpita(upit);
    if (!rijeci.length) { return []; }
    var pogodci = [];
    indeks.forEach(function (b, i) {
      var uTekstu = rijeci.every(function (r) { return b.n.indexOf(r) !== -1; });
      var uNaslovu = rijeci.every(function (r) { return (b.n + ' ' + b.nNaslov).indexOf(r) !== -1; });
      if (!uTekstu && !uNaslovu) { return; }
      var bod = (b.jeNaslov ? 30 : 0) + (uTekstu ? 10 : 0) - i / 1000;
      rijeci.forEach(function (r) {
        if (new RegExp('(^|[^a-z0-9])' + r.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).test(b.n)) { bod += 5; }
      });
      pogodci.push({ b: b, bod: bod });
    });
    pogodci.sort(function (a, c) { return c.bod - a.bod; });
    // jedan rezultat po naslovu, da kartica ne zauzme cijeli popis
    var vidjeni = {};
    var out = [];
    pogodci.forEach(function (p) {
      var k = p.b.sekcija + '|' + p.b.naslov;
      if (vidjeni[k] || out.length >= 8) { return; }
      vidjeni[k] = true;
      out.push(p.b);
    });
    return out;
  }

  // Tekst s oznacenim pogodcima (sigurno: samo textContent i createElement)
  function oznaci(roditelj, tekst, rijeci) {
    var n = normaliziraj(tekst);
    var oznake = [];
    rijeci.forEach(function (r) {
      var od = 0, i;
      while (r && (i = n.indexOf(r, od)) !== -1) { oznake.push([i, i + r.length]); od = i + r.length; }
    });
    oznake.sort(function (a, b) { return a[0] - b[0]; });
    var poz = 0;
    oznake.forEach(function (o) {
      if (o[0] < poz) { return; }
      if (o[0] > poz) { roditelj.appendChild(document.createTextNode(tekst.slice(poz, o[0]))); }
      var m = document.createElement('mark');
      m.textContent = tekst.slice(o[0], o[1]);
      roditelj.appendChild(m);
      poz = o[1];
    });
    if (poz < tekst.length) { roditelj.appendChild(document.createTextNode(tekst.slice(poz))); }
  }

  function isjecak(tekst, rijeci) {
    var n = normaliziraj(tekst);
    var i = -1;
    rijeci.some(function (r) { i = n.indexOf(r); return i !== -1; });
    if (tekst.length <= 120) { return tekst; }
    var od = Math.max(0, i - 40);
    var s = tekst.slice(od, od + 120);
    return (od > 0 ? '…' : '') + s + (od + 120 < tekst.length ? '…' : '');
  }

  // Polozaj na stranici bez utjecaja animacija (transform) koje pomicu sekcije pri ulasku u ekran
  function stranicaY(el) {
    var y = 0;
    while (el) { y += el.offsetTop; el = el.offsetParent; }
    return y;
  }

  function idiNa(el) {
    var kartica = el.closest('article') || el;
    var lista = el.closest('.sr-novosti-lista.sr-vise');
    var traka = nadjiTraku(el);
    var y;
    if (traka) {
      // mobitel: pomakni traku novosti do trazene novosti i zadrzi je
      traka.stani(8000);
      traka.lista.scrollLeft = traka.x(kartica) - (traka.lista.clientWidth - kartica.offsetWidth) / 2;
      y = stranicaY(kartica);
    } else if (lista) {
      // starija novost: prvo pomakni popis novosti, zatim stranicu do popisa
      lista.scrollTop = Math.max(kartica.offsetTop - 4, 0);
      y = stranicaY(kartica) - lista.scrollTop;
    } else {
      y = stranicaY(el);
    }
    var header = document.querySelector('.sr-lang:not([hidden]) header');
    // zaglavlje (i na mobitelu gornja traka iznad njega) ostaje na vrhu: odmak = visina + njegov 'top'
    var offset = (header ? header.getBoundingClientRect().height + (parseFloat(getComputedStyle(header).top) || 0) : 0) + 16;
    var smooth = !window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    window.scrollTo({ top: Math.max(y - offset, 0), behavior: smooth ? 'smooth' : 'auto' });
    var oznaka = el.closest('article, .sr-card, li, p, h2, h3, h4, dd, address') || el;
    oznaka.classList.remove('sr-pogodak');
    void oznaka.offsetWidth;
    oznaka.classList.add('sr-pogodak');
    setTimeout(function () { oznaka.classList.remove('sr-pogodak'); }, 2600);
  }

  function postaviTrazilicu(okvir) {
    var lang = okvir.getAttribute('data-lang-search');
    var korijen = okvir.closest('.sr-lang') || document;
    var input = okvir.querySelector('.sr-search-input');
    var lista = okvir.querySelector('.sr-search-res');
    var indeks = null;
    var rezultati = [];
    var aktivan = -1;
    var timer = null;
    var zadnjiUpit = null;

    function zatvori() {
      lista.hidden = true;
      input.setAttribute('aria-expanded', 'false');
      input.removeAttribute('aria-activedescendant');
      aktivan = -1;
    }

    function oznaciAktivan(i) {
      var opcije = lista.querySelectorAll('.sr-hit-opt');
      opcije.forEach(function (o, j) { o.setAttribute('aria-selected', j === i ? 'true' : 'false'); });
      aktivan = i;
      if (opcije[i]) {
        input.setAttribute('aria-activedescendant', opcije[i].id);
        opcije[i].scrollIntoView({ block: 'nearest' });
      }
    }

    function odaberi(i) {
      var b = rezultati[i];
      if (!b) { return; }
      zatvori();
      input.blur();
      idiNa(b.el);
    }

    function prikazi() {
      var upit = input.value.trim();
      zadnjiUpit = upit;
      lista.textContent = '';
      if (normaliziraj(upit).replace(/\s/g, '').length < 2) { zatvori(); return; }
      if (!indeks) { indeks = izgradiIndeks(korijen, lang); }
      var rijeci = rijeciUpita(upit);
      rezultati = trazi(indeks, upit);
      if (!rezultati.length) {
        var li = document.createElement('li');
        li.className = 'sr-hit-nema';
        li.setAttribute('role', 'option');
        li.setAttribute('aria-disabled', 'true');
        li.textContent = POR[lang].nema.replace('{q}', upit);
        lista.appendChild(li);
      }
      rezultati.forEach(function (b, i) {
        var li = document.createElement('li');
        li.setAttribute('role', 'presentation');
        var opt = document.createElement('div');
        opt.className = 'sr-hit-opt';
        opt.id = input.id + '-r' + i;
        opt.setAttribute('role', 'option');
        opt.setAttribute('aria-selected', 'false');
        var sek = document.createElement('span');
        sek.className = 'sr-hit-sek';
        sek.textContent = b.sekcija || POR[lang].ostalo;
        var nas = document.createElement('span');
        nas.className = 'sr-hit-nas';
        // kad blok nema svoj naslov (samo naziv dijela), glavni redak je sam tekst
        var bezNaslova = !b.jeNaslov && b.naslov === b.sekcija;
        oznaci(nas, b.jeNaslov ? b.tekst : (bezNaslova ? isjecak(b.tekst, rijeci) : b.naslov), rijeci);
        opt.appendChild(sek);
        opt.appendChild(nas);
        if (!b.jeNaslov && !bezNaslova && b.tekst !== b.naslov) {
          var txt = document.createElement('span');
          txt.className = 'sr-hit-txt';
          oznaci(txt, isjecak(b.tekst, rijeci), rijeci);
          opt.appendChild(txt);
        }
        opt.addEventListener('mousedown', function (e) { e.preventDefault(); });
        opt.addEventListener('click', function () { odaberi(i); });
        li.appendChild(opt);
        lista.appendChild(li);
      });
      lista.hidden = false;
      input.setAttribute('aria-expanded', 'true');
      aktivan = -1;
    }

    input.addEventListener('input', function () {
      clearTimeout(timer);
      timer = setTimeout(prikazi, 120);
    });
    input.addEventListener('focus', function () { if (input.value.trim()) { prikazi(); } });
    input.addEventListener('blur', function () { setTimeout(zatvori, 150); });
    input.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
        if (lista.hidden) { prikazi(); }
        if (!rezultati.length) { return; }
        e.preventDefault();
        var n = rezultati.length;
        oznaciAktivan(e.key === 'ArrowDown' ? (aktivan + 1) % n : (aktivan - 1 + n) % n);
      } else if (e.key === 'Enter') {
        e.preventDefault();
        clearTimeout(timer);
        var izbor = aktivan;
        if (lista.hidden || input.value.trim() !== zadnjiUpit) { prikazi(); izbor = 0; }
        odaberi(izbor >= 0 ? izbor : 0);
      } else if (e.key === 'Escape') {
        if (!lista.hidden) { e.preventDefault(); zatvori(); } else { input.value = ''; }
      }
    });
  }

  document.querySelectorAll('.sr-search').forEach(postaviTrazilicu);

  // ---------- Web trgovina: prozor "Projekt u izradi" ----------
  var wtOtvarac = null;

  function wtProzor() { return document.querySelector('.sr-lang:not([hidden]) .sr-wt'); }

  function otvoriWt(otvarac) {
    var p = wtProzor();
    if (!p) { return; }
    var izbornik = otvarac && otvarac.closest('.sr-mnav');
    if (izbornik) { izbornik.open = false; }
    wtOtvarac = otvarac || null;
    p.hidden = false;
    document.documentElement.style.overflow = 'hidden';
    var x = p.querySelector('[data-wt-close]');
    if (x) { x.focus(); }
  }

  function zatvoriWt(vratiFokus) {
    var bilo = false;
    document.querySelectorAll('.sr-wt').forEach(function (p) { if (!p.hidden) { bilo = true; } p.hidden = true; });
    if (!bilo) { return; }
    document.documentElement.style.overflow = '';
    if (vratiFokus && wtOtvarac) { wtOtvarac.focus(); }
    wtOtvarac = null;
  }

  // klik: otvori, zatvori (gumbi ili tamna pozadina); "Posaljite upit" zatvori pa nastavi na #kontakt
  document.addEventListener('click', function (e) {
    var o = e.target.closest('[data-wt-open]');
    if (o) { e.preventDefault(); otvoriWt(o); return; }
    var z = e.target.closest('[data-wt-close]');
    if (z) {
      var jeLink = z.tagName === 'A';
      zatvoriWt(!jeLink);
      if (!jeLink) { e.preventDefault(); }
      return;
    }
    if (e.target.classList && e.target.classList.contains('sr-wt')) { zatvoriWt(true); }
  }, true);

  // Esc zatvara, Tab ostaje unutar prozora
  document.addEventListener('keydown', function (e) {
    var p = document.querySelector('.sr-wt:not([hidden])');
    if (!p) { return; }
    if (e.key === 'Escape') { e.preventDefault(); zatvoriWt(true); return; }
    if (e.key !== 'Tab') { return; }
    var f = p.querySelectorAll('button, a[href]');
    if (!f.length) { return; }
    var prvi = f[0], zadnji = f[f.length - 1];
    if (e.shiftKey && document.activeElement === prvi) { e.preventDefault(); zadnji.focus(); }
    else if (!e.shiftKey && document.activeElement === zadnji) { e.preventDefault(); prvi.focus(); }
  });

  // ---------- Karijera: obrazac za prijavu u skocnom prozoru ----------
  var ppOtvarac = null;

  function ppProzor() { return document.querySelector('.sr-lang:not([hidden]) .sr-pp'); }

  function otvoriPrijavu(otvarac) {
    var p = ppProzor();
    if (!p) { return; }
    var izbornik = otvarac && otvarac.closest && otvarac.closest('.sr-mnav');
    if (izbornik) { izbornik.open = false; }
    ppOtvarac = otvarac || null;
    if (otvarac && otvarac.hasAttribute('data-oglas')) {
      var sel = p.querySelector('select[name=oglas]');
      if (sel) { sel.value = otvarac.getAttribute('data-oglas'); }
      var oz = p.querySelector('.sr-pp-mjesto');
      if (oz) { oz.textContent = otvarac.getAttribute('data-mjesto') || oz.textContent; }
    }
    p.hidden = false;
    document.documentElement.style.overflow = 'hidden';
    var prvo = p.querySelector('input[name=ime]');
    if (prvo) { prvo.focus(); }
  }

  function zatvoriPrijavu(vratiFokus) {
    var bilo = false;
    document.querySelectorAll('.sr-pp').forEach(function (p) { if (!p.hidden) { bilo = true; } p.hidden = true; });
    if (!bilo) { return; }
    document.documentElement.style.overflow = '';
    if (vratiFokus && ppOtvarac) { ppOtvarac.focus(); }
    ppOtvarac = null;
  }

  // oznaka iznad naslova prati odabrano radno mjesto
  document.addEventListener('change', function (e) {
    if (!e.target.matches || !e.target.matches('.sr-pp select[name=oglas]')) { return; }
    var oz = e.target.closest('.sr-pp').querySelector('.sr-pp-mjesto');
    if (oz) { oz.textContent = e.target.options[e.target.selectedIndex].text; }
  });

  document.addEventListener('click', function (e) {
    var o = e.target.closest('[data-prijava]');
    if (o) { e.preventDefault(); otvoriPrijavu(o); return; }
    if (e.target.closest('[data-pp-zatvori]')) { e.preventDefault(); zatvoriPrijavu(true); return; }
    if (e.target.classList && e.target.classList.contains('sr-pp')) { zatvoriPrijavu(true); }
  }, true);

  document.addEventListener('keydown', function (e) {
    var p = document.querySelector('.sr-pp:not([hidden])');
    if (!p) { return; }
    if (e.key === 'Escape') { e.preventDefault(); zatvoriPrijavu(true); return; }
    if (e.key !== 'Tab') { return; }
    var f = p.querySelectorAll('button, a[href], input:not([type=hidden]):not([tabindex="-1"]), select, textarea');
    if (!f.length) { return; }
    var prvi = f[0], zadnji = f[f.length - 1];
    if (e.shiftKey && document.activeElement === prvi) { e.preventDefault(); zadnji.focus(); }
    else if (!e.shiftKey && document.activeElement === zadnji) { e.preventDefault(); prvi.focus(); }
  });

  // nakon neuspjelog slanja (greska u podacima) prozor se odmah ponovno otvara s upisanim podacima
  (function () {
    var p = ppProzor();
    if (p && p.hasAttribute('data-otvori')) {
      var sel = p.querySelector('select[name=oglas]'), oz = p.querySelector('.sr-pp-mjesto');
      if (sel && oz) { oz.textContent = sel.options[sel.selectedIndex].text; }
      otvoriPrijavu(null);
    }
  })();

  // ---------- Nocni nacin: izbor se pamti u pregledniku (localStorage) i vrijedi na svim stranicama ----------
  (function () {
    var KLJUC = "sr-tema", kor = document.documentElement;
    function uskladi() {
      var tamno = kor.classList.contains("sr-tamno");
      var gumbi = document.querySelectorAll("[data-tema-gumb]");
      for (var i = 0; i < gumbi.length; i++) gumbi[i].setAttribute("aria-pressed", tamno ? "true" : "false");
    }
    document.addEventListener("click", function (e) {
      var g = e.target && e.target.closest ? e.target.closest("[data-tema-gumb]") : null;
      if (!g) return;
      var tamno = !kor.classList.contains("sr-tamno");
      kor.classList.toggle("sr-tamno", tamno);
      try { localStorage.setItem(KLJUC, tamno ? "tamna" : "svijetla"); } catch (err) {}
      uskladi();
    });
    window.addEventListener("storage", function (e) {
      if (e.key !== KLJUC) return;
      kor.classList.toggle("sr-tamno", e.newValue === "tamna");
      uskladi();
    });
    uskladi();
  })();

  // ---------- Izbornik na mobitelu: kad korisnik nastavi skrolati, sam se lagano zatvori ----------
  (function () {
    var tiho = !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
    var LAKO = "cubic-bezier(.4,0,.2,1)";
    var izbornici = document.querySelectorAll(".sr-mnav");
    Array.prototype.forEach.call(izbornici, function (d) {
      var nav = d.querySelector("nav"), sum = d.querySelector("summary"), y0 = 0, zatvara = false, anim = null;
      if (!nav) return;
      function stani() { if (anim) { anim.onfinish = null; anim.cancel(); anim = null; } }
      d.addEventListener("toggle", function () {
        if (!d.open) return;
        y0 = window.pageYOffset; zatvara = false; d.classList.remove("sr-zatvara");
        if (tiho || !nav.animate) return;
        stani();
        anim = nav.animate([{ opacity: 0, transform: "translateY(-8px)", clipPath: "inset(0 0 100% 0)" },
                            { opacity: 1, transform: "translateY(0)", clipPath: "inset(0 0 0 0)" }],
                           { duration: 300, easing: LAKO });
      });
      function zatvori() {
        if (zatvara || !d.open) return;
        zatvara = true;
        d.classList.add("sr-zatvara");  // crtice se odmah vracaju iz X u hamburger
        if (tiho || !nav.animate) { d.open = false; d.classList.remove("sr-zatvara"); zatvara = false; return; }
        stani();
        anim = nav.animate([{ opacity: 1, transform: "translateY(0)", clipPath: "inset(0 0 0 0)" },
                            { opacity: 0, transform: "translateY(-10px)", clipPath: "inset(0 0 100% 0)" }],
                           { duration: 420, easing: LAKO, fill: "forwards" });
        anim.onfinish = function () {
          d.open = false; d.classList.remove("sr-zatvara"); zatvara = false; stani();
        };
      }
      if (sum) sum.addEventListener("click", function (e) {
        if (d.open) { e.preventDefault(); zatvori(); }  // i rucno zatvaranje ide istom animacijom
      });
      window.addEventListener("scroll", function () {
        if (d.open && Math.abs(window.pageYOffset - y0) > 40) zatvori();
      }, { passive: true });
    });
  })();

  // ---------- Kolacici: Google Analytics ucitava se tek nakon pristanka ----------
  var KOL_KLJUC = 'sr-kolacici'; // 'da' = prihvaceno, 'ne' = odbijeno
  var gaUcitan = false;

  function procitajPristanak() { try { return localStorage.getItem(KOL_KLJUC); } catch (e) { return null; } }
  function spremiPristanak(v) { try { localStorage.setItem(KOL_KLJUC, v); } catch (e) {} }

  function ucitajGA() {
    var m = document.querySelector('meta[name="sr-ga"]');
    if (gaUcitan || !m || !m.content) { return; }
    gaUcitan = true;
    window.dataLayer = window.dataLayer || [];
    window.gtag = function () { window.dataLayer.push(arguments); };
    window.gtag('js', new Date());
    window.gtag('config', m.content);
    var s = document.createElement('script');
    s.async = true;
    s.src = 'https://www.googletagmanager.com/gtag/js?id=' + encodeURIComponent(m.content);
    document.head.appendChild(s);
  }

  // nakon odbijanja obrisi kolacice koje je Analytics vec postavio (_ga, _ga_XXXX)
  function obrisiGAKolacice() {
    var dijelovi = location.hostname.split('.');
    document.cookie.split(';').forEach(function (c) {
      var ime = c.split('=')[0].trim();
      if (!/^_ga/.test(ime)) { return; }
      document.cookie = ime + '=; Max-Age=0; path=/';
      for (var i = 0; i < dijelovi.length - 1; i++) {
        var domena = dijelovi.slice(i).join('.');
        document.cookie = ime + '=; Max-Age=0; path=/; domain=' + domena;
        document.cookie = ime + '=; Max-Age=0; path=/; domain=.' + domena;
      }
    });
  }

  function prikaziTraku(da) {
    document.querySelectorAll('.sr-kol').forEach(function (t) { t.hidden = !da; });
  }

  function odluka(v) {
    spremiPristanak(v);
    prikaziTraku(false);
    if (v === 'da') {
      ucitajGA();
    } else {
      if (gaUcitan && window.gtag) { window.gtag('consent', 'update', { analytics_storage: 'denied' }); }
      obrisiGAKolacice();
    }
  }

  document.addEventListener('click', function (e) {
    var k = e.target.closest('[data-kol]');
    if (k) { e.preventDefault(); odluka(k.classList.contains('sr-kol-prihvati') ? 'da' : 'ne'); return; }
    var o = e.target.closest('[data-kol-open]');
    if (o) {
      e.preventDefault();
      prikaziTraku(true);
      var p = document.querySelector('.sr-lang:not([hidden]) .sr-kol .sr-kol-prihvati');
      if (p) { p.focus(); }
    }
  });

  (function () {
    var p = procitajPristanak();
    if (p === 'da') { ucitajGA(); } else if (p !== 'ne') { prikaziTraku(true); }
  })();

  // ---------- Novosti na mobitelu: pokretna traka (sama klizi, staje na dodir) ----------
  // Poredak na traci: najstarija lijevo, najnovija skroz desno. Kao pokretna traka putuje
  // s desna na lijevo: krece od najstarije, za njom dolaze novije; na kraju se vrti u krug.
  var imaMQ = typeof window.matchMedia === 'function';
  var MOB = imaMQ ? window.matchMedia('(max-width: 760px)') : { matches: false };
  var MIRNO = imaMQ ? window.matchMedia('(prefers-reduced-motion: reduce)') : { matches: true };
  var BRZINA = 30;     // px u sekundi
  var STANKA = 3500;   // ms nakon sto korisnik pusti traku
  var trakeNovosti = [];

  function nadjiTraku(el) {
    if (!MOB.matches) { return null; }
    var lista = el.closest('.sr-novosti-lista');
    for (var i = 0; i < trakeNovosti.length; i++) { if (trakeNovosti[i].lista === lista) { return trakeNovosti[i]; } }
    return null;
  }

  function napraviTraku(lista) {
    var izvorne = Array.prototype.filter.call(lista.children, function (c) { return c.tagName === 'ARTICLE'; });
    var n = izvorne.length;
    if (n < 2) { return; }
    function klon(k) {
      var c = k.cloneNode(true);
      c.classList.add('sr-klon');
      c.setAttribute('aria-hidden', 'true');
      c.querySelectorAll('a, button, [tabindex]').forEach(function (a) { a.setAttribute('tabindex', '-1'); });
      return c;
    }
    // izvorni poredak je od najnovije; na mobitelu CSS 'order' slaze: kopije | izvorne | kopije, starije lijevo
    var prviKlon = null;
    izvorne.forEach(function (k, i) {
      var red = n - i;                       // najnovija = n (desno), najstarija = 1
      k.style.setProperty('--sr-red', red);
      var lijevo = klon(k); lijevo.style.setProperty('--sr-red', red - n - 1);
      var desno = klon(k); desno.style.setProperty('--sr-red', red + n + 1);
      lista.insertBefore(lijevo, izvorne[0]);
      lista.appendChild(desno);
      if (i === 0) { prviKlon = lijevo; }
    });
    var t = { lista: lista, prva: izvorne[0], najstarija: izvorne[n - 1], klon: prviKlon, pos: 0, dodir: false, nastaviOd: 0, vidljiva: true, spremna: false };
    t.x = function (el) { return el.getBoundingClientRect().left - lista.getBoundingClientRect().left + lista.scrollLeft; };
    t.sirina = function () { return t.x(t.prva) - t.x(t.klon); };
    t.stani = function (ms) { t.nastaviOd = performance.now() + ms; };
    function pusti() { t.dodir = false; t.stani(STANKA); }
    lista.addEventListener('touchstart', function () { t.dodir = true; }, { passive: true });
    lista.addEventListener('touchend', pusti, { passive: true });
    lista.addEventListener('touchcancel', pusti, { passive: true });
    lista.addEventListener('mouseenter', function () { t.dodir = true; });
    lista.addEventListener('mouseleave', pusti);
    lista.addEventListener('wheel', function () { t.stani(STANKA); }, { passive: true });
    lista.addEventListener('focusin', function () { t.dodir = true; });
    lista.addEventListener('focusout', pusti);
    lista.addEventListener('scroll', function () {
      if (!MOB.matches || !t.spremna) { return; }
      var w = t.sirina();
      if (w <= 0) { return; }
      if (lista.scrollLeft < w / 2) { lista.scrollLeft += w; } else if (lista.scrollLeft > 2 * w) { lista.scrollLeft -= w; }
    }, { passive: true });
    if ('IntersectionObserver' in window) {
      new IntersectionObserver(function (u) { t.vidljiva = u[0].isIntersecting; }).observe(lista);
    }
    trakeNovosti.push(t);
  }

  var zadnji = 0;
  function korakTrake(ts) {
    var dt = zadnji ? Math.min((ts - zadnji) / 1000, 0.1) : 0;
    zadnji = ts;
    if (MOB.matches) {
      trakeNovosti.forEach(function (t) {
        if (t.lista.offsetParent === null) { t.spremna = false; return; }
        var w = t.sirina();
        if (w <= 0) { return; }
        if (!t.spremna) {
          // pocetak: najstarija novost poravnata uz lijevi rub
          t.pos = t.x(t.najstarija);
          t.lista.scrollLeft = t.pos;
          t.spremna = true;
          return;
        }
        var ide = !MIRNO.matches && !document.hidden && t.vidljiva && !t.dodir && ts >= t.nastaviOd;
        if (!ide) { t.pos = t.lista.scrollLeft; return; }
        t.pos += BRZINA * dt;                // s desna na lijevo: dolaze novije novosti
        if (t.pos > 2 * w) { t.pos -= w; }
        t.lista.scrollLeft = t.pos;
      });
    } else {
      trakeNovosti.forEach(function (t) { t.spremna = false; });
    }
    window.requestAnimationFrame(korakTrake);
  }

  if (imaMQ && window.requestAnimationFrame) {
    document.querySelectorAll('.sr-novosti-lista').forEach(napraviTraku);
    if (trakeNovosti.length) { window.requestAnimationFrame(korakTrake); }
  }
})();
