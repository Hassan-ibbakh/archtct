"""Mot de passe oublié : lien par e-mail, usage unique, sessions closes, réponses qui ne révèlent rien."""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from urllib.parse import unquote

import jwt
import pytest

from app import courriel
from app.config import get_settings
from app.routers import auth as routes_auth
from tests.conftest import nouveau_compte


@pytest.fixture
def boite(monkeypatch):
    """Envoi SMTP configuré, messages capturés au lieu d'être envoyés."""
    s = get_settings()
    monkeypatch.setattr(s, 'smtp_hote', 'smtp.exemple.ma')
    monkeypatch.setattr(s, 'email_expediteur', 'MÉTRIXIA <no-reply@exemple.ma>')
    monkeypatch.setattr(s, 'url_publique', 'https://metrixia.exemple.ma')
    routes_auth._dernieres_demandes.clear()
    envoyes = []
    monkeypatch.setattr(courriel, 'envoyer', lambda dest, sujet, texte, html_: envoyes.append(
        {'a': dest, 'sujet': sujet, 'texte': texte, 'html': html_}))
    return envoyes


def _compte(client, email):
    r = client.post('/api/auth/inscription', json={'email': email, 'mot_de_passe': 'ancienmotdepasse',
                                                   'nom': 'Métreur', 'entreprise': 'BTP Reinit'})
    assert r.status_code == 201
    return r.json()['access_token']


def _jeton_du_lien(message):
    lien = re.search(r'https://metrixia\.exemple\.ma/reinitialiser\?jeton=(\S+)', message['texte'])
    assert lien, message['texte']
    return unquote(lien.group(1))


def test_desactive_sans_smtp(client):
    assert client.get('/api/sante').json()['email_disponible'] is False
    r = client.post('/api/auth/mot-de-passe-oublie', json={'email': 'qui@exemple.ma'})
    assert r.status_code == 503


def test_parcours_complet(client, boite):
    assert client.get('/api/sante').json()['email_disponible'] is True
    ancienne_session = _compte(client, 'reinit@exemple.ma')

    # Adresse inconnue : même réponse, aucun e-mail.
    inconnue = client.post('/api/auth/mot-de-passe-oublie', json={'email': 'personne@exemple.ma'})
    connue = client.post('/api/auth/mot-de-passe-oublie', json={'email': 'Reinit@Exemple.ma'})
    assert inconnue.status_code == connue.status_code == 202
    assert inconnue.json() == connue.json()
    assert len(boite) == 1 and boite[0]['a'] == 'reinit@exemple.ma'
    assert 'MÉTRIXIA' in boite[0]['sujet'] and 'm2nlinksolutions.com' in boite[0]['html']

    # Deuxième demande dans la minute : pas de second e-mail (même réponse).
    assert client.post('/api/auth/mot-de-passe-oublie', json={'email': 'reinit@exemple.ma'}).status_code == 202
    assert len(boite) == 1

    jeton_lien = _jeton_du_lien(boite[0])
    # Le jeton du lien n'ouvre pas de session.
    assert client.get('/api/auth/moi', headers={'Authorization': f'Bearer {jeton_lien}'}).status_code == 401
    # Mot de passe trop court : refusé, le lien reste valable.
    assert client.post('/api/auth/reinitialiser', json={'jeton': jeton_lien, 'mot_de_passe': 'court'}).status_code == 422

    r = client.post('/api/auth/reinitialiser', json={'jeton': jeton_lien, 'mot_de_passe': 'nouveaumotdepasse'})
    assert r.status_code == 200
    nouvelle_session = r.json()['access_token']
    assert client.get('/api/auth/moi', headers={'Authorization': f'Bearer {nouvelle_session}'}).status_code == 200

    # L'ancienne session est close, le lien ne sert qu'une fois, l'ancien mot de passe ne marche plus.
    assert client.get('/api/auth/moi', headers={'Authorization': f'Bearer {ancienne_session}'}).status_code == 401
    r = client.post('/api/auth/reinitialiser', json={'jeton': jeton_lien, 'mot_de_passe': 'encoreunautre1'})
    assert r.status_code == 400 and 'invalide ou a expiré' in r.json()['detail']
    assert client.post('/api/auth/connexion', json={'email': 'reinit@exemple.ma',
                                                    'mot_de_passe': 'ancienmotdepasse'}).status_code == 401
    assert client.post('/api/auth/connexion', json={'email': 'reinit@exemple.ma',
                                                    'mot_de_passe': 'nouveaumotdepasse'}).status_code == 200


