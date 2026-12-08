"""Point d'entrée Vercel : l'API FastAPI du dossier backend/ en fonction Python.

Vercel n'autorise l'écriture que dans /tmp et ne garde aucun thread après la réponse :
- analyse exécutée pendant la requête (METRE_ANALYSE_SYNCHRONE) ;
- base et plans dans /tmp tant que METRE_DATABASE_URL (Supabase) n'est pas défini.
  /tmp est effacé quand l'instance s'arrête : mode démonstration uniquement.
"""
import os
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent / 'backend'
sys.path.insert(0, str(BACKEND))

os.environ.setdefault('METRE_ANALYSE_SYNCHRONE', 'true')
os.environ.setdefault('METRE_DATABASE_URL', 'sqlite:////tmp/metre/metre.db')
os.environ.setdefault('METRE_STOCKAGE_DIR', '/tmp/metre/fichiers')
os.environ.setdefault('METRE_TAILLE_MAX_FICHIER_MO', '4')   # dépôt via l'API : limite des requêtes Vercel (4,5 Mo)
os.environ.setdefault('METRE_ANALYSE_DUREE_MAX_S', '360')   # maxDuration 300 s + marge
os.environ.setdefault('METRE_DOCS_API', 'false')            # /api/docs masquée en production
# Liens envoyés par e-mail (mot de passe oublié) : domaine de production fourni par Vercel.
if os.environ.get('VERCEL_PROJECT_PRODUCTION_URL'):
    os.environ.setdefault('METRE_URL_PUBLIQUE', 'https://' + os.environ['VERCEL_PROJECT_PRODUCTION_URL'])


def _brancher_ocr() -> None:
    """Tesseract embarqué au build (vercel-ocr.sh) : binaire, bibliothèques et langues dans backend/ocr/."""
    ocr = BACKEND / 'ocr'
    binaire = ocr / 'bin' / 'tesseract'
    if not binaire.is_file():
        return
    if not os.access(binaire, os.X_OK):
        # Le droit d'exécution peut être perdu dans le paquet de la fonction : copie exécutable dans /tmp.
        import shutil
        copie = Path('/tmp/ocr/tesseract')
        if not copie.is_file():
            copie.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(binaire, copie)
            copie.chmod(0o755)
        binaire = copie
    os.environ['TESSERACT_CMD'] = str(binaire)
    os.environ['TESSDATA_PREFIX'] = str(ocr / 'tessdata')
    os.environ['LD_LIBRARY_PATH'] = f"{ocr / 'lib'}:{os.environ.get('LD_LIBRARY_PATH', '')}".rstrip(':')
    os.environ.setdefault('OMP_THREAD_LIMIT', '1')   # 1 vCPU environ : pas de threads OpenMP concurrents


_brancher_ocr()

from app.database import preparer_base  # noqa: E402
from app.main import app  # noqa: E402,F401

# Le cycle de vie ASGI n'est pas garanti en serverless : schéma mis à jour dès le chargement.
preparer_base()
