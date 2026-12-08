"""Abonnements : offres, abonnement du client, administration (validation, activation, paiements)."""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import func, select

from app.config import get_settings
from app.deps import AdminCourant, DbSession, UtilisateurCourant
from app.models import Analyse, Consommation, Entreprise, Paiement, Projet, maintenant
from app.offres import ESSAI, OFFRES, TVA, offre as offre_par_code
from app.schemas import ActivationIn, EssaiIn, SuspensionIn
from app.services import abonnement as service
from app.services.abonnement import utc

router = APIRouter(tags=['Abonnements'])


def _offres() -> dict:
    return {'tva': TVA, 'essai': ESSAI.dict(), 'offres': [o.dict() for o in OFFRES.values()]}


def _paiement(p: Paiement) -> dict:
    o = offre_par_code(p.offre)
    return {'id': p.id, 'montant_ttc': float(p.montant_ttc), 'mode': p.mode, 'date_paiement': p.date_paiement,
            'reference': p.reference, 'numero_facture': p.numero_facture, 'offre': p.offre,
            'nom_offre': o.nom if o else p.offre, 'periodicite': p.periodicite,
            'periode_debut': utc(p.periode_debut), 'periode_fin': utc(p.periode_fin), 'cree_le': utc(p.cree_le)}


def _paiements(db: DbSession, entreprise_id: int) -> list[dict]:
    return [_paiement(p) for p in db.scalars(select(Paiement).where(Paiement.entreprise_id == entreprise_id)
                                             .order_by(Paiement.date_paiement.desc(), Paiement.id.desc()))]


# ------------------------------------------------------------------ client
@router.get('/offres')
def offres():
    """Catalogue public des offres (prix HT en dirhams)."""
    return _offres()


@router.get('/abonnement')
def mon_abonnement(user: UtilisateurCourant, db: DbSession):
    return {'etat': service.etat(db, user.entreprise), **_offres(),
            'paiements': _paiements(db, user.entreprise_id),
            'controle': get_settings().controle_abonnements and not get_settings().est_admin(user.email)}


# ---------------------------------------------------------- administration
admin = APIRouter(prefix='/admin', tags=['Administration'])


def _entreprise(db: DbSession, entreprise_id: int) -> Entreprise:
    ent = db.get(Entreprise, entreprise_id)
    if ent is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, 'Entreprise introuvable.')
    service.obtenir(db, ent)
    return ent


def _resume(db: DbSession, ent: Entreprise) -> dict:
    u = ent.utilisateurs[0] if ent.utilisateurs else None
    dernier = db.scalar(select(Paiement).where(Paiement.entreprise_id == ent.id)
                        .order_by(Paiement.date_paiement.desc(), Paiement.id.desc()).limit(1))
    return {'id': ent.id, 'nom': ent.nom, 'inscrite_le': utc(ent.cree_le),
            # Entreprise d'un administrateur : pas d'abonnement à gérer, hors indicateurs.
            'admin': any(get_settings().est_admin(x.email) for x in ent.utilisateurs),
            'utilisateur': {'nom': u.nom, 'email': u.email} if u else None,
            'coordonnees': {'ice': ent.ice or '', 'adresse': ent.adresse or '', 'ville': ent.ville or '',
                            'telephone': ent.telephone or ''},
            'etat': service.etat(db, ent),
            'dernier_paiement': _paiement(dernier) if dernier else None}


def _resumes(db: DbSession) -> list[dict]:
    ents = db.scalars(select(Entreprise).order_by(Entreprise.cree_le.desc())).all()
    resumes = [_resume(db, e) for e in ents]
    db.commit()                       # abonnements « en_attente » créés pour les entreprises antérieures
    return resumes


def _encaisse_depuis(db: DbSession, debut: date) -> float:
    return float(db.scalar(select(func.coalesce(func.sum(Paiement.montant_ttc), 0))
                           .where(Paiement.date_paiement >= debut)) or Decimal(0))


def _indicateurs(db: DbSession, clients: list[dict]) -> dict:
    debut_mois = maintenant().date().replace(day=1)
    return {'a_valider': sum(r['etat']['statut'] == 'en_attente' for r in clients),
            'essais': sum(r['etat']['statut'] == 'essai' for r in clients),
            'actifs': sum(r['etat']['statut'] == 'actif' for r in clients),
            'expirent_7j': sum(r['etat']['acces'] and (r['etat']['jours_restants'] or 0) <= 7 for r in clients),
            'encaisse_mois_ttc': _encaisse_depuis(db, debut_mois)}


