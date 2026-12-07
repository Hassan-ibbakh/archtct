"""État d'un abonnement et limites d'usage.

Règle : un abonnement inactif (à valider, expiré, suspendu) ne bloque jamais la consultation des données.
Seules les actions qui créent ou modifient (projets, plans, analyses, métré, prix, export Excel) sont refusées.
"""
from __future__ import annotations

import calendar
import math
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Abonnement, Consommation, Entreprise, Projet, Utilisateur, maintenant
from app.offres import ESSAI, Offre, offre as offre_par_code

ACCES = ('essai', 'actif')
MESSAGES = {
    'en_attente': "Votre compte est en cours de validation par l'équipe MÉTRIXIA. Vous pourrez créer vos projets "
                  "dès l'ouverture de votre période d'essai.",
    'expire': "Votre abonnement a expiré : vos projets restent consultables, mais la création, l'analyse, "
              "la modification et l'export sont suspendus jusqu'au renouvellement.",
    'suspendu': "Votre abonnement est suspendu : vos projets restent consultables. Contactez MÉTRIXIA pour le "
                "réactiver.",
}


def utc(d: datetime | None) -> datetime | None:
    """SQLite rend des dates sans fuseau : elles sont en UTC."""
    if d is None:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def ajouter_mois(d: datetime, n: int) -> datetime:
    m = d.month - 1 + n
    annee, mois = d.year + m // 12, m % 12 + 1
    return d.replace(year=annee, month=mois, day=min(d.day, calendar.monthrange(annee, mois)[1]))


def mois_courant(maintenant_: datetime | None = None) -> str:
    return (maintenant_ or maintenant()).strftime('%Y-%m')


def obtenir(db: Session, entreprise: Entreprise) -> Abonnement:
    """Abonnement de l'entreprise ; les entreprises inscrites avant les abonnements reçoivent « en_attente »."""
    if entreprise.abonnement is None:
        entreprise.abonnement = Abonnement(statut='en_attente')
        db.flush()
    return entreprise.abonnement


def statut_effectif(ab: Abonnement | None, a: datetime | None = None) -> str:
    a = a or maintenant()
    if ab is None:
        return 'en_attente'
    if ab.statut in ACCES and (ab.fin is None or utc(ab.fin) <= a):
        return 'expire'
    return ab.statut


def offre_en_cours(ab: Abonnement | None) -> Offre | None:
    if ab is None or statut_effectif(ab) not in ACCES:
        return None
    return ESSAI if ab.statut == 'essai' else offre_par_code(ab.offre)


def consommation(db: Session, entreprise_id: int, mois: str | None = None) -> int:
    return db.scalar(select(Consommation.pages).where(Consommation.entreprise_id == entreprise_id,
                                                      Consommation.mois == (mois or mois_courant()))) or 0


def nombre_projets(db: Session, entreprise_id: int) -> int:
    return db.scalar(select(func.count(Projet.id)).where(Projet.entreprise_id == entreprise_id)) or 0


def etat(db: Session, entreprise: Entreprise) -> dict:
    """Résumé affiché au client (page « Mon abonnement », bandeau) et à l'administrateur."""
    ab = entreprise.abonnement
    eff = statut_effectif(ab)
    o = offre_en_cours(ab)
    fin = utc(ab.fin) if ab else None
    jours = math.ceil((fin - maintenant()).total_seconds() / 86400) if fin and eff in ACCES else None
    connue = o or (offre_par_code(ab.offre) if ab else None)     # offre en cours, ou dernière offre (expirée)
    return {
        'statut': eff,
        'acces': eff in ACCES,
        'offre': connue.code if connue else '',
        'nom_offre': connue.nom if connue else '',
        'periodicite': ab.periodicite if ab else '',
        'debut': utc(ab.debut) if ab else None,
        'fin': fin,
        'jours_restants': jours,
        'message': MESSAGES.get(eff, ''),
        'motif_suspension': ab.motif_suspension if ab and eff == 'suspendu' else '',
        'pages_mois': consommation(db, entreprise.id),
        'pages_max': o.pages_par_mois if o else None,
        'projets': nombre_projets(db, entreprise.id),
        'projets_max': o.projets_max if o else None,
    }


# --------------------------------------------------------------- contrôles
def _controle_actif(user: Utilisateur) -> bool:
    s = get_settings()
    return s.controle_abonnements and not s.est_admin(user.email)


def exiger_acces(db: Session, user: Utilisateur) -> None:
    if not _controle_actif(user):
        return
    eff = statut_effectif(user.entreprise.abonnement)
    if eff not in ACCES:
        raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED, MESSAGES[eff])


def exiger_place_projet(db: Session, user: Utilisateur) -> None:
    if not _controle_actif(user):
        return
    o = offre_en_cours(user.entreprise.abonnement)
    if o and o.projets_max is not None and nombre_projets(db, user.entreprise_id) >= o.projets_max:
        raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED,
                            f'Votre offre {o.nom} permet {o.projets_max} projets : supprimez un projet terminé '
                            'ou passez à une offre supérieure.')


def reserver_pages(db: Session, user: Utilisateur, pages: int) -> None:
    """Compte les pages d'une analyse lancée ; refuse si le quota mensuel de l'offre serait dépassé."""
    mois = mois_courant()
    if _controle_actif(user):
        o = offre_en_cours(user.entreprise.abonnement)
        deja = consommation(db, user.entreprise_id, mois)
        if o and deja + pages > o.pages_par_mois:
            raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED,
                                f'Cette analyse porte sur {pages} page(s) : votre offre {o.nom} en permet '
                                f'{o.pages_par_mois} par mois, dont {deja} déjà utilisée(s). Le compteur repart '
                                'le 1er du mois, ou passez à une offre supérieure.')
    c = db.scalar(select(Consommation).where(Consommation.entreprise_id == user.entreprise_id,
                                             Consommation.mois == mois))
    if c is None:
        c = Consommation(entreprise_id=user.entreprise_id, mois=mois, pages=0, analyses=0)
        db.add(c)
    c.pages += pages
    c.analyses += 1
