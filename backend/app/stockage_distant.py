"""Stockage des plans dans Supabase Storage (API REST, bucket privé).

Actif si METRE_SUPABASE_URL et METRE_SUPABASE_CLE_SERVICE sont définis. Le disque local
(/tmp sur Vercel) ne sert alors que de cache : la copie de référence est dans Supabase.

La clé « service_role » donne tous les droits sur le projet Supabase : elle reste côté serveur.
Le navigateur ne reçoit que des liens signés, limités à un fichier et à quelques minutes.
"""
from __future__ import annotations

import logging
import re
import unicodedata
from pathlib import Path
from urllib.parse import quote

import httpx

from app.config import get_settings

log = logging.getLogger(__name__)
DELAI = httpx.Timeout(30.0, read=120.0)


class ErreurStockage(RuntimeError):
    pass


def actif() -> bool:
    s = get_settings()
    return bool(s.supabase_url and s.supabase_cle_service)


def _base() -> str:
    return get_settings().supabase_url.rstrip('/') + '/storage/v1'


def _entetes(**extra: str) -> dict[str, str]:
    cle = get_settings().supabase_cle_service
    entetes = {'apikey': cle, **extra}
    if cle.startswith('eyJ'):   # ancienne clé « service_role » (JWT) ; les clés sb_secret_… passent par apikey seul
        entetes['Authorization'] = f'Bearer {cle}'
    return entetes


def cle_distante(relatif: str) -> str:
    """Clé d'objet Supabase : caractères ASCII sûrs uniquement (Supabase refuse les accents)."""
    ascii_ = unicodedata.normalize('NFKD', relatif).encode('ascii', 'ignore').decode()
    return re.sub(r'[^A-Za-z0-9/._\-()]+', '_', ascii_)


def _url_objet(relatif: str) -> str:
    return f'{_base()}/object/{get_settings().supabase_bucket}/{quote(cle_distante(relatif))}'


def _verifier(rep: httpx.Response, action: str) -> None:
    if rep.status_code >= 400:
        raise ErreurStockage(f'Supabase Storage ({action}) : {rep.status_code} {rep.text[:200]}')


def _bucket_absent(rep: httpx.Response) -> bool:
    return rep.status_code in (400, 404) and 'bucket' in rep.text.lower() and 'not found' in rep.text.lower()


def creer_bucket() -> None:
    """Crée le bucket privé s'il n'existe pas (idempotent)."""
    s = get_settings()
    rep = httpx.post(f'{_base()}/bucket', headers=_entetes(), timeout=DELAI, json={
        'id': s.supabase_bucket, 'name': s.supabase_bucket, 'public': False,
        'file_size_limit': s.taille_max_televersement_mo * 1024 * 1024,
    })
    if rep.status_code >= 400 and 'already exists' not in rep.text.lower():
        _verifier(rep, 'création du bucket')


def _avec_bucket(requete):
    """Exécute la requête ; si le bucket n'existe pas encore, le crée et recommence."""
    rep = requete()
    if _bucket_absent(rep):
        creer_bucket()
        rep = requete()
    return rep


def envoyer(relatif: str, chemin: Path) -> None:
    contenu = chemin.read_bytes()
    rep = _avec_bucket(lambda: httpx.post(_url_objet(relatif), content=contenu, timeout=DELAI,
                                          headers=_entetes(**{'Content-Type': 'application/octet-stream',
                                                              'x-upsert': 'true'})))
    _verifier(rep, 'envoi')


def telecharger(relatif: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + '.part')
    with httpx.stream('GET', _url_objet(relatif), headers=_entetes(), timeout=DELAI) as rep:
        if rep.status_code == 404 or (rep.status_code == 400 and 'not found' in rep.read().decode(errors='ignore').lower()):
            raise FileNotFoundError(relatif)
        _verifier(rep, 'téléchargement')
        with tmp.open('wb') as out:
            for bloc in rep.iter_bytes(1024 * 1024):
                out.write(bloc)
    tmp.replace(dest)


def supprimer(relatifs: list[str]) -> None:
    if not relatifs:
        return
    rep = httpx.request('DELETE', f'{_base()}/object/{get_settings().supabase_bucket}', headers=_entetes(),
                        json={'prefixes': [cle_distante(r) for r in relatifs]}, timeout=DELAI)
    if rep.status_code >= 400 and not _bucket_absent(rep):
        _verifier(rep, 'suppression')


def lister(prefixe: str) -> list[str]:
    """Toutes les clés sous un préfixe (parcourt les sous-dossiers)."""
    cles, a_voir = [], [cle_distante(prefixe).rstrip('/')]
    while a_voir:
        dossier = a_voir.pop()
        rep = httpx.post(f'{_base()}/object/list/{get_settings().supabase_bucket}', headers=_entetes(),
                         json={'prefix': dossier, 'limit': 1000, 'offset': 0}, timeout=DELAI)
        if _bucket_absent(rep):
            return []
        _verifier(rep, 'liste')
        for e in rep.json():
            chemin = f"{dossier}/{e['name']}"
            (a_voir if e.get('id') is None else cles).append(chemin)
    return cles


def url_televersement(relatif: str) -> str:
    """Lien signé pour que le navigateur envoie le fichier directement à Supabase (PUT)."""
    cle = quote(cle_distante(relatif))
    b = get_settings().supabase_bucket
    rep = _avec_bucket(lambda: httpx.post(f'{_base()}/object/upload/sign/{b}/{cle}', headers=_entetes(),
                                          timeout=DELAI))
    _verifier(rep, 'lien de dépôt')
    return _base() + rep.json()['url']


def url_lecture(relatif: str, secondes: int = 300) -> str:
    b = get_settings().supabase_bucket
    rep = httpx.post(f'{_base()}/object/sign/{b}/{quote(cle_distante(relatif))}', headers=_entetes(),
                     json={'expiresIn': secondes}, timeout=DELAI)
    _verifier(rep, 'lien de lecture')
    return _base() + rep.json()['signedURL']
