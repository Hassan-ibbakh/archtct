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
    """Base créée par create_all avant Alembic (schéma 0001 : ni « tentatives » ni coordonnées des entreprises) :
    marquée 0001 puis mise à jour."""
    moteur = base_temporaire('ancienne.db')
    with moteur.begin() as c:
        c.exec_driver_sql("CREATE TABLE entreprises (id INTEGER PRIMARY KEY, nom VARCHAR(200) NOT NULL, "
                          "bpu JSON NOT NULL, cree_le DATETIME NOT NULL)")
        c.exec_driver_sql("INSERT INTO entreprises VALUES (1, 'BTP Ancienne', '{}', '2025-01-01 00:00:00')")
    Base.metadata.create_all(moteur, tables=[t for t in Base.metadata.sorted_tables
                                             if t.name not in ('tentatives', 'entreprises')])
    database.preparer_base()
    with moteur.connect() as c:
        assert 'tentatives' in inspect(c).get_table_names()
        assert {'ice', 'adresse', 'ville', 'telephone'} <= {col['name'] for col in inspect(c).get_columns('entreprises')}
        assert c.exec_driver_sql('SELECT nom, ice FROM entreprises').all() == [('BTP Ancienne', '')]
        assert MigrationContext.configure(c).get_current_revision() == '0003'
    database.preparer_base()      # deuxième démarrage : rien à faire
