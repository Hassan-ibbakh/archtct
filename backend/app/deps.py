"""Dépendances communes : utilisateur connecté et accès aux projets de SON entreprise uniquement."""
from __future__ import annotations

from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import Document, Projet, Utilisateur
from app.security import jeton_a_jour, lire_jeton
from app.services.abonnement import exiger_acces

_bearer = HTTPBearer(auto_error=False)

DbSession = Annotated[Session, Depends(get_db)]


def utilisateur_courant(db: DbSession,
                        cred: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]) -> Utilisateur:
    lu = lire_jeton(cred.credentials) if cred else None
    user = db.get(Utilisateur, lu.utilisateur_id) if lu else None
    # Mot de passe changé depuis l'ouverture de la session (réinitialisation) : session close.
    if user is None or not jeton_a_jour(lu, user.mot_de_passe_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, 'Session expirée : reconnectez-vous.',
                            headers={'WWW-Authenticate': 'Bearer'})
    return user


UtilisateurCourant = Annotated[Utilisateur, Depends(utilisateur_courant)]


def projet_de_l_entreprise(projet_id: int, user: UtilisateurCourant, db: DbSession) -> Projet:
    projet = db.get(Projet, projet_id)
    # 404 (et non 403) : on ne révèle pas l'existence des projets d'une autre entreprise.
    if projet is None or projet.entreprise_id != user.entreprise_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, 'Projet introuvable.')
    return projet


ProjetAutorise = Annotated[Projet, Depends(projet_de_l_entreprise)]


def document_de_l_entreprise(document_id: int, user: UtilisateurCourant, db: DbSession) -> Document:
    doc = db.get(Document, document_id)
    if doc is None or doc.projet.entreprise_id != user.entreprise_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, 'Document introuvable.')
    return doc


DocumentAutorise = Annotated[Document, Depends(document_de_l_entreprise)]


def acces_complet(user: UtilisateurCourant, db: DbSession) -> Utilisateur:
    """Actions qui créent ou modifient : réservées aux abonnements en cours (essai ou actif)."""
    exiger_acces(db, user)
    return user


AccesComplet = Annotated[Utilisateur, Depends(acces_complet)]


def administrateur(user: UtilisateurCourant) -> Utilisateur:
    if not get_settings().est_admin(user.email):
        # 404 : l'espace d'administration n'est pas révélé aux clients.
        raise HTTPException(status.HTTP_404_NOT_FOUND, 'Introuvable.')
    return user


AdminCourant = Annotated[Utilisateur, Depends(administrateur)]
