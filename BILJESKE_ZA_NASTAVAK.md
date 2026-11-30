# Smart Relay web – stanje projekta (30. 11. 2026.)

Ovaj dokument opisuje što je stvarno u upotrebi, kako se radi i što je ostalo otvoreno.
Kad nastavljamo: pročitaj ovo prvo. U ovom dokumentu NEMA lozinki ni ključeva – oni su samo u `.env`.

---

## 1. Gdje je što

| Što | Gdje |
|---|---|
| Lokalni projekt | `C:\Users\Korisnik\Desktop\WEB SMART RELAY HR` (WSL, venv `venv_tang_wit_djang`, Python 3.12) |
| GitHub | `github.com/VeigarDokov/tang_with_djang`, grana `main` (zadnji objavljeni commit 5571038) |
| Server | PythonAnywhere (SAD), korisnik `veigar`, web app **www.smart-relay.hr** |
| Kod na serveru | `/home/veigar/tang_with_djang` |
| Virtualenv na serveru | `/home/veigar/.virtualenvs/venv_tang_wit_djang` (Python 3.10) |
| WSGI | `/var/www/www_smart-relay_hr_wsgi.py` (standardni Django, settings `web_project_tang_wit_djang.settings`) |
| Static mapiranje | `/static/` → `/home/veigar/tang_with_djang/staticfiles` |
| Stara verzija (sigurnosna kopija) | `/home/veigar/stara_verzija` (stara baza + stare rango migracije) |
| Platno (dizajn) | https://claude.ai/artifact/3NvoEDfGvzwfH3Z4swPB32 – ploče **Main** i **Mobile** |
| Alati platno → Django | `alati_platna/` u ovom projektu (vidi točku 6) |

## 2. Pravila koja vrijede

- **Prvo platno, onda projekt.** Nove stvari se rade na platnu; u projekt idu kad kažeš „implementiraj” / „prenesi u projekt”. Sitni vizualni popravci mogu odmah u oba.
- **GitHub i server samo kad kažeš.** Commit i push radiš ti (Git identitet: Smart Relay d.o.o. / office@smart-relay.hr; za push treba classic token s pravom `repo`).
- **Lozinke nikad u chat i nikad na GitHub.** Lozinke i ključevi žive samo u `.env` (lokalno i na serveru).
- Na GitHub ne idu: `db.sqlite3`, `.env`, `logs/`, `privatne_datoteke/`, `staticfiles/`, `*.zip` (sve u `.gitignore`).
- **Partneri se ne imenuju** (treba njihova suglasnost).
- **Broj mobitela ne ide na stranicu.**
- Novosti: „vrijednost ugovorenih radova” samo za javne naručitelje; privatni podugovori bez iznosa i bez imena naručitelja.
- Novost Rovinj (ELOS) ostaje skrivena (`objavljeno=False`) prema odredbama ugovora.
- Rubrika „Zaposleni” na početnoj broji samo **aktivne zaposlenike na puno radno vrijeme** i prikazuje samo broj.
- Datumi zaposlenih upisuju se uvijek prema datumima s prijave.
- Hosting ostaje na PythonAnywhereu u SAD-u (ne selimo na EU).

## 3. Tehnologija u upotrebi

- **Django 5.0.3**, **whitenoise 6.12.0** (`CompressedManifestStaticFilesStorage`), requests 2.31.0, SQLite.
- Aplikacije:
  - `rango` – početna, obrazac za upit, politika privatnosti, obavijesti e-poštom.
  - `sadrzaj` – portal za upravljanje (prijava, upiti, korisnici i datoteke, zaposleni, financije, novosti, cijene).
- Fontovi: IBM Plex Sans, **lokalno** u `static/smart_relay/fonts/` + `static/smart_relay/css/fontovi.css` (bez Google Fonts).
- Glavni CSS: `static/smart_relay/css/smart_relay.css` – izvor istine za izgled. Na kraju su nadjačavanja po blokovima (mobitel zaglavlje, HR/EN i Prijava, manja slova, zbijene kartice, gusti prikaz, mini animacije, ujednačeni razmaci, sitna EU/HAMAG traka).
- JS: `static/smart_relay/js/smart_relay.js`.
- Predlošci: `templates/rango/index.html` (generiran iz platna), `templates/rango/politika_privatnosti.html`, `templates/rango/partials/sr_financije.html`, `sr_novosti.html`; portal u `sadrzaj/templates/sadrzaj/`.
- Verzija za osvježavanje predmemorije: `?v=20261130u` u predlošcima – kod promjene CSS/JS povećati.

## 4. Portal za upravljanje (/upravljanje/)

- Redoslijed: Upiti → Korisnici i datoteke → Zaposleni → Financije → Novosti → Cijene.
- **Ovlasti** (model `Ovlasti`): uloga *korisnik* / *prilagođeno* / *administrator*; razine 0/1/2 (ništa / pregled / uređivanje) za: upiti, korisnici, zaposleni, zaposleni_osjetljivo, financije, novosti, cijene.
  - Superuser se ne može brisati ni mijenjati; nitko ne mijenja sam sebe; osoblje mijenja samo administrator.
