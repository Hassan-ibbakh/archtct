"""Abonnements : validation par l'administrateur, essai, offres, limites, paiements, expiration."""
from __future__ import annotations

import dataclasses
from datetime import date, datetime, timedelta, timezone

import pytest

from app.config import get_settings
from app.database import SessionLocal
from app.models import Abonnement
from app.services import abonnement as service
from tests.conftest import nouveau_compte

ADMIN = 'admin-metrixia@exemple.ma'


@pytest.fixture
def controle(client, monkeypatch):
    """Contrôle des abonnements actif, un compte administrateur."""
    # Le compte existe avant d'être déclaré administrateur (une adresse déclarée sans compte est réservée).
    r = client.post('/api/auth/inscription', json={'email': ADMIN, 'mot_de_passe': 'motdepasseadmin',
                                                   'nom': 'Admin', 'entreprise': 'M2N Link Solutions'})
    if r.status_code == 409:
        r = client.post('/api/auth/connexion', json={'email': ADMIN, 'mot_de_passe': 'motdepasseadmin'})
    s = get_settings()
    monkeypatch.setattr(s, 'controle_abonnements', True)
    monkeypatch.setattr(s, 'admins', f' {ADMIN.upper()} , autre@exemple.ma')
    return {'Authorization': f"Bearer {r.json()['access_token']}"}


def _entreprise_id(client, auth):
    return client.get('/api/auth/moi', headers=auth).json()['entreprise_id']


def _etat(client, auth):
    return client.get('/api/abonnement', headers=auth).json()['etat']


def test_ajouter_mois():
    d = datetime(2027, 1, 31, 10, tzinfo=timezone.utc)
    assert service.ajouter_mois(d, 1) == datetime(2027, 2, 28, 10, tzinfo=timezone.utc)
    assert service.ajouter_mois(d, 12) == datetime(2028, 1, 31, 10, tzinfo=timezone.utc)
    assert service.ajouter_mois(datetime(2027, 11, 15), 3) == datetime(2028, 2, 15)


def test_offres_publiques(client):
    r = client.get('/api/offres').json()
    assert r['tva'] == 0.2 and {o['code'] for o in r['offres']} == {'metreur', 'entreprise', 'bet'}
    assert r['essai']['pages_par_mois'] > 0


def test_inscription_en_attente_consultation_seule(client, controle):
    auth = nouveau_compte(client, 'BTP En attente')
    e = _etat(client, auth)
    assert e['statut'] == 'en_attente' and e['acces'] is False and 'validation' in e['message']
    assert client.get('/api/auth/moi', headers=auth).json()['admin'] is False
    # Consultation autorisée, création refusée (402 : abonnement requis).
    assert client.get('/api/projets', headers=auth).status_code == 200
    assert client.get('/api/bpu', headers=auth).status_code == 200
    r = client.post('/api/projets', json={'nom': 'Refusé'}, headers=auth)
    assert r.status_code == 402 and 'validation' in r.json()['detail']
    assert client.put('/api/bpu', json={'prix': {}}, headers=auth).status_code == 402


def test_administration_reservee(client, controle):
    auth = nouveau_compte(client)
    assert client.get('/api/admin/entreprises', headers=auth).status_code == 404
    assert client.post('/api/admin/entreprises/1/essai', json={}, headers=auth).status_code == 404
    assert client.get('/api/auth/moi', headers=controle).json()['admin'] is True


def test_admin_sans_limite(client, controle):
    # L'administrateur utilise l'application sans abonnement ni limite.
    assert client.post('/api/projets', json={'nom': 'Projet admin'}, headers=controle).status_code == 201


