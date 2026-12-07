"""Métré assisté, bordereau des prix (BPU), DQE, audit et export Excel."""
from __future__ import annotations

import re
import tempfile
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks
from fastapi.responses import FileResponse

from agent_metre.calcul.metre_assiste import depuis_analyse, indices_lus, normaliser
from app.deps import AccesComplet, DbSession, ProjetAutorise, UtilisateurCourant
from app.models import maintenant
from app.schemas import Bpu, Metre
from app.services import chiffrage

router = APIRouter(tags=['Métré et chiffrage'])


# ---------------------------------------------------------------- métré
@router.get('/projets/{projet_id}/metre')
def lire_metre(projet: ProjetAutorise, db: DbSession):
    a = chiffrage.derniere_analyse_terminee(db, projet)
    return {'donnees': chiffrage.metre_du_projet(projet),
            'indices': indices_lus(a.resultat if a else None),
            'calcul': chiffrage.calcul_metre(projet)}


@router.put('/projets/{projet_id}/metre')
def enregistrer_metre(data: Metre, projet: ProjetAutorise, _user: AccesComplet, db: DbSession):
    projet.metre = normaliser(data.donnees)      # structure contrôlée par le moteur
    projet.modifie_le = maintenant()
    db.commit()
    return {'donnees': projet.metre, 'calcul': chiffrage.calcul_metre(projet)}


@router.post('/projets/{projet_id}/metre/reprendre-semelles')
def reprendre_semelles(projet: ProjetAutorise, _user: AccesComplet, db: DbSession):
    """Pré-remplit les semelles lues sur les plans (à vérifier). Les repères déjà saisis ne sont pas écrasés."""
    a = chiffrage.derniere_analyse_terminee(db, projet)
    donnees, ajout = depuis_analyse(a.resultat if a else None, chiffrage.metre_du_projet(projet))
    projet.metre = donnees
    projet.modifie_le = maintenant()
    db.commit()
    return {'ajoutees': ajout, 'donnees': donnees, 'calcul': chiffrage.calcul_metre(projet)}


# ------------------------------------------------------------------ BPU
@router.get('/bpu')
def lire_bpu(user: UtilisateurCourant):
    return {'prix': chiffrage.bpu_propre(user.entreprise.bpu)}


@router.put('/bpu')
def enregistrer_bpu(data: Bpu, user: AccesComplet, db: DbSession):
    user.entreprise.bpu = chiffrage.bpu_propre(data.prix)
    db.commit()
    return {'prix': user.entreprise.bpu}


# ------------------------------------------------------- DQE / audit / Excel
@router.get('/projets/{projet_id}/dqe')
def dqe(projet: ProjetAutorise, user: UtilisateurCourant, db: DbSession):
    return chiffrage.dqe(db, projet, chiffrage.bpu_propre(user.entreprise.bpu))


@router.get('/projets/{projet_id}/audit')
def audit(projet: ProjetAutorise, user: UtilisateurCourant, db: DbSession):
    return chiffrage.audit(db, projet, chiffrage.bpu_propre(user.entreprise.bpu))


@router.get('/projets/{projet_id}/export.xlsx')
def export_excel(projet: ProjetAutorise, user: AccesComplet, db: DbSession, taches: BackgroundTasks):
    dossier = Path(tempfile.mkdtemp(prefix='metre_export_'))
    chemin = dossier / 'dqe.xlsx'
    chiffrage.exporter_excel(db, projet, chiffrage.bpu_propre(user.entreprise.bpu), str(chemin))
    nom = re.sub(r'[^\w\- ]+', '_', projet.nom).strip() or 'projet'
    taches.add_task(lambda: (chemin.unlink(missing_ok=True), dossier.rmdir()))
    return FileResponse(chemin, filename=f'Metre_DQE_{nom}.xlsx',
                        media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
