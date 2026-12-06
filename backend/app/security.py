"""Mots de passe (bcrypt) et jetons de connexion (JWT)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from app.config import get_settings

ALGO = 'HS256'


def hacher_mot_de_passe(mot_de_passe: str) -> str:
    return bcrypt.hashpw(mot_de_passe.encode('utf-8'), bcrypt.gensalt()).decode('ascii')


def verifier_mot_de_passe(mot_de_passe: str, empreinte: str) -> bool:
    try:
        return bcrypt.checkpw(mot_de_passe.encode('utf-8'), empreinte.encode('ascii'))
    except ValueError:
        return False


def creer_jeton(utilisateur_id: int) -> str:
    s = get_settings()
    exp = datetime.now(timezone.utc) + timedelta(minutes=s.jeton_minutes)
    return jwt.encode({'sub': str(utilisateur_id), 'exp': exp}, s.secret_key, algorithm=ALGO)


def lire_jeton(jeton: str) -> int | None:
    try:
        data = jwt.decode(jeton, get_settings().secret_key, algorithms=[ALGO])
        return int(data['sub'])
    except (jwt.PyJWTError, KeyError, ValueError):
        return None