def test_essai_puis_limites(client, controle, monkeypatch, plan_vectoriel):
    auth = nouveau_compte(client, 'BTP Essai')
    eid = _entreprise_id(client, auth)
    liste = client.get('/api/admin/entreprises', headers=controle).json()
    ligne = next(x for x in liste['entreprises'] if x['id'] == eid)
    assert ligne['etat']['statut'] == 'en_attente' and ligne['utilisateur']['nom'] == 'Métreur'
    assert liste['indicateurs']['a_valider'] >= 1

    r = client.post(f'/api/admin/entreprises/{eid}/essai', json={'jours': 14}, headers=controle)
    assert r.status_code == 200 and r.json()['etat']['statut'] == 'essai'
    e = _etat(client, auth)
    assert e['acces'] and e['jours_restants'] == 14 and e['projets_max'] == 3

    # Limite de projets de l'essai (3).
    ids = [client.post('/api/projets', json={'nom': f'P{i}'}, headers=auth).json()['id'] for i in range(3)]
    r = client.post('/api/projets', json={'nom': 'P4'}, headers=auth)
    assert r.status_code == 402 and '3 projets' in r.json()['detail']

    # Quota de pages : 5 pages par mois pour ce test ; le plan d'essai en compte 4.
    monkeypatch.setattr(service, 'ESSAI', dataclasses.replace(service.ESSAI, pages_par_mois=5))
    with open(plan_vectoriel, 'rb') as f:
        assert client.post(f'/api/projets/{ids[0]}/documents', headers=auth,
                           files=[('fichiers', ('plan.pdf', f, 'application/pdf'))]).status_code == 201
    assert client.post(f'/api/projets/{ids[0]}/analyses', headers=auth).status_code == 202
    r = client.post(f'/api/projets/{ids[0]}/analyses', headers=auth)
    assert r.status_code == 402 and '5 par mois, dont 4' in r.json()['detail']
    assert _etat(client, auth)['pages_mois'] == 4
    # Supprimer le projet ne rend pas les pages consommées.
    assert client.delete(f'/api/projets/{ids[0]}', headers=auth).status_code == 204
    assert _etat(client, auth)['pages_mois'] == 4


def test_activation_paiement_renouvellement_expiration(client, controle):
    auth = nouveau_compte(client, 'BTP Abonné')
    eid = _entreprise_id(client, auth)
    paiement = {'montant_ttc': 588, 'mode': 'virement', 'date_paiement': date.today().isoformat(),
                'reference': 'VIR-001', 'numero_facture': 'F-2027-001'}
    assert client.post(f'/api/admin/entreprises/{eid}/activer', headers=controle,
                       json={'offre': 'inconnue', 'periodicite': 'mensuel'}).status_code == 422
    r = client.post(f'/api/admin/entreprises/{eid}/activer', headers=controle,
                    json={'offre': 'metreur', 'periodicite': 'mensuel', 'paiement': paiement})
    assert r.status_code == 200
    fin1 = datetime.fromisoformat(r.json()['etat']['fin'])
    assert 28 <= (fin1 - datetime.now(timezone.utc)).days <= 31

    # Renouvellement : la nouvelle période part de la fin de la précédente.
    r = client.post(f'/api/admin/entreprises/{eid}/activer', headers=controle,
                    json={'offre': 'metreur', 'periodicite': 'annuel'})
    fin2 = datetime.fromisoformat(r.json()['etat']['fin'])
    assert fin2 == service.ajouter_mois(fin1, 12)

    a = client.get('/api/abonnement', headers=auth).json()
    assert a['etat']['statut'] == 'actif' and a['etat']['nom_offre'] == 'Métreur' and a['etat']['projets_max'] == 15
    assert [p['numero_facture'] for p in a['paiements']] == ['F-2027-001'] and a['paiements'][0]['montant_ttc'] == 588
    assert client.post('/api/projets', json={'nom': 'Chantier'}, headers=auth).status_code == 201

    # Échéance passée : expiré, consultation seule.
    with SessionLocal() as db:
        ab = db.query(Abonnement).filter_by(entreprise_id=eid).one()
        ab.fin = datetime.now(timezone.utc) - timedelta(days=1)
        db.commit()
    e = _etat(client, auth)
    assert e['statut'] == 'expire' and e['acces'] is False and e['nom_offre'] == 'Métreur'
    assert client.get('/api/projets', headers=auth).status_code == 200
    r = client.post('/api/projets', json={'nom': 'Refusé'}, headers=auth)
    assert r.status_code == 402 and 'expiré' in r.json()['detail']

    # Réactivation après expiration : nouvelle période à partir d'aujourd'hui.
    r = client.post(f'/api/admin/entreprises/{eid}/activer', headers=controle,
                    json={'offre': 'entreprise', 'periodicite': 'mensuel'})
    fin3 = datetime.fromisoformat(r.json()['etat']['fin'])
    assert 28 <= (fin3 - datetime.now(timezone.utc)).days <= 31 and r.json()['etat']['projets_max'] == 60


