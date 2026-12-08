"""« Mon compte » : nom, adresse e-mail (mot de passe exigé), coordonnées de l'entreprise."""
from __future__ import annotations

from app.config import get_settings


def _inscrire(client, email, entreprise='BTP Compte'):
    r = client.post('/api/auth/inscription', json={'email': email, 'mot_de_passe': 'motdepasse123',
                                                   'nom': 'Métreur', 'entreprise': entreprise})
    assert r.status_code == 201, r.text
    return {'Authorization': f"Bearer {r.json()['access_token']}"}


def _profil(client, entetes, **corps):
    return client.put('/api/compte/profil', json=corps, headers=entetes)


def test_lecture_et_coordonnees(client):
    s = _inscrire(client, 'compte-coord@exemple.ma', 'Bati Coord')
    r = client.get('/api/compte', headers=s)
    assert r.status_code == 200
    assert r.json()['entreprise'] == {'nom': 'Bati Coord', 'ice': '', 'adresse': '', 'ville': '', 'telephone': ''}

    r = client.put('/api/compte/entreprise', headers=s, json={
        'nom': '  Bati   Coord SARL ', 'ice': '001 234 567 000 089', 'adresse': '12, rue des Orangers',
        'ville': 'Agadir', 'telephone': '+212 6 12 34 56 78'})
    assert r.status_code == 200, r.text
    assert r.json() == {'nom': 'Bati Coord SARL', 'ice': '001234567000089', 'adresse': '12, rue des Orangers',
                        'ville': 'Agadir', 'telephone': '+212 6 12 34 56 78'}
    assert client.get('/api/auth/moi', headers=s).json()['entreprise'] == 'Bati Coord SARL'

    r = client.put('/api/compte/entreprise', headers=s, json={'nom': ' ', 'ice': '12', 'telephone': 'abc'})
    assert r.status_code == 422
    assert {e['champ'] for e in r.json()['erreurs']} == {'Nom', 'ICE', 'Téléphone'}


def test_nom_sans_mot_de_passe(client):
    s = _inscrire(client, 'compte-nom@exemple.ma')
    r = _profil(client, s, nom='  Karim Benali ', email='compte-nom@exemple.ma')
    assert r.status_code == 200 and r.json()['nom'] == 'Karim Benali'


def test_changement_d_adresse(client):
    s = _inscrire(client, 'compte-ancienne@exemple.ma')
    _inscrire(client, 'compte-prise@exemple.ma')
    nouvelle = {'nom': 'Métreur', 'email': 'Compte-Nouvelle@Exemple.ma'}

    assert _profil(client, s, **nouvelle).status_code == 400                                  # mot de passe absent
    r = _profil(client, s, **nouvelle, mot_de_passe='faux')
    assert r.status_code == 400 and r.json()['detail'] == 'Mot de passe incorrect.'
    r = _profil(client, s, nom='Métreur', email='compte-prise@exemple.ma', mot_de_passe='motdepasse123')
    assert r.status_code == 409

    r = _profil(client, s, **nouvelle, mot_de_passe='motdepasse123')
    assert r.status_code == 200 and r.json()['email'] == 'compte-nouvelle@exemple.ma'
    # La session continue ; on se connecte désormais avec la nouvelle adresse.
    assert client.get('/api/auth/moi', headers=s).status_code == 200
    connexion = {'mot_de_passe': 'motdepasse123'}
    assert client.post('/api/auth/connexion', json={'email': 'compte-ancienne@exemple.ma', **connexion}).status_code == 401
    assert client.post('/api/auth/connexion', json={'email': 'compte-nouvelle@exemple.ma', **connexion}).status_code == 200


def test_adresses_administrateur(client, monkeypatch):
    s = _inscrire(client, 'compte-client@exemple.ma')
    admin = _inscrire(client, 'compte-admin@exemple.ma')
    monkeypatch.setattr(get_settings(), 'admins', 'compte-admin@exemple.ma,compte-reservee@exemple.ma')
    # Un client ne prend pas une adresse réservée aux administrateurs.
    r = _profil(client, s, nom='Métreur', email='compte-reservee@exemple.ma', mot_de_passe='motdepasse123')
    assert r.status_code == 403
    # L'administrateur ne change pas d'adresse ici (ses droits y sont attachés), mais peut changer de nom.
    r = _profil(client, admin, nom='Métreur', email='autre-admin@exemple.ma', mot_de_passe='motdepasse123')
    assert r.status_code == 400 and 'METRE_ADMINS' in r.json()['detail']
    assert _profil(client, admin, nom='Admin', email='compte-admin@exemple.ma').status_code == 200


def test_sans_session(client):
    assert client.get('/api/compte').status_code == 401
    assert client.put('/api/compte/entreprise', json={'nom': 'X'}).status_code == 401
