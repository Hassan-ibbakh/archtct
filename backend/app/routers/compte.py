"""« Mon compte » : informations personnelles (nom, adresse e-mail) et coordonnées de l'entreprise.

Le changement de mot de passe est dans auth (POST /auth/mot-de-passe).
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, status
from sqlalchemy import select

from app.config import get_settings
from app.deps import DbSession, UtilisateurCourant
from app.models import Entreprise, Utilisateur
from app.routers.auth import utilisateur_out
from app.schemas import CompteOut, Coordonnees, ProfilMaj, UtilisateurOut
from app.security import verifier_mot_de_passe
from app.services import limites

router = APIRouter(prefix='/compte', tags=['Mon compte'])


def coordonnees(ent: Entreprise) -> Coordonnees:
    return Coordonnees(nom=ent.nom, ice=ent.ice or '', adresse=ent.adresse or '', ville=ent.ville or '',
                       telephone=ent.telephone or '')


@router.get('', response_model=CompteOut)
def lire(user: UtilisateurCourant):
    return CompteOut(utilisateur=utilisateur_out(user), entreprise=coordonnees(user.entreprise))


@router.put('/profil', response_model=UtilisateurOut)
def modifier_profil(data: ProfilMaj, request: Request, user: UtilisateurCourant, db: DbSession):
    """Nom et adresse e-mail. Changer d'adresse (l'identifiant de connexion) demande le mot de passe."""
    if data.email != user.email:
        reglages = get_settings()
        if reglages.est_admin(user.email):
            # Les droits d'administration sont attachés à l'adresse (METRE_ADMINS) : ils seraient perdus.
            raise HTTPException(status.HTTP_400_BAD_REQUEST,
                                "L'adresse d'un compte administrateur se change dans la configuration du serveur "
                                '(METRE_ADMINS).')
        if not data.mot_de_passe:
            raise HTTPException(status.HTTP_400_BAD_REQUEST,
                                "Saisissez votre mot de passe pour changer d'adresse e-mail.")
        ip = limites.adresse_ip(request)
        limites.verifier_connexion(db, user.email, ip)
        if not verifier_mot_de_passe(data.mot_de_passe, user.mot_de_passe_hash):
            limites.enregistrer(db, *limites.cles_connexion(user.email, ip))
            raise HTTPException(status.HTTP_400_BAD_REQUEST, 'Mot de passe incorrect.')
        if db.scalar(select(Utilisateur.id).where(Utilisateur.email == data.email)):
            raise HTTPException(status.HTTP_409_CONFLICT, 'Un compte existe déjà avec cette adresse e-mail.')
        if reglages.est_admin(data.email):
            raise HTTPException(status.HTTP_403_FORBIDDEN, 'Cette adresse e-mail est réservée : contactez MÉTRIXIA.')
        limites.effacer(db, limites.cles_connexion(user.email, ip)[0])
        user.email = data.email
    user.nom = data.nom
    db.commit()
    return utilisateur_out(user)


@router.put('/entreprise', response_model=Coordonnees)
def modifier_entreprise(data: Coordonnees, user: UtilisateurCourant, db: DbSession):
    """Raison sociale et coordonnées (reprises sur les factures). Possible quel que soit l'état de l'abonnement."""
    ent = user.entreprise
    ent.nom, ent.ice, ent.adresse, ent.ville, ent.telephone = (data.nom, data.ice, data.adresse, data.ville,
                                                                data.telephone)
    db.commit()
    return coordonnees(ent)