def test_suspension(client, controle):
    auth = nouveau_compte(client, 'BTP Suspendu')
    eid = _entreprise_id(client, auth)
    client.post(f'/api/admin/entreprises/{eid}/activer', headers=controle, json={'offre': 'bet', 'periodicite': 'mensuel'})
    r = client.post(f'/api/admin/entreprises/{eid}/suspendre', headers=controle, json={'motif': 'Facture impayée'})
    assert r.json()['etat']['statut'] == 'suspendu'
    e = _etat(client, auth)
    assert e['acces'] is False and e['motif_suspension'] == 'Facture impayée'
    assert client.post('/api/projets', json={'nom': 'X'}, headers=auth).status_code == 402
    r = client.post(f'/api/admin/entreprises/{eid}/reactiver', headers=controle)
    assert r.json()['etat']['statut'] == 'actif' and r.json()['etat']['projets_max'] is None
    assert client.post(f'/api/admin/entreprises/{eid}/reactiver', headers=controle).status_code == 409
    assert client.post('/api/projets', json={'nom': 'X'}, headers=auth).status_code == 201


def test_paiement_supprime_et_detail(client, controle):
    auth = nouveau_compte(client, 'BTP Détail')
    eid = _entreprise_id(client, auth)
    r = client.post(f'/api/admin/entreprises/{eid}/activer', headers=controle, json={
        'offre': 'entreprise', 'periodicite': 'annuel',
        'paiement': {'montant_ttc': 11880, 'mode': 'cheque', 'date_paiement': '2027-01-05'}})
    d = r.json()
    assert d['paiements'][0]['mode'] == 'cheque' and d['paiements'][0]['nom_offre'] == 'Entreprise BTP'
    pid = d['paiements'][0]['id']
    assert client.delete(f'/api/admin/paiements/{pid}', headers=controle).status_code == 204
    assert client.get(f'/api/admin/entreprises/{eid}', headers=controle).json()['paiements'] == []
    assert client.get('/api/admin/entreprises/999999', headers=controle).status_code == 404


def test_entreprise_admin_hors_indicateurs(client, controle):
    eid = _entreprise_id(client, controle)
    liste = client.get('/api/admin/entreprises', headers=controle).json()
    ligne = next(x for x in liste['entreprises'] if x['id'] == eid)
    assert ligne['admin'] is True and ligne['etat']['statut'] == 'en_attente'
    a_valider = sum(x['etat']['statut'] == 'en_attente' and not x['admin'] for x in liste['entreprises'])
    assert liste['indicateurs']['a_valider'] == a_valider
    # Pour l'administrateur, la page « Mon abonnement » signale qu'aucune limite ne s'applique.
    assert client.get('/api/abonnement', headers=controle).json()['controle'] is False


def test_tableau_de_bord(client, controle):
    auth = nouveau_compte(client, 'BTP Tableau')
    eid = _entreprise_id(client, auth)
    assert client.get('/api/admin/tableau-de-bord', headers=auth).status_code == 404
    avant = client.get('/api/admin/tableau-de-bord', headers=controle).json()
    assert len(avant['revenus']) == 12 and avant['revenus'][-1]['mois'] == service.mois_courant()
    assert any(x['id'] == eid for x in avant['a_valider'])

    client.post(f'/api/admin/entreprises/{eid}/activer', headers=controle, json={
        'offre': 'entreprise', 'periodicite': 'annuel',
        'paiement': {'montant_ttc': 11880, 'mode': 'virement', 'date_paiement': date.today().isoformat()}})
    t = client.get('/api/admin/tableau-de-bord', headers=controle).json()
    k = t['indicateurs']
    assert k['encaisse_mois_ttc'] - avant['indicateurs']['encaisse_mois_ttc'] == 11880
    assert t['revenus'][-1]['montant_ttc'] - avant['revenus'][-1]['montant_ttc'] == 11880
    # Abonnement annuel : 9 900 DH HT / 12 de revenu mensuel récurrent.
    assert round(k['revenu_mensuel_ht'] - avant['indicateurs']['revenu_mensuel_ht'], 2) == 825
    assert t['statuts']['actif'] == avant['statuts']['actif'] + 1
    assert next(o for o in t['offres'] if o['code'] == 'entreprise')['abonnes'] >= 1
    assert not any(x['id'] == eid for x in t['a_valider'])
    assert t['derniers_paiements'][0]['entreprise'] == 'BTP Tableau'
    # L'entreprise de l'administrateur n'est pas comptée parmi les clients.
    admin_eid = _entreprise_id(client, controle)
    assert all(x['id'] != admin_eid for x in t['inscriptions'] + t['a_valider'])
    assert k['clients'] == sum(t['statuts'].values())
