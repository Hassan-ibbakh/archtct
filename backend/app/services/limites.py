"""Limitation des tentatives : connexions échouées (anti force brute) et demandes de réinitialisation."""
from __future__ import annotations

import math
from datetime import timedelta

from fastapi import HTTPException, Request, status
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import Tentative, maintenant

FENETRE_CONNEXION = timedelta(minutes=15)
ECHECS_MAX_PAR_COMPTE = 5        # par adresse e-mail, existante ou non (on ne révèle pas les comptes)
ECHECS_MAX_PAR_ADRESSE_IP = 30   # essais sur de nombreuses adresses depuis une même machine
CONSERVATION = timedelta(days=1)


def adresse_ip(request: Request) -> str:
    """Adresse du client : en-tête X-Real-IP posé par Vercel ou par nginx, sinon la connexion directe."""
    return (request.headers.get('x-real-ip') or (request.client.host if request.client else '') or 'inconnue')[:100]


def nombre(db: Session, cle: str, fenetre: timedelta) -> int:
    return db.scalar(select(func.count(Tentative.id))
                     .where(Tentative.cle == cle, Tentative.moment > maintenant() - fenetre)) or 0


def minutes_restantes(db: Session, cle: str, fenetre: timedelta) -> int:
    """Minutes avant que la plus ancienne tentative de la fenêtre n'en sorte."""
    debut = db.scalar(select(func.min(Tentative.moment))
                      .where(Tentative.cle == cle, Tentative.moment > maintenant() - fenetre))
    if debut is None:
        return 0
    if debut.tzinfo is None:                   # SQLite rend des dates sans fuseau (UTC)
        debut = debut.replace(tzinfo=maintenant().tzinfo)
    return max(1, math.ceil((debut + fenetre - maintenant()).total_seconds() / 60))


def enregistrer(db: Session, *cles: str) -> None:
    db.execute(delete(Tentative).where(Tentative.moment < maintenant() - CONSERVATION))
    db.add_all(Tentative(cle=c) for c in cles)
    db.commit()


def effacer(db: Session, cle: str) -> None:
    db.execute(delete(Tentative).where(Tentative.cle == cle))
    db.commit()


def cles_connexion(email: str, ip: str) -> tuple[str, str]:
    return f'connexion:{email}', f'connexion-ip:{ip}'


def verifier_connexion(db: Session, email: str, ip: str) -> None:
    """429 tant que le compte ou la machine a trop d'échecs récents."""
    cle_compte, cle_ip = cles_connexion(email, ip)
    bloquee = next((c for c, n in ((cle_compte, ECHECS_MAX_PAR_COMPTE), (cle_ip, ECHECS_MAX_PAR_ADRESSE_IP))
                    if nombre(db, c, FENETRE_CONNEXION) >= n), None)
    if bloquee:
        minutes = minutes_restantes(db, bloquee, FENETRE_CONNEXION)
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                            f'Trop de tentatives de connexion. Réessayez dans {minutes} minute{"s" if minutes > 1 else ""}.',
                            headers={'Retry-After': str(minutes * 60)})
