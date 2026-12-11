#!/bin/zsh
set -euo pipefail

cd "$(dirname "$0")"

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 puuttuu."
  echo "Asenna se osoitteesta https://www.python.org/downloads/macos/"
  exit 1
fi

if ! command -v diskutil >/dev/null 2>&1; then
  echo "diskutil puuttuu. Käynnistä macOS-paketti macOS-tietokoneella."
  exit 1
fi

rm -rf build dist __pycache__ .venv-build-macos
python3 -m venv .venv-build-macos
source .venv-build-macos/bin/activate

python -m pip install --upgrade pip
python -m pip install -r requirements.txt

python -m PyInstaller --noconfirm --clean ClockifyRaportti-mac.spec

mkdir -p dist
diskutil image create from \
  --format UDZO \
  --volumeName "Clockify-Raportti" \
  dist/ClockifyRaportti.app \
  dist/ClockifyRaportti-1.0.0.dmg

rm -rf build dist/ClockifyRaportti.app __pycache__ .venv-build-macos

echo ""
echo "Valmis!"
echo "Asennuspaketti: dist/ClockifyRaportti-1.0.0.dmg"