@admin.get('/entreprises')
def lister(_admin: AdminCourant, db: DbSession):
    resumes = _resumes(db)
    return {'entreprises': resumes, **_offres(),
            'indicateurs': _indicateurs(db, [r for r in resumes if not r['admin']])}


def _mois_glissants(n: int) -> list[str]:
    """Les n derniers mois, du plus ancien au mois courant (AAAA-MM)."""
    a, m = maintenant().year, maintenant().month
    mois = []
    for _ in range(n):
        mois.append(f'{a:04d}-{m:02d}')
        a, m = (a, m - 1) if m > 1 else (a - 1, 12)
    return mois[::-1]


def _mensuel_ht(etat: dict) -> float:
    """Revenu mensuel récurrent d'un abonné : prix mensuel, ou prix annuel / 12."""
    o = OFFRES.get(etat['offre'])
    if etat['statut'] != 'actif' or o is None:
        return 0.0
    prix = o.prix_annuel_ht / 12 if etat['periodicite'] == 'annuel' and o.prix_annuel_ht else o.prix_mensuel_ht
    return float(prix or 0)


@admin.get('/tableau-de-bord')
def tableau_de_bord(_admin: AdminCourant, db: DbSession):
    """Vue d'ensemble de la plateforme : revenus, clients, échéances, activité (hors comptes administrateurs)."""
    resumes = _resumes(db)
    clients = [r for r in resumes if not r['admin']]
    ids_clients = [r['id'] for r in clients]
    mois = _mois_glissants(12)
    aujourdhui = maintenant().date()

    revenus = dict.fromkeys(mois, 0.0)
    debut = date.fromisoformat(f'{mois[0]}-01')
    for d, montant in db.execute(select(Paiement.date_paiement, Paiement.montant_ttc).where(Paiement.date_paiement >= debut)):
        cle = d.strftime('%Y-%m')
        if cle in revenus:
            revenus[cle] += float(montant)

    activite = {m: {'pages': 0, 'analyses': 0} for m in mois}
    if ids_clients:
        for c in db.scalars(select(Consommation).where(Consommation.mois >= mois[0],
                                                       Consommation.entreprise_id.in_(ids_clients))):
            if c.mois in activite:
                activite[c.mois]['pages'] += c.pages
                activite[c.mois]['analyses'] += c.analyses

    debut_mois = maintenant().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    erreurs_mois = db.scalar(select(func.count(Analyse.id)).join(Projet)
                             .where(Analyse.statut == 'erreur', Analyse.cree_le >= debut_mois,
                                    Projet.entreprise_id.in_(ids_clients))) if ids_clients else 0

    derniers = db.execute(select(Paiement, Entreprise.nom).join(Entreprise, Entreprise.id == Paiement.entreprise_id)
                          .order_by(Paiement.date_paiement.desc(), Paiement.id.desc()).limit(6)).all()
    statuts = ('en_attente', 'essai', 'actif', 'expire', 'suspendu')
    echeances = sorted((r for r in clients if r['etat']['acces'] and (r['etat']['jours_restants'] or 0) <= 30),
                       key=lambda r: r['etat']['fin'])
    return {
        'indicateurs': {
            **_indicateurs(db, clients),
            'clients': len(clients),
            'encaisse_annee_ttc': _encaisse_depuis(db, aujourdhui.replace(month=1, day=1)),
            'revenu_mensuel_ht': round(sum(_mensuel_ht(r['etat']) for r in clients), 2),
            'pages_mois': activite[mois[-1]]['pages'],
            'analyses_mois': activite[mois[-1]]['analyses'],
            'analyses_erreur_mois': erreurs_mois or 0,
            'projets': db.scalar(select(func.count(Projet.id)).where(Projet.entreprise_id.in_(ids_clients))) or 0
            if ids_clients else 0,
        },
        'statuts': {s: sum(r['etat']['statut'] == s for r in clients) for s in statuts},
        'offres': [{'code': o.code, 'nom': o.nom,
                    'abonnes': sum(r['etat']['statut'] == 'actif' and r['etat']['offre'] == o.code for r in clients)}
                   for o in OFFRES.values()],
        'revenus': [{'mois': m, 'montant_ttc': round(v, 2)} for m, v in revenus.items()],
        'activite': [{'mois': m, **v} for m, v in activite.items()],
        'a_valider': [r for r in clients if r['etat']['statut'] == 'en_attente'][:6],
        'echeances': echeances[:8],
        'inscriptions': clients[:5],
        'derniers_paiements': [{**_paiement(p), 'entreprise_id': p.entreprise_id, 'entreprise': nom} for p, nom in derniers],
    }


