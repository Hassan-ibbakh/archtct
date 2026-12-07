"""Point d'entrée de l'API : uvicorn app.main:app

En production, si le frontend est compilé (frontend/dist ou METRE_FRONTEND_DIR), il est servi par la même
application : un seul service à déployer. Avec docker-compose, nginx sert le frontend.
"""
from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import BACKEND_DIR, SECRET_DEV, get_settings
from app.database import creer_tables, engine
from app.routers import abonnements, auth, chiffrage, projets, referentiel
from app.services import analyse

log = logging.getLogger('metre')


@asynccontextmanager
async def cycle_de_vie(_app: FastAPI):
    cle = get_settings().secret_key
    if cle == SECRET_DEV or len(cle) < 32:
        log.warning('METRE_SECRET_KEY absente ou trop courte (32 caractères minimum) : à définir en production.')
    creer_tables()
    if not get_settings().analyse_synchrone:
        # Serveur unique (threads) : ce qui était « en cours » a été interrompu par le redémarrage.
        # En serverless, d'autres instances peuvent analyser en ce moment : on s'en remet à expirer_bloquees().
        analyse.reprendre_apres_redemarrage()
    yield


app = FastAPI(title='MÉTRIXIA – Métré du gros œuvre', version='0.1.0', lifespan=cycle_de_vie,
              docs_url='/api/docs', openapi_url='/api/openapi.json')
app.add_middleware(CORSMiddleware, allow_origins=get_settings().cors_origines, allow_credentials=False,
                   allow_methods=['*'], allow_headers=['*'])

for r in (auth.router, referentiel.router, projets.router, chiffrage.router, abonnements.router,
          abonnements.admin):
    app.include_router(r, prefix='/api')


@app.get('/api/sante', tags=['Système'])
def sante():
    from agent_metre.lecture.analyse_automatique import find_ocr
    from app import courriel, stockage_distant
    s = get_settings()
    direct = stockage_distant.actif()
    return {'statut': 'ok', 'ocr_disponible': bool(find_ocr()),
            'base': engine.dialect.name,
            'stockage': 'supabase' if direct else 'local',
            'televersement_direct': direct,
            'taille_max_mo': s.taille_max_televersement_mo if direct else s.taille_max_fichier_mo,
            'email_disponible': courriel.actif()}


# --------------------------------------------------- frontend compilé (option)
_front = Path(os.environ.get('METRE_FRONTEND_DIR', BACKEND_DIR.parent / 'frontend' / 'dist'))
if (_front / 'index.html').is_file():
    app.mount('/assets', StaticFiles(directory=_front / 'assets'), name='assets')

    @app.get('/{chemin:path}', include_in_schema=False)
    def spa(chemin: str):
        if chemin.startswith('api/'):
            return JSONResponse({'detail': 'Introuvable'}, status_code=404)
        fichier = (_front / chemin).resolve()
        if chemin and fichier.is_file() and _front.resolve() in fichier.parents:
            return FileResponse(fichier)
        return FileResponse(_front / 'index.html')   # routes de l'application React
