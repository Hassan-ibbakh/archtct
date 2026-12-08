"""Point d'entrée de l'API : uvicorn app.main:app

En production, si le frontend est compilé (frontend/dist ou METRE_FRONTEND_DIR), il est servi par la même
application : un seul service à déployer. Avec docker-compose, nginx sert le frontend.
"""
from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import BACKEND_DIR, get_settings
from app.database import engine, preparer_base
from app.erreurs import erreurs_de_validation
from app.routers import abonnements, auth, chiffrage, compte, projets, referentiel
from app.services import analyse

log = logging.getLogger('metre')

# Clé de signature des sessions : une clé connue permettrait de fabriquer une session administrateur.
if get_settings().cle_secrete_faible():
    if get_settings().en_production():
        raise RuntimeError('METRE_SECRET_KEY absente, trop courte (32 caractères minimum) ou égale à la valeur '
                           "d'exemple : le serveur refuse de démarrer en production.")
    log.warning('METRE_SECRET_KEY absente ou trop courte : acceptable en développement seulement.')

# Politique de contenu de l'interface (même valeur dans vercel.json pour l'hébergement Vercel).
CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
       "font-src 'self'; connect-src 'self' https://*.supabase.co; object-src 'none'; base-uri 'self'; "
       "form-action 'self'; frame-ancestors 'none'")


@asynccontextmanager
async def cycle_de_vie(_app: FastAPI):
    preparer_base()
    if not get_settings().analyse_synchrone:
        # Serveur unique (threads) : ce qui était « en cours » a été interrompu par le redémarrage.
        # En serverless, d'autres instances peuvent analyser en ce moment : on s'en remet à expirer_bloquees().
        analyse.reprendre_apres_redemarrage()
    yield


_docs = get_settings().docs_api
app = FastAPI(title='MÉTRIXIA – Métré du gros œuvre', version='0.1.0', lifespan=cycle_de_vie,
              docs_url='/api/docs' if _docs else None, redoc_url=None,
              openapi_url='/api/openapi.json' if _docs else None)
app.add_middleware(CORSMiddleware, allow_origins=get_settings().cors_origines, allow_credentials=False,
                   allow_methods=['*'], allow_headers=['*'])


@app.exception_handler(RequestValidationError)
async def validation_en_francais(_request: Request, exc: RequestValidationError):
    """Erreurs de saisie (422) en français : « Mot de passe : 8 caractères minimum »."""
    erreurs = erreurs_de_validation(exc.errors())
    return JSONResponse(status_code=422, content={
        'detail': ' ; '.join(f"{e['champ']} : {e['message']}" if e['champ'] else e['message'] for e in erreurs),
        'erreurs': erreurs})


@app.middleware('http')
async def entetes_de_securite(request: Request, call_next):
    reponse = await call_next(request)
    reponse.headers.setdefault('X-Content-Type-Options', 'nosniff')
    reponse.headers.setdefault('X-Frame-Options', 'DENY')
    reponse.headers.setdefault('Referrer-Policy', 'strict-origin-when-cross-origin')
    if not request.url.path.startswith('/api/'):
        reponse.headers.setdefault('Content-Security-Policy', CSP)
    return reponse

for r in (auth.router, compte.router, referentiel.router, projets.router, chiffrage.router, abonnements.router,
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