def test_liens_refuses(client, boite, monkeypatch):
    session = _compte(client, 'refus@exemple.ma')
    # Un jeton de session ne sert pas de lien de réinitialisation.
    assert client.post('/api/auth/reinitialiser', json={'jeton': session, 'mot_de_passe': 'nouveaumotdepasse'}).status_code == 400
    assert client.post('/api/auth/reinitialiser', json={'jeton': 'x' * 40, 'mot_de_passe': 'nouveaumotdepasse'}).status_code == 400
    # Lien expiré.
    monkeypatch.setattr(get_settings(), 'reinitialisation_minutes', -1)
    client.post('/api/auth/mot-de-passe-oublie', json={'email': 'refus@exemple.ma'})
    r = client.post('/api/auth/reinitialiser', json={'jeton': _jeton_du_lien(boite[-1]), 'mot_de_passe': 'nouveaumotdepasse'})
    assert r.status_code == 400


def test_echec_smtp_meme_reponse(client, monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, 'smtp_hote', 'smtp.exemple.ma')
    monkeypatch.setattr(s, 'email_expediteur', 'no-reply@exemple.ma')
    routes_auth._dernieres_demandes.clear()
    _compte(client, 'panne@exemple.ma')

    def panne(*_):
        raise courriel.ErreurEnvoi('serveur injoignable')
    monkeypatch.setattr(courriel, 'envoyer', panne)
    r = client.post('/api/auth/mot-de-passe-oublie', json={'email': 'panne@exemple.ma'})
    assert r.status_code == 202 and 'Si un compte' in r.json()['message']


def test_ancienne_session_sans_version_reste_valable(client):
    """Jetons émis avant cette mise à jour (sans « usage » ni « mdp ») : pas de déconnexion forcée."""
    auth = nouveau_compte(client)
    uid = client.get('/api/auth/moi', headers=auth).json()['id']
    ancien = jwt.encode({'sub': str(uid), 'exp': datetime.now(timezone.utc) + timedelta(hours=1)},
                        get_settings().secret_key, algorithm='HS256')
    assert client.get('/api/auth/moi', headers={'Authorization': f'Bearer {ancien}'}).status_code == 200


def test_envoi_smtp(monkeypatch):
    """Le message part en STARTTLS, avec authentification, en texte et en HTML."""
    s = get_settings()
    for k, v in {'smtp_hote': 'smtp.exemple.ma', 'smtp_port': 587, 'smtp_utilisateur': 'compte',
                 'smtp_mot_de_passe': 'secret', 'smtp_ssl': False,
                 'email_expediteur': 'MÉTRIXIA <no-reply@exemple.ma>'}.items():
        monkeypatch.setattr(s, k, v)
    appels = []

    class FauxSMTP:
        def __init__(self, hote, port, timeout):
            appels.append(('connexion', hote, port))
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def starttls(self, context): appels.append(('starttls',))
        def login(self, u, p): appels.append(('login', u))
        def send_message(self, msg): appels.append(('envoi', msg))
    monkeypatch.setattr(courriel.smtplib, 'SMTP', FauxSMTP)

    sujet, texte, html_ = courriel.message_reinitialisation('Métreur <b>', 'https://x.ma/reinitialiser?jeton=abc', 60)
    assert '&lt;b&gt;' in html_ and '<b>' not in html_.split('Bonjour')[1][:20]
    courriel.envoyer('dest@exemple.ma', sujet, texte, html_)
    assert [a[0] for a in appels] == ['connexion', 'starttls', 'login', 'envoi']
    msg = appels[-1][1]
    assert msg['To'] == 'dest@exemple.ma' and 'no-reply@exemple.ma' in msg['From']
    assert {p.get_content_type() for p in msg.iter_parts()} == {'text/plain', 'text/html'}
