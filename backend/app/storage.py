"""Stockage des plans déposés.

- Sans Supabase : disque local (backend/data/fichiers, ou volume Docker).
- Avec Supabase : la copie de référence est dans Supabase Storage ; le disque local
  (/tmp sur Vercel) sert de cache, rempli à la demande avant le rendu ou l'analyse.

Chemin relatif d'un plan : projets/<projet>/<dossier>/<nom du fichier>. Le nom garde ses accents,
parce que l'analyse cite les plans par leur nom de fichier.
"""
from __future__ import annotations

import logging
import re
import shutil
import unicodedata
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile, status

from app import stockage_distant as distant
from app.config import get_settings

log = logging.getLogger(__name__)

EXTENSIONS = {'.pdf', '.png', '.jpg', '.jpeg', '.webp', '.bmp', '.tif', '.tiff'}
# Signatures des formats acceptés : on ne se fie pas à l'extension seule.
SIGNATURES = (b'%PDF', b'\x89PNG', b'\xff\xd8\xff', b'RIFF', b'BM', b'II*\x00', b'MM\x00*')
BLOC = 1024 * 1024


def racine() -> Path:
    r = Path(get_settings().stockage_dir)
    r.mkdir(parents=True, exist_ok=True)
    return r


def nom_sur(nom: str) -> str:
    """Nom de fichier sans chemin ni caractère spécial (garde les accents lisibles)."""
    nom = Path(nom or 'document').name
    nom = unicodedata.normalize('NFC', nom)
    nom = re.sub(r'[^\w.\- ()]+', '_', nom).strip(' .') or 'document'
    return nom[:180]


def chemin_absolu(relatif: str) -> Path:
    base = racine().resolve()
    p = (base / relatif).resolve()
    if base not in p.parents:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, 'Chemin de fichier invalide.')
    return p


def fichier_local(relatif: str) -> Path:
    """Chemin local du plan, téléchargé depuis Supabase s'il n'est pas (ou plus) dans le cache."""
    p = chemin_absolu(relatif)
    if not p.is_file() and distant.actif():
        try:
            distant.telecharger(relatif, p)
        except FileNotFoundError:
            raise HTTPException(status.HTTP_404_NOT_FOUND, 'Fichier du plan introuvable dans le stockage.') from None
        except distant.ErreurStockage as exc:
            log.error('%s', exc)
            raise HTTPException(status.HTTP_502_BAD_GATEWAY, 'Stockage des plans indisponible, réessayez.') from None
    return p


def _controler_nom(nom: str) -> None:
    if Path(nom).suffix.lower() not in EXTENSIONS:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                            f'« {nom} » : format non pris en charge (PDF ou image).')


def _controler_contenu(p: Path, nom: str, maxi_mo: int) -> int:
    taille = p.stat().st_size
    if taille == 0:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f'« {nom} » est vide.')
    if taille > maxi_mo * BLOC:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, f'« {nom} » dépasse {maxi_mo} Mo.')
    with p.open('rb') as f:
        if not f.read(16).startswith(SIGNATURES):
            raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                                f'« {nom} » : le contenu n\'est pas un PDF ou une image valide.')
    return taille


def enregistrer(upload: UploadFile, projet_id: int, document_id: int) -> tuple[str, int]:
    """Dépôt via l'API : écrit par blocs, contrôle extension, signature et taille. Renvoie (chemin relatif, taille)."""
    nom = nom_sur(upload.filename or '')
    _controler_nom(nom)
    maxi = get_settings().taille_max_fichier_mo
    relatif = f'projets/{projet_id}/{document_id}/{nom}'
    dest = chemin_absolu(relatif)
    dest.parent.mkdir(parents=True, exist_ok=True)
    taille = 0
    try:
        with dest.open('wb') as out:
            while bloc := upload.file.read(BLOC):
                taille += len(bloc)
                if taille > maxi * BLOC:
                    raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, f'« {nom} » dépasse {maxi} Mo.')
                out.write(bloc)
        _controler_contenu(dest, nom, maxi)
        if distant.actif():
            try:
                distant.envoyer(relatif, dest)
            except distant.ErreurStockage as exc:
                log.error('%s', exc)
                raise HTTPException(status.HTTP_502_BAD_GATEWAY, 'Stockage des plans indisponible, réessayez.') from None
    except BaseException:
        shutil.rmtree(dest.parent, ignore_errors=True)
        raise
    return relatif, taille


# ------------------------------------------- dépôt direct navigateur → Supabase
def preparer_televersement(projet_id: int, nom_fichier: str, taille: int) -> dict:
    """Étape 1 : chemin réservé + lien signé. Le fichier ne transite pas par l'API (pas de limite Vercel)."""
    nom = nom_sur(nom_fichier)
    _controler_nom(nom)
    maxi = get_settings().taille_max_televersement_mo
    if taille <= 0:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f'« {nom} » est vide.')
    if taille > maxi * BLOC:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, f'« {nom} » dépasse {maxi} Mo.')
    relatif = f'projets/{projet_id}/{uuid.uuid4().hex}/{nom}'
    try:
        url = distant.url_televersement(relatif)
    except distant.ErreurStockage as exc:
        log.error('%s', exc)
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, 'Stockage des plans indisponible, réessayez.') from None
    return {'chemin': relatif, 'url': url}


_CHEMIN_DEPOT = re.compile(r'projets/(\d+)/[0-9a-f]{32}/([^/]+)')


def confirmer_televersement(projet_id: int, relatif: str) -> tuple[str, int]:
    """Étape 2 : le fichier envoyé est récupéré et contrôlé comme un dépôt classique. Renvoie (nom, taille)."""
    m = _CHEMIN_DEPOT.fullmatch(relatif or '')
    if not m or int(m.group(1)) != projet_id or nom_sur(m.group(2)) != m.group(2):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, 'Chemin de dépôt invalide.')
    nom = m.group(2)
    p = fichier_local(relatif)
    try:
        taille = _controler_contenu(p, nom, get_settings().taille_max_televersement_mo)
    except HTTPException:
        supprimer_document(relatif)
        raise
    return nom, taille


def url_telechargement(relatif: str) -> str | None:
    """Lien signé de lecture (Supabase), ou None si les fichiers sont servis par l'API."""
    return distant.url_lecture(relatif) if distant.actif() else None


# -------------------------------------------------------------- suppression
def supprimer_document(relatif: str) -> None:
    shutil.rmtree(chemin_absolu(relatif).parent, ignore_errors=True)
    if distant.actif():
        try:
            distant.supprimer([relatif])
        except distant.ErreurStockage as exc:   # le plan reste orphelin dans Supabase : pas bloquant
            log.error('%s', exc)


def supprimer_projet(projet_id: int) -> None:
    shutil.rmtree(racine() / 'projets' / str(projet_id), ignore_errors=True)
    if distant.actif():
        try:
            distant.supprimer(distant.lister(f'projets/{projet_id}'))
        except distant.ErreurStockage as exc:
            log.error('%s', exc)