- **Zaposleni** (model `Zaposlenik`): redni broj, datum rođenja, funkcija, datum prijave/odjave, puno/nepuno radno vrijeme, neto plaća, bruto plaća, trošak poslodavca, napomena.
  - Osjetljiva polja (datum rođenja, plaće) vidi samo tko ima ovlast `zaposleni_osjetljivo`.
  - Tablica ima zbroj stupaca za sve prijavljene danas i zbroj označenih radnika.
- Upiti se automatski brišu nakon **2 godine** (`CUVANJE_UPITA_DANA = 730`).
- Migracije `sadrzaj`: do `0009_neto_i_trosak_poslodavca` – sve primijenjene lokalno i na serveru.

## 5. Postavke i okruženje

`.env` (lokalno i na serveru, samo imena ključeva):
`SR_EMAIL_HOST` (smtppro.zoho.eu), `SR_EMAIL_PORT` (465, SSL), `SR_EMAIL_KORISNIK` (office@smart-relay.hr), `SR_EMAIL_LOZINKA` (Zoho app lozinka), `SR_UPITI_PRIMATELJ` (ante.susnjara@smart-relay.hr), `SR_SECRET_KEY`.
- Lokalno još `SR_DEBUG=1`; na serveru **nema** `SR_DEBUG` → DEBUG isključen.
- Lokalni i serverski `SR_SECRET_KEY` su različiti.
- `.env` se učitava pri svakom pokretanju; nakon promjene lozinke dovoljno je urediti `.env` (na serveru + Reload).
- Bez DEBUG-a: sigurni kolačići, HSTS nije uključen (svjesno), Force HTTPS uključen na PythonAnywhereu.
- Zapis grešaka: `logs/smart_relay.log`.

## 6. Kako radi platno → projekt

Alati su spremljeni u `alati_platna/` (u sesiji su bili u `/home/claude/design`, pa putanje u skriptama treba prilagoditi):
1. Uređuje se HR blok u `project/Main.dc.html`.
2. `build_en.py` napravi engleski blok prema rječniku `trans.py`.
3. Mobile ploča = kopija Main s naslovom „Smart Relay – mobilna verzija”.
4. Objava na platno (samo Main i Mobile; raspored ploča `canvas.json` korisnik sam slaže – ne prepisivati).
5. `convert_django.py` iz Main napravi `templates/rango/index.html`; `convert_politika.py` napravi politiku privatnosti.
6. CSS nadjačavanja dodaju se i u `<style>` na platnu i na kraj `smart_relay.css`.

Prije svake promjene platna provjeriti je li korisnik u međuvremenu nešto mijenjao (verzija artefakta).

## 7. Testovi i provjere

```
python manage.py test                 # 175 testova, svi prolaze
python manage.py makemigrations --check --dry-run
python manage.py check --deploy       # očekuju se samo upozorenja W004 (HSTS) i W008 (SSL redirect – rješava Force HTTPS)
python manage.py provjeri_email       # provjera Zoho SMTP-a i probna poruka
```

## 8. Postupak objave (provjeren 30. 11. 2026.)

Lokalno (WSL):
```
git add -A
git commit -m "opis"
git push
```
Na PythonAnywhereu (Web → „Start a console in this virtualenv”):
```
cd ~/tang_with_djang
git pull
pip install -r requirements.txt        # samo ako su se promijenili paketi
python manage.py migrate
python manage.py collectstatic --noinput
```
Zatim Web → **Reload www.smart-relay.hr**.
Baza (`db.sqlite3`) je sada **živa na serveru** – ne prepisivati je lokalnom bazom bez dogovora (podaci uneseni na serveru bi se izgubili).

Dnevni zadatak (Tasks): 05:07 UTC (06:07 kod nas)
`cd /home/veigar/tang_with_djang && /home/veigar/.virtualenvs/venv_tang_wit_djang/bin/python manage.py osvjezi_cijene --tjedno` – stvarno osvježava samo srijedom.

## 9. Otvoreno / za napraviti

Na tebi:
- Google Analytics: zadržavanje podataka na 2 mjeseca i prihvatiti Data Processing Terms.
- Spremiti PythonAnywhere DPA (Terms → DPA) kao PDF.
- Promijeniti Zoho app lozinku (pa samo u `.env` na serveru + Reload) i GitHub token.
- Politika privatnosti piše „Vrijedi od 1. prosinca 2026.” – promijeniti ako treba.

Ponuđeno, nije napravljeno:
- Ispraviti krivo napisano ime (Andrii) u datotekama u mapama PLACE/SLIKE izvan projekta.
- Na mobitelu prikazati 1 graf ili 2 novosti radi kraće stranice.
- U upravljanju prikazati zauzeće prostora privatnih datoteka.
- Eventualno uključiti HSTS kad je sigurno da sve ide preko HTTPS-a.
