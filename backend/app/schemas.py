"""Schémas d'entrée / sortie de l'API (validation Pydantic)."""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

_EMAIL = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')


def _email(v: str) -> str:
    v = v.strip().lower()
    if not _EMAIL.fullmatch(v) or len(v) > 254:
        raise ValueError('adresse e-mail invalide')
    return v


def _mot_de_passe(v: str) -> str:
    if len(v) < 8:
        raise ValueError('8 caractères minimum')
    if len(v.encode('utf-8')) > 72:          # limite de bcrypt
        raise ValueError('72 octets maximum')
    return v


class Inscription(BaseModel):
    email: str
    mot_de_passe: str
    nom: str = Field(min_length=1, max_length=200)
    entreprise: str = Field(min_length=1, max_length=200)

    _v_email = field_validator('email')(_email)
    _v_mdp = field_validator('mot_de_passe')(_mot_de_passe)


class Connexion(BaseModel):
    email: str
    mot_de_passe: str

    _v_email = field_validator('email')(_email)


class DemandeReinitialisation(BaseModel):
    email: str

    _v_email = field_validator('email')(_email)


class Reinitialisation(BaseModel):
    jeton: str = Field(min_length=10, max_length=2000)
    mot_de_passe: str

    _v_mdp = field_validator('mot_de_passe')(_mot_de_passe)


class ChangementMotDePasse(BaseModel):
    actuel: str = Field(min_length=1, max_length=200)
    nouveau: str

    _v_mdp = field_validator('nouveau')(_mot_de_passe)


_TELEPHONE = re.compile(r'^[0-9+().\-\s]{6,30}$')


class ProfilMaj(BaseModel):
    nom: str = Field(min_length=1, max_length=200)
    email: str
    mot_de_passe: str = Field(default='', max_length=200)   # exigé seulement si l'adresse change

    _v_email = field_validator('email')(_email)

    @field_validator('nom')
    @classmethod
    def _nom(cls, v: str) -> str:
        if not v.strip():
            raise ValueError('obligatoire')
        return v.strip()


class Coordonnees(BaseModel):
    nom: str = Field(min_length=1, max_length=200)
    ice: str = ''
    adresse: str = Field(default='', max_length=300)
    ville: str = Field(default='', max_length=100)
    telephone: str = ''

    @field_validator('nom', 'adresse', 'ville')
    @classmethod
    def _texte(cls, v: str, info) -> str:
        v = ' '.join(v.split())
        if info.field_name == 'nom' and not v:
            raise ValueError('obligatoire')
        return v

    @field_validator('ice')
    @classmethod
    def _ice(cls, v: str) -> str:
        v = ''.join(v.split())
        if v and not (v.isdigit() and len(v) == 15):
            raise ValueError('15 chiffres')
        return v

    @field_validator('telephone')
    @classmethod
    def _telephone(cls, v: str) -> str:
        v = ' '.join(v.split())
        if v and not _TELEPHONE.fullmatch(v):
            raise ValueError('numéro invalide')
        return v


class Jeton(BaseModel):
    access_token: str
    token_type: str = 'bearer'


class UtilisateurOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    nom: str
    entreprise_id: int
    entreprise: str
    admin: bool = False


class CompteOut(BaseModel):
    utilisateur: UtilisateurOut
    entreprise: Coordonnees


class ProjetIn(BaseModel):
    nom: str = Field(min_length=1, max_length=200)
    description: str = Field(default='', max_length=5000)


class ProjetMaj(BaseModel):
    nom: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)


class ProjetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    nom: str
    description: str
    cree_le: datetime
    modifie_le: datetime
    nb_documents: int = 0
    derniere_analyse: str | None = None


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    nom: str
    taille: int
    nb_pages: int
    cree_le: datetime


class AnalyseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    statut: str
    message: str
    pages_traitees: int
    pages_total: int
    cree_le: datetime
    termine_le: datetime | None


class Metre(BaseModel):
    """Métré assisté : la structure est contrôlée par agent_metre.calcul.metre_assiste.normaliser."""
    donnees: dict[str, Any]


class Bpu(BaseModel):
    prix: dict[str, float | None]


class TeleversementIn(BaseModel):
    nom: str = Field(min_length=1, max_length=255)
    taille: int = Field(gt=0)


class TeleversementOut(BaseModel):
    chemin: str
    url: str


class ConfirmationIn(BaseModel):
    chemin: str = Field(min_length=1, max_length=400)


# ------------------------------------------------------------ abonnements (administration)
class EssaiIn(BaseModel):
    jours: int = Field(default=14, ge=1, le=90)


class PaiementIn(BaseModel):
    montant_ttc: float = Field(gt=0, le=10_000_000)
    mode: str = Field(pattern='^(virement|cheque|especes|carte|autre)$')
    date_paiement: date
    reference: str = Field(default='', max_length=120)
    numero_facture: str = Field(default='', max_length=60)


class ActivationIn(BaseModel):
    """Active ou renouvelle une offre ; le paiement reçu peut être enregistré en même temps."""
    offre: str = Field(min_length=1, max_length=30)
    periodicite: str = Field(pattern='^(mensuel|annuel)$')
    paiement: PaiementIn | None = None


class SuspensionIn(BaseModel):
    motif: str = Field(default='', max_length=500)
