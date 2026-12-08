"""Sécurité : limite des tentatives de connexion, adresses administrateur réservées, erreurs en français,
en-têtes de sécurité, clé de signature exigée en production."""
from __future__ import annotations

from app.config import Settings, get_settings
from app.services import limites


def _inscrire(client, email):
    r = client.post('/api/auth/inscription', json={'email': email, 'mot_de_passe': 'bonmotdepasse',
                                                   'nom': 'Métreur', 'entreprise': 'BTP Sécurité'})
    assert r.status_code == 201, r.text


def _connexion(client, email, mdp, ip):
    return client.post('/api/auth/connexion', json={'email': email, 'mot_de_passe': mdp}, headers={'X-Real-IP': ip})


def test_blocage_apres_echecs_par_compte(client):
    _inscrire(client, 'cible@exemple.ma')
    ip = '198.51.100.1'
    for _ in range(limites.ECHECS_MAX_PAR_COMPTE):
        assert _connexion(client, 'cible@exemple.ma', 'mauvais-mdp', ip).status_code == 401
    # Compte bloqué, même avec le bon mot de passe et depuis une autre machine.
    r = _connexion(client, 'cible@exemple.ma', 'bonmotdepasse', '198.51.100.2')
    assert r.status_code == 429 and 'Réessayez dans 15 minutes' in r.json()['detail']
    assert int(r.headers['Retry-After']) == 15 * 60
    # Les autres comptes ne sont pas touchés.
    _inscrire(client, 'voisin@exemple.ma')
    assert _connexion(client, 'voisin@exemple.ma', 'bonmotdepasse', ip).status_code == 200


def test_connexion_reussie_remet_a_zero(client):
    _inscrire(client, 'distrait@exemple.ma')
    ip = '198.51.100.3'
    for _ in range(limites.ECHECS_MAX_PAR_COMPTE - 1):
        _connexion(client, 'distrait@exemple.ma', 'oubli', ip)
    assert _connexion(client, 'distrait@exemple.ma', 'bonmotdepasse', ip).status_code == 200
    for _ in range(limites.ECHECS_MAX_PAR_COMPTE - 1):
        assert _connexion(client, 'distrait@exemple.ma', 'oubli', ip).status_code == 401
    assert _connexion(client, 'distrait@exemple.ma', 'bonmotdepasse', ip).status_code == 200


def test_blocage_par_adresse_ip(client, monkeypatch):
    monkeypatch.setattr(limites, 'ECHECS_MAX_PAR_ADRESSE_IP', 3)
    ip = '198.51.100.4'
    for i in range(3):
        assert _connexion(client, f'inconnu{i}@exemple.ma', 'mauvais-mdp', ip).status_code == 401
    assert _connexion(client, 'encore-un@exemple.ma', 'mauvais-mdp', ip).status_code == 429
    assert _connexion(client, 'encore-un@exemple.ma', 'mauvais-mdp', '198.51.100.5').status_code == 401


def test_adresse_administrateur_reservee(client, monkeypatch):
    monkeypatch.setattr(get_settings(), 'admins', 'futur-admin@exemple.ma')
    r = client.post('/api/auth/inscription', json={'email': 'Futur-Admin@exemple.ma', 'mot_de_passe': 'bonmotdepasse',
                                                   'nom': 'Intrus', 'entreprise': 'X'})
    assert r.status_code == 403 and 'réservée' in r.json()['detail']


def test_erreurs_de_saisie_en_francais(client):
    def detail(corps):
        r = client.post('/api/auth/inscription', json=corps)
        assert r.status_code == 422
        return r.json()['detail']

    base = {'email': 'saisie@exemple.ma', 'mot_de_passe': 'bonmotdepasse', 'nom': 'A', 'entreprise': 'B'}
    assert detail({**base, 'email': 'pas-une-adresse'}) == 'E-mail : adresse e-mail invalide'
    assert detail({**base, 'mot_de_passe': 'court'}) == 'Mot de passe : 8 caractères minimum'
    assert detail({**base, 'nom': ''}) == 'Nom : 1 caractère minimum'
    assert detail({k: v for k, v in base.items() if k != 'entreprise'}) == 'Entreprise : obligatoire'
    assert 'Value error' not in detail({**base, 'email': 'x'})


def test_entetes_de_securite(client):
    r = client.get('/api/sante')
    assert r.headers['X-Content-Type-Options'] == 'nosniff' and r.headers['X-Frame-Options'] == 'DENY'
    assert 'Content-Security-Policy' not in r.headers
    page = client.get('/projets')
    assert "frame-ancestors 'none'" in page.headers['Content-Security-Policy']


def test_cle_secrete_exigee_en_production(monkeypatch):
    monkeypatch.delenv('VERCEL', raising=False)
    dev = Settings(secret_key='dev-uniquement-a-changer-en-production', database_url='sqlite:///x.db')
    assert dev.cle_secrete_faible() and not dev.en_production()
    exemple = Settings(secret_key='remplacer-par-une-cle-aleatoire-de-48-caracteres-minimum',
                       database_url='postgresql+psycopg://u:p@h/db')
    assert exemple.cle_secrete_faible() and exemple.en_production()
    assert not Settings(secret_key='k' * 48).cle_secrete_faible()
    monkeypatch.setenv('VERCEL', '1')
    assert Settings(database_url='sqlite:////tmp/metre.db').en_production()
