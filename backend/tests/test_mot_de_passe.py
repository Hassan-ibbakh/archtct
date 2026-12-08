"""Changement de mot de passe depuis « Mon compte » : mot de passe actuel exigé, autres sessions fermées,
tentatives limitées."""
from __future__ import annotations

from app.services import limites

EMAIL = 'mdp-changement@exemple.ma'


def _inscrire(client, email=EMAIL):
    r = client.post('/api/auth/inscription', json={'email': email, 'mot_de_passe': 'ancienmotdepasse',
                                                   'nom': 'Métreur', 'entreprise': 'BTP Compte'})
    assert r.status_code == 201, r.text
    return {'Authorization': f"Bearer {r.json()['access_token']}"}


def _changer(client, entetes, actuel, nouveau, ip='203.0.113.9'):
    return client.post('/api/auth/mot-de-passe', json={'actuel': actuel, 'nouveau': nouveau},
                       headers={**entetes, 'X-Real-IP': ip})


def _connexion(client, email, mdp):
    return client.post('/api/auth/connexion', json={'email': email, 'mot_de_passe': mdp})


def test_parcours(client):
    session = _inscrire(client)
    autre_session = {'Authorization': f"Bearer {_connexion(client, EMAIL, 'ancienmotdepasse').json()['access_token']}"}

    r = _changer(client, session, 'ancienmotdepasse', 'nouveaumotdepasse')
    assert r.status_code == 200, r.text
    nouvelle_session = {'Authorization': f"Bearer {r.json()['access_token']}"}

    # La session qui a fait le changement continue avec son nouveau jeton ; les autres sont fermées.
    assert client.get('/api/auth/moi', headers=nouvelle_session).status_code == 200
    assert client.get('/api/auth/moi', headers=session).status_code == 401
    assert client.get('/api/auth/moi', headers=autre_session).status_code == 401

    assert _connexion(client, EMAIL, 'ancienmotdepasse').status_code == 401
    assert _connexion(client, EMAIL, 'nouveaumotdepasse').status_code == 200


def test_refus(client):
    session = _inscrire(client, 'mdp-refus@exemple.ma')
    r = _changer(client, session, 'pas-le-bon', 'nouveaumotdepasse')
    # 400, pas 401 : l'interface ne doit pas fermer la session pour une simple faute de frappe.
    assert r.status_code == 400 and r.json()['detail'] == 'Mot de passe actuel incorrect.'
    r = _changer(client, session, 'ancienmotdepasse', 'ancienmotdepasse')
    assert r.status_code == 400 and 'différent' in r.json()['detail']
    r = _changer(client, session, 'ancienmotdepasse', 'court')
    assert r.status_code == 422 and r.json()['detail'] == 'Nouveau mot de passe : 8 caractères minimum'
    assert client.post('/api/auth/mot-de-passe', json={'actuel': 'x', 'nouveau': 'nouveaumotdepasse'}).status_code == 401
    # Rien n'a changé.
    assert _connexion(client, 'mdp-refus@exemple.ma', 'ancienmotdepasse').status_code == 200


def test_essais_limites(client):
    session = _inscrire(client, 'mdp-essais@exemple.ma')
    for _ in range(limites.ECHECS_MAX_PAR_COMPTE):
        assert _changer(client, session, 'devinette', 'nouveaumotdepasse').status_code == 400
    # Bloqué, même avec le bon mot de passe ; la connexion du compte l'est aussi (même compteur).
    r = _changer(client, session, 'ancienmotdepasse', 'nouveaumotdepasse')
    assert r.status_code == 429 and 'Retry-After' in r.headers
    assert _connexion(client, 'mdp-essais@exemple.ma', 'ancienmotdepasse').status_code == 429
