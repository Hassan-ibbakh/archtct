"""Stockage Supabase simulé en mémoire : dépôt direct, cache local, suppression, analyses bloquées.

Le module app.stockage_distant (appels REST réels) est remplacé par un faux bucket : on vérifie ici
la logique de l'API ; les appels réels sont vérifiés sur un vrai projet Supabase.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from app import stockage_distant, storage
from app.database import SessionLocal
from app.models import Analyse
from tests.conftest import nouveau_compte


@pytest.fixture
def bucket(monkeypatch):
    objets: dict[str, bytes] = {}

    def telecharger(relatif, dest):
        cle = stockage_distant.cle_distante(relatif)
        if cle not in objets:
            raise FileNotFoundError(relatif)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(objets[cle])

    monkeypatch.setattr(stockage_distant, 'actif', lambda: True)
    monkeypatch.setattr(stockage_distant, 'envoyer',
                        lambda relatif, chemin: objets.__setitem__(stockage_distant.cle_distante(relatif), chemin.read_bytes()))
    monkeypatch.setattr(stockage_distant, 'telecharger', telecharger)
    monkeypatch.setattr(stockage_distant, 'supprimer',
                        lambda relatifs: [objets.pop(stockage_distant.cle_distante(r), None) for r in relatifs])
    monkeypatch.setattr(stockage_distant, 'lister',
                        lambda prefixe: [k for k in objets if k.startswith(stockage_distant.cle_distante(prefixe) + '/')])
    monkeypatch.setattr(stockage_distant, 'url_televersement', lambda relatif: 'https://supabase.test/upload?token=x')
    monkeypatch.setattr(stockage_distant, 'url_lecture', lambda relatif, secondes=300: 'https://supabase.test/lire?token=y')
    return objets


def _vider_cache(chemin):
    p = storage.chemin_absolu(chemin)
    p.unlink()
    p.parent.rmdir()


def test_cle_distante_ascii():
    assert stockage_distant.cle_distante('projets/1/ab/Plan béton n°2 (Agadir).pdf') == 'projets/1/ab/Plan_beton_n2_(Agadir).pdf'


def test_depot_direct_complet(client, bucket, plan_vectoriel):
    h = nouveau_compte(client, 'Supabase SARL')
    assert client.get('/api/sante').json()['televersement_direct'] is True
    pid = client.post('/api/projets', json={'nom': 'Projet Supabase'}, headers=h).json()['id']

    # 1. lien signé
    r = client.post(f'/api/projets/{pid}/documents/televersements',
                    json={'nom': 'Plans fondation é.pdf', 'taille': plan_vectoriel.stat().st_size}, headers=h)
    assert r.status_code == 201, r.text
    chemin = r.json()['chemin']
    assert chemin.startswith(f'projets/{pid}/') and chemin.endswith('/Plans fondation é.pdf')
    # 2. le navigateur envoie le fichier à Supabase (simulé)
    bucket[stockage_distant.cle_distante(chemin)] = plan_vectoriel.read_bytes()
    # 3. confirmation : contrôle et enregistrement
    r = client.post(f'/api/projets/{pid}/documents/confirmer', json={'chemin': chemin}, headers=h)
    assert r.status_code == 201, r.text
    doc = r.json()
    assert doc['nom'] == 'Plans fondation é.pdf' and doc['nb_pages'] == 4
    assert client.post(f'/api/projets/{pid}/documents/confirmer', json={'chemin': chemin}, headers=h).status_code == 409

    # cache local effacé (nouvelle instance serverless) : le plan est retéléchargé depuis Supabase
    _vider_cache(chemin)
    assert client.get(f"/api/documents/{doc['id']}/pages/1.png?largeur=300", headers=h).status_code == 200
    _vider_cache(chemin)
    r = client.post(f'/api/projets/{pid}/analyses', headers=h)
    assert r.status_code == 202
    a = client.get(f'/api/projets/{pid}/analyses/derniere', headers=h).json()
    assert a['statut'] == 'terminee', a
    sem = client.get(f'/api/projets/{pid}/analyse', headers=h).json()['semelles']
    assert [s['fichier'] if 'fichier' in s else s['source'].split(' p.')[0] for s in sem][0] == 'Plans fondation é.pdf'

    # téléchargement : redirection vers un lien signé
    r = client.get(f"/api/documents/{doc['id']}/fichier", headers=h, follow_redirects=False)
    assert r.status_code == 307 and r.headers['location'].startswith('https://supabase.test/lire')

    # suppression du document : aussi dans Supabase
    assert client.delete(f"/api/documents/{doc['id']}", headers=h).status_code == 204
    assert stockage_distant.cle_distante(chemin) not in bucket


def test_depot_direct_refuse(client, bucket):
    h = nouveau_compte(client, 'Refus SARL')
    autre = nouveau_compte(client, 'Autre SARL')
    pid = client.post('/api/projets', json={'nom': 'P'}, headers=h).json()['id']
    url = f'/api/projets/{pid}/documents/televersements'
    assert client.post(url, json={'nom': 'virus.exe', 'taille': 10}, headers=h).status_code == 415
    assert client.post(url, json={'nom': 'gros.pdf', 'taille': 60 * 1024 * 1024}, headers=h).status_code == 413
    assert client.post(url, json={'nom': 'a.pdf', 'taille': 10}, headers=autre).status_code == 404   # autre entreprise

    chemin = client.post(url, json={'nom': 'faux.pdf', 'taille': 10}, headers=h).json()['chemin']
    conf = f'/api/projets/{pid}/documents/confirmer'
    # fichier jamais envoyé
    assert client.post(conf, json={'chemin': chemin}, headers=h).status_code == 404
    # contenu qui n'est pas un PDF : refusé et effacé du bucket
    bucket[stockage_distant.cle_distante(chemin)] = b'MZ pas un pdf'
    assert client.post(conf, json={'chemin': chemin}, headers=h).status_code == 415
    assert stockage_distant.cle_distante(chemin) not in bucket
    # chemin d'un autre projet ou fabriqué
    for faux in ('projets/999/' + 'a' * 32 + '/x.pdf', f'projets/{pid}/../../etc/passwd', 'x'):
        assert client.post(conf, json={'chemin': faux}, headers=h).status_code == 400


def test_depot_classique_et_suppression_projet(client, bucket, plan_vectoriel):
    h = nouveau_compte(client, 'Classique SARL')
    pid = client.post('/api/projets', json={'nom': 'P'}, headers=h).json()['id']
    with plan_vectoriel.open('rb') as f:
        r = client.post(f'/api/projets/{pid}/documents', files=[('fichiers', ('a.pdf', f, 'application/pdf'))], headers=h)
    assert r.status_code == 201
    assert any(k.startswith(f'projets/{pid}/') for k in bucket)      # envoyé aussi dans Supabase
    assert client.delete(f'/api/projets/{pid}', headers=h).status_code == 204
    assert not any(k.startswith(f'projets/{pid}/') for k in bucket)


def test_analyse_bloquee_expiree(client, plan_vectoriel):
    h = nouveau_compte(client, 'Bloquee SARL')
    pid = client.post('/api/projets', json={'nom': 'P'}, headers=h).json()['id']
    with plan_vectoriel.open('rb') as f:
        client.post(f'/api/projets/{pid}/documents', files=[('fichiers', ('a.pdf', f, 'application/pdf'))], headers=h)
    with SessionLocal() as db:   # analyse restée « en cours » : fonction arrêtée par la plateforme
        db.add(Analyse(projet_id=pid, statut='en_cours', message='…',
                       cree_le=datetime.now(timezone.utc) - timedelta(hours=2)))
        db.commit()
    a = client.get(f'/api/projets/{pid}/analyses/derniere', headers=h).json()
    assert a['statut'] == 'erreur' and 'relancez' in a['message']
    assert client.post(f'/api/projets/{pid}/analyses', headers=h).status_code == 202
