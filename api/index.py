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
os.environ.setdefault('METRE_TAILLE_MAX_FICHIER_MO', '4')   # limite des requêtes Vercel : 4,5 Mo

from app.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402,F401

# Le cycle de vie ASGI n'est pas garanti en serverless : tables créées dès le chargement.
Base.metadata.create_all(engine)
