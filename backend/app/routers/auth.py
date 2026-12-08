"""Inscription (crée l'entreprise et son premier utilisateur), connexion, profil, changement de mot de passe,
mot de passe oublié."""
from __future__ import annotations

from datetime import timedelta
from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Request, status
from sqlalchemy import select

from app import courriel
from app.config import get_settings
from app.deps import DbSession, UtilisateurCourant
from app.models import Abonnement, Entreprise, Utilisateur
from app.schemas import (ChangementMotDePasse, Connexion, DemandeReinitialisation, Inscription, Jeton,
                         Reinitialisation, UtilisateurOut)
from app.security import (creer_jeton, creer_jeton_reinitialisation, hacher_mot_de_passe, jeton_a_jour,
                          lire_jeton_reinitialisation, verifier_mot_de_passe)
from app.services import limites

router = APIRouter(prefix='/auth', tags=['Authentification'])

# Même réponse que le compte existe ou non : on ne révèle pas quelles adresses sont inscrites.
MESSAGE_DEMANDE = ("Si un compte MÉTRIXIA existe pour cette adresse, un e-mail vient d'être envoyé avec un lien "
                   "pour choisir un nouveau mot de passe. Pensez à regarder dans les courriers indésirables.")
LIEN_INVALIDE = 'Ce lien de réinitialisation est invalide ou a expiré. Demandez-en un nouveau.'
INTERVALLE_DEMANDES = timedelta(minutes=1)     # au plus un e-mail par minute et par adresse


def utilisateur_out(u: Utilisateur) -> UtilisateurOut:
    return UtilisateurOut(id=u.id, email=u.email, nom=u.nom, entreprise_id=u.entreprise_id,
                          entreprise=u.entreprise.nom, admin=get_settings().est_admin(u.email))


@router.post('/inscription', response_model=Jeton, status_code=status.HTTP_201_CREATED)
def inscription(data: Inscription, db: DbSession):
    if db.scalar(select(Utilisateur).where(Utilisateur.email == data.email)):
        raise HTTPException(status.HTTP_409_CONFLICT, 'Un compte existe déjà avec cette adresse e-mail.')
    if get_settings().est_admin(data.email):
        # Adresse déclarée administrateur (METRE_ADMINS) sans compte : l'inscription publique n'en fait pas
        # un administrateur (l'adresse n'est pas vérifiée). Créer le compte d'abord, puis le déclarer.
        raise HTTPException(status.HTTP_403_FORBIDDEN, 'Cette adresse e-mail est réservée : contactez MÉTRIXIA.')
    # Compte à valider par un administrateur avant la période d'essai.
    ent = Entreprise(nom=data.entreprise.strip(), bpu={}, abonnement=Abonnement(statut='en_attente'))
    user = Utilisateur(email=data.email, nom=data.nom.strip(), mot_de_passe_hash=hacher_mot_de_passe(data.mot_de_passe),
                       entreprise=ent)
    db.add_all([ent, user])
    db.commit()
    return Jeton(access_token=creer_jeton(user.id, user.mot_de_passe_hash))


@router.post('/connexion', response_model=Jeton)
def connexion(data: Connexion, request: Request, db: DbSession):
    ip = limites.adresse_ip(request)
    limites.verifier_connexion(db, data.email, ip)
    user = db.scalar(select(Utilisateur).where(Utilisateur.email == data.email))
    if user is None or not verifier_mot_de_passe(data.mot_de_passe, user.mot_de_passe_hash):
        limites.enregistrer(db, *limites.cles_connexion(data.email, ip))
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, 'E-mail ou mot de passe incorrect.')
    limites.effacer(db, limites.cles_connexion(data.email, ip)[0])
    return Jeton(access_token=creer_jeton(user.id, user.mot_de_passe_hash))


@router.get('/moi', response_model=UtilisateurOut)
def moi(user: UtilisateurCourant):
    return utilisateur_out(user)


@router.post('/mot-de-passe', response_model=Jeton)
def changer_mot_de_passe(data: ChangementMotDePasse, request: Request, user: UtilisateurCourant, db: DbSession):
    """Nouveau mot de passe, sur confirmation de l'actuel ; ferme les autres sessions et renvoie un jeton neuf."""
    # Même compteur que la connexion : une session volée ne permet pas d'essayer des mots de passe sans limite.
    ip = limites.adresse_ip(request)
    limites.verifier_connexion(db, user.email, ip)
    if not verifier_mot_de_passe(data.actuel, user.mot_de_passe_hash):
        limites.enregistrer(db, *limites.cles_connexion(user.email, ip))
        # 400 et non 401 : la session reste valide, seul le mot de passe saisi est faux.
        raise HTTPException(status.HTTP_400_BAD_REQUEST, 'Mot de passe actuel incorrect.')
    if data.nouveau == data.actuel:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Le nouveau mot de passe doit être différent de l'actuel.")
    limites.effacer(db, limites.cles_connexion(user.email, ip)[0])
    user.mot_de_passe_hash = hacher_mot_de_passe(data.nouveau)
    db.commit()
    # Les jetons émis avec l'ancien mot de passe ne sont plus acceptés (voir deps.utilisateur_courant).
    return Jeton(access_token=creer_jeton(user.id, user.mot_de_passe_hash))


@router.post('/mot-de-passe-oublie', status_code=status.HTTP_202_ACCEPTED)
def mot_de_passe_oublie(data: DemandeReinitialisation, db: DbSession):
    """Envoie un lien de réinitialisation, valable une heure et une seule fois."""
    if not courriel.actif():
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE,
                            "L'envoi d'e-mails n'est pas encore configuré : contactez l'administrateur "
                            'de votre compte entreprise.')
    user = db.scalar(select(Utilisateur).where(Utilisateur.email == data.email))
    cle = f'reinitialisation:{data.email}'
    if user is not None and not limites.nombre(db, cle, INTERVALLE_DEMANDES):
        limites.enregistrer(db, cle)
        jeton = creer_jeton_reinitialisation(user.id, user.mot_de_passe_hash)
        lien = f'{courriel.url_publique()}/reinitialiser?jeton={quote(jeton)}'
        sujet, texte, html_ = courriel.message_reinitialisation(user.nom, lien, get_settings().reinitialisation_minutes)
        try:
            courriel.envoyer(user.email, sujet, texte, html_)
        except courriel.ErreurEnvoi:
            # Réponse identique (l'erreur est journalisée) : un échec ne doit pas révéler que le compte existe.
            pass
    return {'message': MESSAGE_DEMANDE}


@router.post('/reinitialiser', response_model=Jeton)
def reinitialiser(data: Reinitialisation, db: DbSession):
    """Nouveau mot de passe à partir du lien reçu ; ouvre directement une session."""
    lu = lire_jeton_reinitialisation(data.jeton)
    user = db.get(Utilisateur, lu.utilisateur_id) if lu else None
    # Lien déjà utilisé : le mot de passe a changé depuis son envoi, il n'est plus « à jour ».
    if user is None or not jeton_a_jour(lu, user.mot_de_passe_hash, exiger_version=True):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, LIEN_INVALIDE)
    user.mot_de_passe_hash = hacher_mot_de_passe(data.mot_de_passe)
    db.commit()
    # Les autres sessions ouvertes avec l'ancien mot de passe sont closes (voir deps.utilisateur_courant).
    return Jeton(access_token=creer_jeton(user.id, user.mot_de_passe_hash))
