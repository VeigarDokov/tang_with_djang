#!/usr/bin/env bash
# Jednokratna priprema lokalnog okruzenja za Smart Relay (Django) projekt.
# Pokretanje iz Ubuntu (WSL) terminala:  bash postavi_okruzenje.sh
set -e
cd "$(dirname "$0")"

VENV=venv_tang_wit_djang

echo "==> Provjera Pythona"
python3 --version

if ! python3 -c "import venv, ensurepip" 2>/dev/null; then
  echo "==> Instaliram python3-venv i python3-pip (trazit ce Ubuntu lozinku)"
  sudo apt update
  sudo apt install -y python3-venv python3-pip
fi

if [ ! -d "$VENV" ]; then
  echo "==> Kreiram virtualno okruzenje $VENV"
  python3 -m venv "$VENV"
else
  echo "==> Virtualno okruzenje $VENV vec postoji"
fi

source "$VENV/bin/activate"

echo "==> Instaliram pakete"
pip install --upgrade pip
pip install -r requirements.txt whitenoise

echo "==> Pripremam bazu podataka"
python manage.py makemigrations rango
python manage.py migrate

echo
echo "Gotovo! Za pokretanje stranice upisite:"
echo "  source $VENV/bin/activate"
echo "  python manage.py runserver"
echo "pa otvorite http://127.0.0.1:8000/"
