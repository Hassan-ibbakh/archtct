"""Parcours complet de l'API sur le dossier BET d'essai (valeurs attendues : exemples/RESULTATS_ATTENDUS.txt)."""
from __future__ import annotations

import io
import zipfile

from tests.conftest import nouveau_compte


def _projet(client, auth, nom='Immeuble R+1'):
    r = client.post('/api/projets', json={'nom': nom}, headers=auth)
    assert r.status_code == 201, r.text
    return r.json()['id']


def _deposer(client, auth, pid, chemin):
    with open(chemin, 'rb') as f:
        r = client.post(f'/api/projets/{pid}/documents', headers=auth,
                        files=[('fichiers', (chemin.name, f, 'application/pdf'))])
    assert r.status_code == 201, r.text
    return r.json()


# ------------------------------------------------------------------ système
def test_sante(client):
    r = client.get('/api/sante')
    assert r.status_code == 200 and r.json()['statut'] == 'ok'


# ----------------------------------------------------------- authentification
def test_inscription_connexion_et_profil(client):
    r = client.post('/api/auth/inscription', json={'email': 'Chef@BTP.ma', 'mot_de_passe': 'unmotdepasse',
                                                   'nom': 'Chef', 'entreprise': 'BTP Atlas'})
    assert r.status_code == 201
    assert client.post('/api/auth/inscription', json={'email': 'chef@btp.ma', 'mot_de_passe': 'unmotdepasse',
                                                      'nom': 'X', 'entreprise': 'Y'}).status_code == 409
    assert client.post('/api/auth/connexion', json={'email': 'chef@btp.ma', 'mot_de_passe': 'mauvais!!'}).status_code == 401
    r = client.post('/api/auth/connexion', json={'email': 'chef@btp.ma', 'mot_de_passe': 'unmotdepasse'})
    assert r.status_code == 200
    moi = client.get('/api/auth/moi', headers={'Authorization': 'Bearer ' + r.json()['access_token']}).json()
    assert moi['email'] == 'chef@btp.ma' and moi['entreprise'] == 'BTP Atlas'


def test_validation_et_acces_refuse(client):
    assert client.post('/api/auth/inscription', json={'email': 'pas-un-email', 'mot_de_passe': 'unmotdepasse',
                                                      'nom': 'A', 'entreprise': 'B'}).status_code == 422
    assert client.post('/api/auth/inscription', json={'email': 'a@b.ma', 'mot_de_passe': 'court',
                                                      'nom': 'A', 'entreprise': 'B'}).status_code == 422
    assert client.get('/api/projets').status_code == 401
    assert client.get('/api/projets', headers={'Authorization': 'Bearer faux'}).status_code == 401


def test_referentiel(client, auth):
    r = client.get('/api/referentiel', headers=auth).json()
    assert len(r['postes']) == 13
    assert [c['cle'] for c in r['categories']][:2] == ['semelles', 'longrines']
    assert any(p['cle'] == 'proprete_epaisseur' for p in r['parametres'])


