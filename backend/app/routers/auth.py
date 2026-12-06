"""Inscription (crée l'entreprise et son premier utilisateur), connexion, profil."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.deps import DbSession, UtilisateurCourant
from app.models import Entreprise, Utilisateur
from app.schemas import Connexion, Inscription, Jeton, UtilisateurOut
from app.security import creer_jeton, hacher_mot_de_passe, verifier_mot_de_passe

router = APIRouter(prefix='/auth', tags=['Authentification'])


def _out(u: Utilisateur) -> UtilisateurOut:
    return UtilisateurOut(id=u.id, email=u.email, nom=u.nom, entreprise_id=u.entreprise_id,
                          entreprise=u.entreprise.nom)


@router.post('/inscription', response_model=Jeton, status_code=status.HTTP_201_CREATED)
def inscription(data: Inscription, db: DbSession):
    if db.scalar(select(Utilisateur).where(Utilisateur.email == data.email)):
        raise HTTPException(status.HTTP_409_CONFLICT, 'Un compte existe déjà avec cette adresse e-mail.')
    ent = Entreprise(nom=data.entreprise.strip(), bpu={})
    user = Utilisateur(email=data.email, nom=data.nom.strip(), mot_de_passe_hash=hacher_mot_de_passe(data.mot_de_passe),
                       entreprise=ent)
    db.add_all([ent, user])
    db.commit()
    return Jeton(access_token=creer_jeton(user.id))


@router.post('/connexion', response_model=Jeton)
def connexion(data: Connexion, db: DbSession):
    user = db.scalar(select(Utilisateur).where(Utilisateur.email == data.email))
    if user is None or not verifier_mot_de_passe(data.mot_de_passe, user.mot_de_passe_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, 'E-mail ou mot de passe incorrect.')
    return Jeton(access_token=creer_jeton(user.id))


@router.get('/moi', response_model=UtilisateurOut)
def moi(user: UtilisateurCourant):
    return _out(user)
