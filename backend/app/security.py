"""Mots de passe (bcrypt), jetons de session et jetons de réinitialisation (JWT)."""
from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from app.config import get_settings

ALGO = 'HS256'
SESSION = 'session'
REINITIALISATION = 'reinitialisation'


def hacher_mot_de_passe(mot_de_passe: str) -> str:
    return bcrypt.hashpw(mot_de_passe.encode('utf-8'), bcrypt.gensalt()).decode('ascii')


def verifier_mot_de_passe(mot_de_passe: str, empreinte: str) -> bool:
    try:
        return bcrypt.checkpw(mot_de_passe.encode('utf-8'), empreinte.encode('ascii'))
    except ValueError:
        return False


def version_mot_de_passe(mot_de_passe_hash: str) -> str:
    """Identifiant court du mot de passe en vigueur (jamais le hachage lui-même).

    Placé dans les jetons : quand le mot de passe change, les sessions ouvertes et les liens de
    réinitialisation déjà envoyés deviennent invalides.
    """
    return hashlib.sha256(mot_de_passe_hash.encode('ascii')).hexdigest()[:16]


@dataclass
class JetonLu:
    utilisateur_id: int
    version_mdp: str | None   # None : jeton de session émis avant l'ajout de ce contrôle


def _creer(utilisateur_id: int, usage: str, version_mdp: str, duree: timedelta) -> str:
    exp = datetime.now(timezone.utc) + duree
    return jwt.encode({'sub': str(utilisateur_id), 'usage': usage, 'mdp': version_mdp, 'exp': exp},
                      get_settings().secret_key, algorithm=ALGO)


def _lire(jeton: str, usage: str) -> JetonLu | None:
    try:
        data = jwt.decode(jeton, get_settings().secret_key, algorithms=[ALGO])
        # Un jeton de réinitialisation n'ouvre jamais de session, et inversement.
        # Les jetons de session émis avant l'ajout du champ « usage » restent valables.
        if data.get('usage', SESSION) != usage:
            return None
        return JetonLu(int(data['sub']), data.get('mdp'))
    except (jwt.PyJWTError, KeyError, ValueError, TypeError):
        return None


def creer_jeton(utilisateur_id: int, mot_de_passe_hash: str) -> str:
    """Jeton de session."""
    return _creer(utilisateur_id, SESSION, version_mot_de_passe(mot_de_passe_hash),
                  timedelta(minutes=get_settings().jeton_minutes))


def lire_jeton(jeton: str) -> JetonLu | None:
    return _lire(jeton, SESSION)


def creer_jeton_reinitialisation(utilisateur_id: int, mot_de_passe_hash: str) -> str:
    """Lien de réinitialisation : durée courte, inutilisable une fois le mot de passe changé."""
    return _creer(utilisateur_id, REINITIALISATION, version_mot_de_passe(mot_de_passe_hash),
                  timedelta(minutes=get_settings().reinitialisation_minutes))


def lire_jeton_reinitialisation(jeton: str) -> JetonLu | None:
    return _lire(jeton, REINITIALISATION)


def jeton_a_jour(lu: JetonLu, mot_de_passe_hash: str, exiger_version: bool = False) -> bool:
    """Le jeton a-t-il été émis pour le mot de passe actuel ?"""
    if lu.version_mdp is None:
        return not exiger_version
    return hmac.compare_digest(lu.version_mdp, version_mot_de_passe(mot_de_passe_hash))