# ------------------------------------------------------- parcours complet
def test_parcours_complet(client, auth, plan_vectoriel):
    pid = _projet(client, auth)
    docs = _deposer(client, auth, pid, plan_vectoriel)
    assert docs[0]['nb_pages'] == 4

    # Visionneuse : rendu PNG d'une page
    r = client.get(f"/api/documents/{docs[0]['id']}/pages/2.png?largeur=600", headers=auth)
    assert r.status_code == 200 and r.content.startswith(b'\x89PNG')
    assert client.get(f"/api/documents/{docs[0]['id']}/pages/9.png", headers=auth).status_code == 404

    # Analyse (synchrone en test)
    a = client.post(f'/api/projets/{pid}/analyses', headers=auth)
    assert a.status_code == 202
    derniere = client.get(f'/api/projets/{pid}/analyses/derniere', headers=auth).json()
    assert derniere['statut'] == 'terminee' and derniere['pages_traitees'] == 4
    res = client.get(f'/api/projets/{pid}/analyse', headers=auth).json()
    sem = {s['repere']: s for s in res['semelles']}
    assert {k: sem[k]['comptage_graphique'] for k in sem} == {'S1': 6, 'S2': 6, 'S3': 2, 'S4': 2}
    assert [q['quantite'] for q in res['quantites_lues'] if q['poste'] == 'Acier HA'] == [2457.0]

    # Métré assisté : reprise des semelles lues
    r = client.post(f'/api/projets/{pid}/metre/reprendre-semelles', headers=auth).json()
    assert r['ajoutees'] == 4
    assert r['calcul']['postes']['Béton semelles et radiers']['quantite'] == 14.04
    # Deuxième reprise : rien n'est écrasé ni dupliqué
    assert client.post(f'/api/projets/{pid}/metre/reprendre-semelles', headers=auth).json()['ajoutees'] == 0

    # Saisie : paramètres de propreté + une longrine + une ligne invalide (signalée, jamais comptée à 0)
    metre = r['donnees']
    metre['parametres'] = {'proprete_epaisseur': '0,10', 'proprete_debord': '0,05'}
    metre['longrines'] = [{'repere': 'LG1', 'nombre': '24', 'longueur': '4,1', 'b': '0,25', 'h': '0,40'},
                          {'repere': 'LG2', 'nombre': 'deux', 'longueur': '4', 'b': '0,25', 'h': '0,40'}]
    metre['champ_inconnu'] = 'ignoré'
    r = client.put(f'/api/projets/{pid}/metre', json={'donnees': metre}, headers=auth).json()
    assert 'champ_inconnu' not in r['donnees']
    assert r['calcul']['postes']['Béton longrines']['quantite'] == round(24 * 4.1 * 0.25 * 0.40, 3)
    assert any(e['ligne'] == 2 for e in r['calcul']['erreurs'])
    assert r['calcul']['postes']['Béton de propreté']['quantite'] is not None

    # BPU de l'entreprise : poste inconnu et prix négatif ignorés
    r = client.put('/api/bpu', headers=auth, json={'prix': {'Béton semelles et radiers': 1200, 'Acier HA': 14,
                                                            'Poste inventé': 5, 'Béton poteaux': -3}}).json()
    assert r['prix'] == {'Béton semelles et radiers': 1200.0, 'Acier HA': 14.0}

    # DQE : quantités du métré + prix ; aucun total projet tant que les 13 postes ne sont pas chiffrés
    d = client.get(f'/api/projets/{pid}/dqe', headers=auth).json()
    lignes = {l['designation']: l for l in d['lignes']}
    assert lignes['Béton semelles et radiers']['montant'] == round(14.04 * 1200, 2)
    assert lignes['Béton semelles et radiers']['mode'] == 'assiste'
    assert lignes['Acier HA']['montant'] == 2457 * 14
    assert d['resume']['complet'] is False and d['resume']['total_si_complet'] is None

    # Audit et export Excel
    au = client.get(f'/api/projets/{pid}/audit', headers=auth).json()
    assert len(au['lignes']) == 13 and au['total_projet'] is None and 'AUDIT' in au['texte']
    x = client.get(f'/api/projets/{pid}/export.xlsx', headers=auth)
    assert x.status_code == 200 and 'spreadsheetml' in x.headers['content-type']
    noms = zipfile.ZipFile(io.BytesIO(x.content)).namelist()
    assert any(n.startswith('xl/worksheets/') for n in noms)

    # Liste des projets
    p = client.get('/api/projets', headers=auth).json()
    assert any(x['id'] == pid and x['nb_documents'] == 1 and x['derniere_analyse'] == 'terminee' for x in p)


# --------------------------------------------------- dépôts refusés
def test_depot_refuse(client, auth):
    pid = _projet(client, auth)
    # Extension .pdf mais contenu d'exécutable : refusé sur la signature du fichier
    r = client.post(f'/api/projets/{pid}/documents', headers=auth,
                    files=[('fichiers', ('plan.pdf', b'MZ ceci est un executable'))])
    assert r.status_code == 415
    r = client.post(f'/api/projets/{pid}/documents', headers=auth, files=[('fichiers', ('notes.txt', b'bonjour'))])
    assert r.status_code == 415
    assert client.get(f'/api/projets/{pid}/documents', headers=auth).json() == []
    assert client.post(f'/api/projets/{pid}/analyses', headers=auth).status_code == 400


# --------------------------------------------- isolation entre entreprises
def test_isolation_entre_entreprises(client, plan_vectoriel):
    a = nouveau_compte(client, 'Entreprise A')
    b = nouveau_compte(client, 'Entreprise B')
    pid = _projet(client, a, 'Projet confidentiel')
    doc = _deposer(client, a, pid, plan_vectoriel)[0]
    client.put('/api/bpu', headers=a, json={'prix': {'Acier HA': 15}})
    for url in (f'/api/projets/{pid}', f'/api/projets/{pid}/documents', f'/api/projets/{pid}/dqe',
                f'/api/projets/{pid}/metre', f'/api/projets/{pid}/export.xlsx',
                f"/api/documents/{doc['id']}/fichier", f"/api/documents/{doc['id']}/pages/1.png"):
        assert client.get(url, headers=b).status_code == 404, url
    assert client.delete(f'/api/projets/{pid}', headers=b).status_code == 404
    assert client.get('/api/projets', headers=b).json() == []
    assert client.get('/api/bpu', headers=b).json()['prix'] == {}


# ------------------------------------------------------------ suppression
def test_suppression(client, auth, plan_vectoriel):
    from app import storage
    pid = _projet(client, auth)
    doc = _deposer(client, auth, pid, plan_vectoriel)[0]
    dossier = storage.racine() / 'projets' / str(pid)
    assert dossier.exists()
    assert client.delete(f"/api/documents/{doc['id']}", headers=auth).status_code == 204
    assert client.get(f'/api/projets/{pid}/documents', headers=auth).json() == []
    _deposer(client, auth, pid, plan_vectoriel)
    assert client.delete(f'/api/projets/{pid}', headers=auth).status_code == 204
    assert not dossier.exists()
    assert client.get(f'/api/projets/{pid}', headers=auth).status_code == 404
