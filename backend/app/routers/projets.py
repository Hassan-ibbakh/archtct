"""Projets, plans déposés et analyses automatiques."""
from __future__ import annotations

from fastapi import APIRouter, File, HTTPException, Query, Response, UploadFile, status
from fastapi.responses import FileResponse, RedirectResponse
from sqlalchemy import select

from app import stockage_distant, storage
from app.deps import AccesComplet, DbSession, DocumentAutorise, ProjetAutorise, UtilisateurCourant
from app.models import Analyse, Document, Projet, maintenant
from app.schemas import (AnalyseOut, ConfirmationIn, DocumentOut, ProjetIn, ProjetMaj, ProjetOut,
                         TeleversementIn, TeleversementOut)
from app.services import abonnement as service_abonnement
from app.services import analyse as service_analyse
from app.config import get_settings
from app.services import rendu
from app.services.chiffrage import derniere_analyse_terminee

router = APIRouter(tags=['Projets'])


def _projet_out(db: DbSession, p: Projet) -> ProjetOut:
    derniere = db.scalars(select(Analyse.statut).where(Analyse.projet_id == p.id)
                          .order_by(Analyse.id.desc()).limit(1)).first()
    return ProjetOut(id=p.id, nom=p.nom, description=p.description, cree_le=p.cree_le, modifie_le=p.modifie_le,
                     nb_documents=len(p.documents), derniere_analyse=derniere)


# ----------------------------------------------------------------- projets
@router.get('/projets', response_model=list[ProjetOut])
def lister(user: UtilisateurCourant, db: DbSession):
    projets = db.scalars(select(Projet).where(Projet.entreprise_id == user.entreprise_id)
                         .order_by(Projet.modifie_le.desc())).all()
    return [_projet_out(db, p) for p in projets]


@router.post('/projets', response_model=ProjetOut, status_code=status.HTTP_201_CREATED)
def creer(data: ProjetIn, user: AccesComplet, db: DbSession):
    service_abonnement.exiger_place_projet(db, user)
    p = Projet(entreprise_id=user.entreprise_id, nom=data.nom.strip(), description=data.description)
    db.add(p)
    db.commit()
    return _projet_out(db, p)


@router.get('/projets/{projet_id}', response_model=ProjetOut)
def lire(projet: ProjetAutorise, db: DbSession):
    return _projet_out(db, projet)


@router.patch('/projets/{projet_id}', response_model=ProjetOut)
def modifier(data: ProjetMaj, projet: ProjetAutorise, _user: AccesComplet, db: DbSession):
    if data.nom is not None:
        projet.nom = data.nom.strip()
    if data.description is not None:
        projet.description = data.description
    db.commit()
    return _projet_out(db, projet)


@router.delete('/projets/{projet_id}', status_code=status.HTTP_204_NO_CONTENT)
def supprimer(projet: ProjetAutorise, db: DbSession):
    if any(a.statut in service_analyse.EN_COURS for a in projet.analyses):
        raise HTTPException(status.HTTP_409_CONFLICT, 'Une analyse est en cours : annulez-la avant de supprimer.')
    pid = projet.id
    db.delete(projet)
    db.commit()
    storage.supprimer_projet(pid)


# --------------------------------------------------------------- documents
@router.get('/projets/{projet_id}/documents', response_model=list[DocumentOut])
def documents(projet: ProjetAutorise):
    return projet.documents


@router.post('/projets/{projet_id}/documents', response_model=list[DocumentOut], status_code=status.HTTP_201_CREATED)
def deposer(projet: ProjetAutorise, _user: AccesComplet, db: DbSession, fichiers: list[UploadFile] = File(...)):
    if len(projet.documents) + len(fichiers) > get_settings().fichiers_max_par_projet:
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            f'{get_settings().fichiers_max_par_projet} fichiers maximum par projet.')
    crees = []
    for f in fichiers:
        doc = Document(projet_id=projet.id, nom=storage.nom_sur(f.filename or ''), chemin='', taille=0)
        db.add(doc)
        db.flush()                       # attribue doc.id
        try:
            doc.chemin, doc.taille = storage.enregistrer(f, projet.id, doc.id)
            doc.nb_pages = rendu.nombre_pages(storage.fichier_local(doc.chemin))
        except HTTPException:
            db.rollback()
            for d in crees:
                storage.supprimer_document(d.chemin)
            raise
        except Exception as exc:         # PDF corrompu, image illisible…
            db.rollback()
            for d in crees + [doc]:
                if d.chemin:
                    storage.supprimer_document(d.chemin)
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                                f'« {doc.nom} » ne peut pas être ouvert : fichier endommagé ?') from exc
        crees.append(doc)
    projet.modifie_le = maintenant()
    db.commit()
    return crees


@router.post('/projets/{projet_id}/documents/televersements', response_model=TeleversementOut,
             status_code=status.HTTP_201_CREATED)
def preparer_televersement(data: TeleversementIn, projet: ProjetAutorise, _user: AccesComplet):
    """Dépôt direct navigateur → Supabase Storage, étape 1 : lien signé pour un fichier."""
    if not stockage_distant.actif():
        raise HTTPException(status.HTTP_404_NOT_FOUND, 'Dépôt direct indisponible : utilisez le dépôt classique.')
    if len(projet.documents) >= get_settings().fichiers_max_par_projet:
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            f'{get_settings().fichiers_max_par_projet} fichiers maximum par projet.')
    return storage.preparer_televersement(projet.id, data.nom, data.taille)


