"""Analyse des plans d'un projet en tâche de fond, avec progression et annulation.

Le moteur est celui de l'application de bureau (agent_metre.lecture.analyse_automatique).
Ici : un pool de threads dans le processus de l'API, suffisant pour un serveur.
Pour plusieurs serveurs : remplacer _pool par une file Celery / Redis (même fonction executer()).
"""
from __future__ import annotations

import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from sqlalchemy import select

import agent_metre.lecture.analyse_automatique as moteur
from app import storage
from app.config import get_settings
from app.database import SessionLocal
from app.models import Analyse, Document

log = logging.getLogger(__name__)
moteur.OCR_ZOOM = get_settings().ocr_zoom

_pool = ThreadPoolExecutor(max_workers=max(1, get_settings().analyses_paralleles), thread_name_prefix='analyse')
_annulations: set[int] = set()
_verrou = threading.Lock()

EN_COURS = ('en_attente', 'en_cours')


def lancer(analyse_id: int) -> None:
    if get_settings().analyse_synchrone:
        executer(analyse_id)
    else:
        _pool.submit(executer, analyse_id)


def annuler(analyse_id: int) -> None:
    with _verrou:
        _annulations.add(analyse_id)


def _maj(analyse_id: int, **champs) -> None:
    with SessionLocal() as db:
        a = db.get(Analyse, analyse_id)
        if a is not None:
            for k, v in champs.items():
                setattr(a, k, v)
            db.commit()


def executer(analyse_id: int) -> None:
    with SessionLocal() as db:
        a = db.get(Analyse, analyse_id)
        if a is None or a.statut != 'en_attente':
            return
        docs = db.scalars(select(Document).where(Document.projet_id == a.projet_id).order_by(Document.id)).all()
        try:
            chemins = [str(storage.fichier_local(d.chemin)) for d in docs]   # cache local ← Supabase
        except Exception as exc:  # noqa: BLE001
            detail = getattr(exc, 'detail', None) or str(exc)
            a.statut, a.message = 'erreur', f'Erreur : {detail}'[:500]
            a.termine_le = datetime.now(timezone.utc)
            db.commit()
            return
        total = sum(d.nb_pages for d in docs)
        a.statut, a.pages_total, a.pages_traitees = 'en_cours', total, 0
        a.message = 'Analyse en cours…'
        db.commit()

    compteur = {'pages': 0}

    def progression(message: str) -> None:
        # Le moteur appelle progress() au début de chaque page.
        compteur['pages'] += 1
        _maj(analyse_id, pages_traitees=max(0, compteur['pages'] - 1), message=message)

    def stop() -> bool:
        with _verrou:
            return analyse_id in _annulations

    try:
        resultat = moteur.analyse(chemins, progress=progression, stop=stop)
        _maj(analyse_id, statut='terminee', resultat=resultat, pages_traitees=len(resultat.get('pages', [])),
             message=_resume(resultat), termine_le=datetime.now(timezone.utc))
    except RuntimeError as exc:
        if stop():
            _maj(analyse_id, statut='annulee', message='Analyse annulée.', termine_le=datetime.now(timezone.utc))
        else:
            log.exception('Analyse %s en erreur', analyse_id)
            _maj(analyse_id, statut='erreur', message=f'Erreur : {exc}'[:500], termine_le=datetime.now(timezone.utc))
    except Exception as exc:  # noqa: BLE001 — l'erreur est enregistrée et montrée à l'utilisateur
        log.exception('Analyse %s en erreur', analyse_id)
        _maj(analyse_id, statut='erreur', message=f'Erreur : {exc}'[:500], termine_le=datetime.now(timezone.utc))
    finally:
        with _verrou:
            _annulations.discard(analyse_id)


def _resume(r: dict) -> str:
    pages = r.get('pages', [])
    lues = sum(1 for p in pages if p.get('lecture') in ('VECTORIEL', 'OCR'))
    msg = f'{lues}/{len(pages)} pages lues'
    if not r.get('ocr_disponible'):
        msg += ' — Tesseract absent : les plans scannés ne sont pas lus'
    return msg


def expirer_bloquees(db, projet_id: int) -> None:
    """Marque en erreur les analyses « en cours » depuis trop longtemps.

    En serverless (Vercel), une fonction arrêtée à sa durée maximale ne peut pas enregistrer
    son échec : sans ce contrôle, le projet resterait bloqué sur « analyse en cours ».
    """
    limite = datetime.now(timezone.utc).timestamp() - get_settings().analyse_duree_max_s
    modifie = False
    for a in db.scalars(select(Analyse).where(Analyse.projet_id == projet_id, Analyse.statut.in_(EN_COURS))).all():
        debut = a.cree_le if a.cree_le.tzinfo else a.cree_le.replace(tzinfo=timezone.utc)   # SQLite : sans fuseau
        if debut.timestamp() < limite:
            a.statut, a.termine_le = 'erreur', datetime.now(timezone.utc)
            a.message = 'Analyse interrompue (délai dépassé ou serveur arrêté) : relancez-la.'
            modifie = True
    if modifie:
        db.commit()


def reprendre_apres_redemarrage() -> None:
    """Au démarrage : les analyses interrompues par un arrêt du serveur sont marquées en erreur."""
    with SessionLocal() as db:
        for a in db.scalars(select(Analyse).where(Analyse.statut.in_(EN_COURS))).all():
            a.statut, a.message = 'erreur', 'Analyse interrompue par un redémarrage du serveur : relancez-la.'
            a.termine_le = datetime.now(timezone.utc)
        db.commit()
