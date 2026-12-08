"""Environnement Alembic : schéma décrit par app.models, base de METRE_DATABASE_URL."""
from __future__ import annotations

from alembic import context

import app.models  # noqa: F401 — enregistre toutes les tables dans Base.metadata
from app.database import Base, engine

config = context.config


def _executer(connexion) -> None:
    context.configure(connection=connexion, target_metadata=Base.metadata, compare_type=True,
                      render_as_batch=connexion.dialect.name == 'sqlite')   # ALTER TABLE limité sous SQLite
    with context.begin_transaction():
        context.run_migrations()


# Connexion fournie par l'application (app.database.preparer_base), sinon celle de l'API.
connexion = config.attributes.get('connection')
if connexion is not None:
    _executer(connexion)
else:
    with engine.begin() as c:
        _executer(c)