@router.post('/projets/{projet_id}/documents/confirmer', response_model=DocumentOut,
             status_code=status.HTTP_201_CREATED)
def confirmer_televersement(data: ConfirmationIn, projet: ProjetAutorise, _user: AccesComplet, db: DbSession):
    """Étape 2 : le fichier envoyé est contrôlé (format, taille, pages) puis enregistré dans le projet."""
    if not stockage_distant.actif():
        raise HTTPException(status.HTTP_404_NOT_FOUND, 'Dépôt direct indisponible.')
    if db.scalars(select(Document).where(Document.chemin == data.chemin)).first():
        raise HTTPException(status.HTTP_409_CONFLICT, 'Ce fichier est déjà enregistré.')
    nom, taille = storage.confirmer_televersement(projet.id, data.chemin)
    try:
        nb_pages = rendu.nombre_pages(storage.fichier_local(data.chemin))
    except HTTPException:
        raise
    except Exception as exc:         # PDF corrompu, image illisible…
        storage.supprimer_document(data.chemin)
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            f'« {nom} » ne peut pas être ouvert : fichier endommagé ?') from exc
    doc = Document(projet_id=projet.id, nom=nom, chemin=data.chemin, taille=taille, nb_pages=nb_pages)
    db.add(doc)
    projet.modifie_le = maintenant()
    db.commit()
    return doc


@router.delete('/documents/{document_id}', status_code=status.HTTP_204_NO_CONTENT)
def supprimer_document(doc: DocumentAutorise, db: DbSession):
    if any(a.statut in service_analyse.EN_COURS for a in doc.projet.analyses):
        raise HTTPException(status.HTTP_409_CONFLICT, 'Une analyse est en cours sur ce projet.')
    chemin = doc.chemin
    db.delete(doc)
    db.commit()
    storage.supprimer_document(chemin)


@router.get('/documents/{document_id}/fichier')
def telecharger(doc: DocumentAutorise):
    url = storage.url_telechargement(doc.chemin)
    if url:   # Supabase : lien signé de quelques minutes (les gros plans ne passent pas par l'API)
        return RedirectResponse(url, status_code=status.HTTP_307_TEMPORARY_REDIRECT)
    return FileResponse(storage.fichier_local(doc.chemin), filename=doc.nom)


@router.get('/documents/{document_id}/pages/{page}.png')
def page(doc: DocumentAutorise, page: int, largeur: int = Query(1400, ge=200, le=4000)):
    try:
        png = rendu.page_png(storage.fichier_local(doc.chemin), page, largeur)
    except IndexError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, 'Page inexistante.') from None
    return Response(png, media_type='image/png', headers={'Cache-Control': 'private, max-age=3600'})


# ---------------------------------------------------------------- analyses
@router.post('/projets/{projet_id}/analyses', response_model=AnalyseOut, status_code=status.HTTP_202_ACCEPTED)
def lancer_analyse(projet: ProjetAutorise, user: AccesComplet, db: DbSession):
    if not projet.documents:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, 'Déposez d\'abord les plans du projet.')
    service_analyse.expirer_bloquees(db, projet.id)
    if any(a.statut in service_analyse.EN_COURS for a in projet.analyses):
        raise HTTPException(status.HTTP_409_CONFLICT, 'Une analyse est déjà en cours.')
    pages = sum(d.nb_pages for d in projet.documents)
    service_abonnement.reserver_pages(db, user, pages)     # quota mensuel de l'offre
    a = Analyse(projet_id=projet.id, statut='en_attente', message='En attente…', pages_total=pages)
    db.add(a)
    db.commit()
    service_analyse.lancer(a.id)
    db.refresh(a)
    return a


@router.get('/projets/{projet_id}/analyses/derniere', response_model=AnalyseOut | None)
def derniere_analyse(projet: ProjetAutorise, db: DbSession):
    service_analyse.expirer_bloquees(db, projet.id)
    return db.scalars(select(Analyse).where(Analyse.projet_id == projet.id).order_by(Analyse.id.desc()).limit(1)).first()


@router.post('/projets/{projet_id}/analyses/{analyse_id}/annuler', response_model=AnalyseOut)
def annuler_analyse(projet: ProjetAutorise, analyse_id: int, db: DbSession):
    a = db.get(Analyse, analyse_id)
    if a is None or a.projet_id != projet.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, 'Analyse introuvable.')
    if a.statut in service_analyse.EN_COURS:
        service_analyse.annuler(a.id)
        a.message = 'Annulation demandée…'
        db.commit()
    return a


@router.get('/projets/{projet_id}/analyse')
def resultat_analyse(projet: ProjetAutorise, db: DbSession):
    """Résultat de la dernière analyse terminée, allégé pour l'affichage."""
    a = derniere_analyse_terminee(db, projet)
    if a is None or not a.resultat:
        return None
    r = a.resultat
    generales = r.get('semelles_general', [])
    deja = {g.get('repere') for g in generales}
    pages = [{k: p.get(k) for k in ('fichier', 'page', 'type', 'lecture', 'reperes', 'avertissement')}
             for p in r.get('pages', [])]
    return {
        'analyse_id': a.id, 'termine_le': a.termine_le, 'ocr_disponible': r.get('ocr_disponible'),
        'pages': pages,
        'semelles': generales + [s for s in r.get('semelles', []) if s.get('repere') not in deja],
        'quantites_lues': r.get('quantites_explicites', []),
        'indices': r.get('indices_techniques', []),
    }
