"""Stockage des plans déposés (disque local ; à remplacer par S3 pour plusieurs serveurs)."""
from __future__ import annotations

import re
import shutil
import unicodedata
from pathlib import Path

from fastapi import HTTPException, UploadFile, status

from app.config import get_settings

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


def enregistrer(upload: UploadFile, projet_id: int, document_id: int) -> tuple[str, int]:
    """Écrit le fichier par blocs, contrôle l'extension, la signature et la taille. Renvoie (chemin relatif, taille)."""
    nom = nom_sur(upload.filename or '')
    if Path(nom).suffix.lower() not in EXTENSIONS:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                            f'« {nom} » : format non pris en charge (PDF ou image).')
    maxi = get_settings().taille_max_fichier_mo * BLOC
    relatif = f'projets/{projet_id}/{document_id}/{nom}'
    dest = chemin_absolu(relatif)
    dest.parent.mkdir(parents=True, exist_ok=True)
    taille = 0
    try:
        with dest.open('wb') as out:
            premier = True
            while bloc := upload.file.read(BLOC):
                if premier:
                    if not bloc.startswith(SIGNATURES):
                        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                                            f'« {nom} » : le contenu n\'est pas un PDF ou une image valide.')
                    premier = False
                taille += len(bloc)
                if taille > maxi:
                    raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE,
                                        f'« {nom} » dépasse {get_settings().taille_max_fichier_mo} Mo.')
                out.write(bloc)
        if taille == 0:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, f'« {nom} » est vide.')
    except BaseException:
        shutil.rmtree(dest.parent, ignore_errors=True)
        raise
    return relatif, taille


def supprimer_document(relatif: str) -> None:
    shutil.rmtree(chemin_absolu(relatif).parent, ignore_errors=True)


def supprimer_projet(projet_id: int) -> None:
    shutil.rmtree(racine() / 'projets' / str(projet_id), ignore_errors=True)
