#!/bin/bash
# Build Vercel : embarque Tesseract (OCR des plans scannés) dans la fonction Python.
# L'image de build Vercel est Amazon Linux 2023, comme l'environnement d'exécution des fonctions :
# on installe Tesseract avec dnf, puis on copie le binaire, ses bibliothèques et les langues
# dans backend/ocr/ (inclus dans la fonction par vercel.json). api/index.py le branche au démarrage.
set -euo pipefail

DEST=backend/ocr
rm -rf "$DEST" && mkdir -p "$DEST/bin" "$DEST/lib" "$DEST/tessdata"

dnf install -y -q tesseract tesseract-langpack-fra tesseract-langpack-eng >/dev/null

BIN=$(command -v tesseract)
cp "$BIN" "$DEST/bin/tesseract"

# Bibliothèques nécessaires, sauf celles de la glibc (toujours présentes, version identique).
ldd "$BIN" | awk '/=>/ {print $3}' | grep -vE '/(libc|libm|libpthread|libdl|librt|libresolv|ld-linux[^/]*)\.so' \
  | while read -r lib; do cp -L "$lib" "$DEST/lib/"; done

TESSDATA=$(dirname "$(find / -name 'fra.traineddata' -path '*tessdata*' 2>/dev/null | head -1)")
cp "$TESSDATA"/fra.traineddata "$TESSDATA"/eng.traineddata "$DEST/tessdata/"
[ -f "$TESSDATA/osd.traineddata" ] && cp "$TESSDATA/osd.traineddata" "$DEST/tessdata/" || true
# Fichiers de configuration : « tsv » (positions des mots, utilisée par le moteur), etc.
CONFIGS=$(dirname "$(find / -path '*tessdata/configs/tsv' 2>/dev/null | head -1)")
cp -r "$CONFIGS" "$DEST/tessdata/configs"
test -f "$DEST/tessdata/configs/tsv" || { echo "configs/tsv introuvable" >&2; exit 1; }

# Vérification dans les conditions d'exécution (bibliothèques embarquées uniquement).
LD_LIBRARY_PATH="$DEST/lib" TESSDATA_PREFIX="$DEST/tessdata" "$DEST/bin/tesseract" --list-langs
echo "OCR embarqué : $(du -sh "$DEST" | cut -f1) ($(ls "$DEST/lib" | wc -l) bibliothèques)"
