"""Environnement de test isolé : base SQLite et stockage temporaires, analyse exécutée dans la requête."""
from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

import pytest

_TMP = Path(tempfile.mkdtemp(prefix='metre_tests_'))
os.environ.update({
    'METRE_DATABASE_URL': f"sqlite:///{(_TMP / 'test.db').as_posix()}",
    'METRE_STOCKAGE_DIR': str(_TMP / 'fichiers'),
    'METRE_ANALYSE_SYNCHRONE': 'true',
    'METRE_SECRET_KEY': 'cle-de-test-suffisamment-longue-pour-hs256',
    # Les tests des autres fonctions n'ont pas d'abonnement à gérer ; test_abonnements.py le réactive.
    'METRE_CONTROLE_ABONNEMENTS': 'false',
})

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

EXEMPLES = Path(__file__).resolve().parents[2] / 'exemples'


@pytest.fixture(scope='session')
def client():
    with TestClient(app) as c:
        yield c
    shutil.rmtree(_TMP, ignore_errors=True)


_compteur = {'n': 0}


def nouveau_compte(client, entreprise='BTP Test'):
    _compteur['n'] += 1
    r = client.post('/api/auth/inscription', json={
        'email': f"user{_compteur['n']}@exemple.ma", 'mot_de_passe': 'motdepasse123',
        'nom': 'Métreur', 'entreprise': entreprise})
    assert r.status_code == 201, r.text
    return {'Authorization': f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def auth(client):
    return nouveau_compte(client)


@pytest.fixture
def plan_vectoriel():
    return EXEMPLES / 'PLANS_TEST_VECTORIEL.pdf'