@admin.get('/entreprises/{entreprise_id}')
def detail(entreprise_id: int, _admin: AdminCourant, db: DbSession):
    ent = _entreprise(db, entreprise_id)
    db.commit()
    conso = db.scalars(select(Consommation).where(Consommation.entreprise_id == ent.id)
                       .order_by(Consommation.mois.desc()).limit(12)).all()
    return {**_resume(db, ent), 'paiements': _paiements(db, ent.id),
            'consommation': [{'mois': c.mois, 'pages': c.pages, 'analyses': c.analyses} for c in conso]}


@admin.post('/entreprises/{entreprise_id}/essai')
def ouvrir_essai(entreprise_id: int, data: EssaiIn, _admin: AdminCourant, db: DbSession):
    ent = _entreprise(db, entreprise_id)
    ab = ent.abonnement
    if service.statut_effectif(ab) == 'actif':
        raise HTTPException(status.HTTP_409_CONFLICT, 'Cette entreprise a déjà un abonnement en cours.')
    now = maintenant()
    ab.statut, ab.offre, ab.periodicite, ab.motif_suspension = 'essai', ESSAI.code, '', ''
    ab.debut, ab.fin = now, now + timedelta(days=data.jours)
    db.commit()
    return detail(entreprise_id, _admin, db)


@admin.post('/entreprises/{entreprise_id}/activer')
def activer(entreprise_id: int, data: ActivationIn, admin_: AdminCourant, db: DbSession):
    """Active une offre, ou la renouvelle : la nouvelle période part de la fin de la période en cours."""
    o = OFFRES.get(data.offre)
    if o is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, 'Offre inconnue.')
    ent = _entreprise(db, entreprise_id)
    ab = ent.abonnement
    now = maintenant()
    en_cours = ab.statut == 'actif' and service.statut_effectif(ab) == 'actif'
    depart = utc(ab.fin) if en_cours else now
    fin = service.ajouter_mois(depart, 12 if data.periodicite == 'annuel' else 1)
    if not en_cours:
        ab.debut = now
    ab.statut, ab.offre, ab.periodicite, ab.fin, ab.motif_suspension = 'actif', o.code, data.periodicite, fin, ''
    if data.paiement:
        p = data.paiement
        db.add(Paiement(entreprise_id=ent.id, montant_ttc=Decimal(str(p.montant_ttc)), mode=p.mode,
                        date_paiement=p.date_paiement, reference=p.reference.strip(),
                        numero_facture=p.numero_facture.strip(), offre=o.code, periodicite=data.periodicite,
                        periode_debut=depart, periode_fin=fin, enregistre_par=admin_.email))
    db.commit()
    return detail(entreprise_id, admin_, db)


@admin.post('/entreprises/{entreprise_id}/suspendre')
def suspendre(entreprise_id: int, data: SuspensionIn, _admin: AdminCourant, db: DbSession):
    ab = _entreprise(db, entreprise_id).abonnement
    ab.statut, ab.motif_suspension = 'suspendu', data.motif.strip()
    db.commit()
    return detail(entreprise_id, _admin, db)


@admin.post('/entreprises/{entreprise_id}/reactiver')
def reactiver(entreprise_id: int, _admin: AdminCourant, db: DbSession):
    """Lève une suspension : l'abonnement reprend avec sa date de fin (expiré si elle est passée)."""
    ab = _entreprise(db, entreprise_id).abonnement
    if ab.statut != 'suspendu':
        raise HTTPException(status.HTTP_409_CONFLICT, "Cet abonnement n'est pas suspendu.")
    ab.statut = 'actif' if ab.offre in OFFRES else ('essai' if ab.offre == ESSAI.code else 'en_attente')
    ab.motif_suspension = ''
    db.commit()
    return detail(entreprise_id, _admin, db)


@admin.delete('/paiements/{paiement_id}', status_code=status.HTTP_204_NO_CONTENT)
def supprimer_paiement(paiement_id: int, _admin: AdminCourant, db: DbSession):
    """Corrige une saisie erronée (la date de fin de l'abonnement n'est pas modifiée)."""
    p = db.get(Paiement, paiement_id)
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, 'Paiement introuvable.')
    db.delete(p)
    db.commit()

