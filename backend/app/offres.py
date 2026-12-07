"""Catalogue des offres d'abonnement MÉTRIXIA.

PRIX D'EXEMPLE, à remplacer par les prix définitifs : c'est le seul endroit à modifier.
Montants en dirhams hors taxes. L'interface et l'espace d'administration lisent ce catalogue.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

TVA = 0.20


@dataclass(frozen=True)
class Offre:
    code: str
    nom: str
    public: str
    description: str
    prix_mensuel_ht: float | None    # None : pas de formule mensuelle (essai)
    prix_annuel_ht: float | None
    projets_max: int | None          # projets enregistrés en même temps ; None = illimité
    pages_par_mois: int              # pages de plans analysées par mois civil (relancer une analyse recompte ses pages)

    def dict(self) -> dict:
        return asdict(self)


ESSAI = Offre(
    code='essai', nom='Essai', public='Découverte',
    description="Accès complet pendant la période d'essai validée par MÉTRIXIA, avec des volumes réduits.",
    prix_mensuel_ht=None, prix_annuel_ht=None, projets_max=3, pages_par_mois=60,
)

OFFRES: dict[str, Offre] = {o.code: o for o in (
    Offre(
        code='metreur', nom='Métreur', public='Métreurs indépendants',
        description='Lecture des plans BET et métré assisté, poste par poste, avec ses formules.',
        prix_mensuel_ht=490, prix_annuel_ht=4900, projets_max=15, pages_par_mois=300,
    ),
    Offre(
        code='entreprise', nom='Entreprise BTP', public='Entreprises BTP',
        description="Métrés et DQE pour répondre aux appels d'offres et suivre vos chantiers.",
        prix_mensuel_ht=990, prix_annuel_ht=9900, projets_max=60, pages_par_mois=1000,
    ),
    Offre(
        code='bet', nom="Bureau d'études", public="Bureaux d'études",
        description='Contrôle des quantités et des pièces manquantes avant diffusion des plans.',
        prix_mensuel_ht=1990, prix_annuel_ht=19900, projets_max=None, pages_par_mois=3000,
    ),
)}


def offre(code: str | None) -> Offre | None:
    if code == ESSAI.code:
        return ESSAI
    return OFFRES.get(code or '')


def prix_ht(o: Offre, periodicite: str) -> float | None:
    return o.prix_annuel_ht if periodicite == 'annuel' else o.prix_mensuel_ht


def ttc(ht: float | None) -> float | None:
    return None if ht is None else round(ht * (1 + TVA), 2)
