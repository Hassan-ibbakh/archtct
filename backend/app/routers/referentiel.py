"""Référentiel métier exposé au navigateur : 13 postes, tableaux du métré assisté, paramètres.

Une seule source de vérité : le moteur agent_metre (l'interface web se construit à partir de ces données).
"""
from __future__ import annotations

from fastapi import APIRouter

from agent_metre.calcul.metre_assiste import CATEGORIES, ORDRE_CATEGORIES, PARAMETRES
from agent_metre.calcul.recap_gros_oeuvre import POSTES
from app.deps import UtilisateurCourant

router = APIRouter(tags=['Référentiel'])


@router.get('/referentiel')
def referentiel(_user: UtilisateurCourant):
    return {
        'postes': [{'nom': n, 'unite': u} for n, u in POSTES],
        'categories': [
            {'cle': c, 'titre': CATEGORIES[c]['titre'], 'poste': CATEGORIES[c]['poste'], 'aide': CATEGORIES[c]['aide'],
             'colonnes': [{'cle': k, 'libelle': lib, 'type': typ} for k, lib, typ in CATEGORIES[c]['colonnes']]}
            for c in ORDRE_CATEGORIES
        ],
        'parametres': [{'cle': k, 'libelle': lib, 'type': typ, 'exemple': ex} for k, lib, typ, ex in PARAMETRES],
    }
