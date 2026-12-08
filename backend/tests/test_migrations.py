"""Migrations Alembic : elles reproduisent exactement app.models, et reprennent une base créée avant Alembic."""
from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect

import app.database as database
from app.database import Base


@pytest.fixture
def base_temporaire(monkeypatch):
    """Fabrique de bases SQLite jetables, utilisées par preparer_base() à la place de la base des tests."""
    dossier = Path(tempfile.mkdtemp(prefix='metre_migrations_'))
    moteurs = []

    def creer(nom):
        moteur = create_engine(f"sqlite:///{(dossier / nom).as_posix()}")
        moteurs.append(moteur)
        monkeypatch.setattr(database, 'engine', moteur)
        return moteur
    yield creer
    for m in moteurs:
        m.dispose()
    shutil.rmtree(dossier, ignore_errors=True)


def test_migrations_conformes_aux_modeles(base_temporaire):
    moteur = base_temporaire('neuve.db')
    database.preparer_base()
    with moteur.connect() as c:
        ecarts = compare_metadata(MigrationContext.configure(c, opts={'compare_type': True}), Base.metadata)
    assert ecarts == [], f'Schéma des migrations différent de app.models : {ecarts}'


def test_base_anterieure_a_alembic(base_temporaire):
    """Base créée par create_all sans la table « tentatives » : marquée 0001 puis mise à jour."""
    moteur = base_temporaire('ancienne.db')
    Base.metadata.create_all(moteur, tables=[t for t in Base.metadata.sorted_tables if t.name != 'tentatives'])
    database.preparer_base()
    with moteur.connect() as c:
        assert 'tentatives' in inspect(c).get_table_names()
        assert MigrationContext.configure(c).get_current_revision() == '0002'
    database.preparer_base()      # deuxième démarrage : rien à faire
