"""Assemble analyse + métré assisté + BPU et appelle le moteur (DQE, audit, Excel).

Même assemblage que la fenêtre de l'application de bureau (_analysis_for_recap).
"""
from __future__ import annotations

import math

from sqlalchemy import select
from sqlalchemy.orm import Session

from agent_metre.audit.audit_bet_local import audit_dossier, texte_audit
from agent_metre.audit.diagnostic_bet import resume_analyse
from agent_metre.calcul.metre_assiste import calculer, donnees_vides, est_vide, normaliser
from agent_metre.calcul.recap_gros_oeuvre import POSTES, analyse_vide, make_recap, resume_chiffrage
from agent_metre.lecture.analyse_automatique import export_excel
from app.models import Analyse, Projet

NOMS_POSTES = [p for p, _u in POSTES]


def derniere_analyse_terminee(db: Session, projet: Projet) -> Analyse | None:
    return db.scalars(select(Analyse).where(Analyse.projet_id == projet.id, Analyse.statut == 'terminee')
                      .order_by(Analyse.id.desc()).limit(1)).first()


def metre_du_projet(projet: Projet) -> dict:
    return normaliser(projet.metre) if projet.metre else donnees_vides()


def dossier(db: Session, projet: Projet) -> dict:
    a = derniere_analyse_terminee(db, projet)
    result = dict(a.resultat) if a and a.resultat else analyse_vide()
    metre = metre_du_projet(projet)
    result['metre_assiste'] = None if est_vide(metre) else metre
    return result


def bpu_propre(bpu: dict | None) -> dict[str, float]:
    """Ne garde que les 13 postes et des prix ≥ 0 (aucun prix par défaut)."""
    out = {}
    for poste, prix in (bpu or {}).items():
        if poste in NOMS_POSTES and prix is not None:
            try:
                v = float(prix)
            except (TypeError, ValueError):
                continue
            if math.isfinite(v) and v >= 0:
                out[poste] = v
    return out


def dqe(db: Session, projet: Projet, bpu: dict) -> dict:
    lignes = make_recap(dossier(db, projet), bpu)
    return {'lignes': lignes, 'resume': resume_chiffrage(lignes)}


def audit(db: Session, projet: Projet, bpu: dict) -> dict:
    a = audit_dossier(dossier(db, projet), bpu)
    a['texte'] = texte_audit(a)
    return a


def calcul_metre(projet: Projet) -> dict:
    r = calculer(metre_du_projet(projet))
    r['erreurs'] = [{'categorie': c, 'ligne': i, 'message': m} for c, i, m in r['erreurs']]
    return r


def diagnostic(db: Session, projet: Projet, bpu: dict) -> dict:
    return resume_analyse(dossier(db, projet), bpu)


def exporter_excel(db: Session, projet: Projet, bpu: dict, chemin: str) -> None:
    export_excel(dossier(db, projet), chemin, bpu)
