"""Connexion SQLAlchemy et session par requête."""
from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

from sqlalchemy import create_engine, event, inspect
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.config import get_settings


class Base(DeclarativeBase):
    pass


def _creer_engine(url: str):
    if url.startswith('sqlite'):
        chemin = url.split('///', 1)[-1]
        if chemin and chemin != ':memory:':
            Path(chemin).parent.mkdir(parents=True, exist_ok=True)
        eng = create_engine(url, connect_args={'check_same_thread': False})

        @event.listens_for(eng, 'connect')
        def _sqlite_pragmas(conn, _record):
            cur = conn.cursor()
            cur.execute('PRAGMA foreign_keys=ON')
            cur.execute('PRAGMA journal_mode=WAL')   # lectures pendant l'écriture des analyses
            cur.close()
        return eng
    if os.environ.get('VERCEL'):
        # Serverless (Vercel) : pas de pool gardé entre deux requêtes ; le pooler Supabase
        # (port 6543, mode transaction) n'accepte pas les requêtes préparées côté serveur.
        return create_engine(url, poolclass=NullPool, connect_args={'prepare_threshold': None})
    return create_engine(url, pool_pre_ping=True)


engine = _creer_engine(get_settings().database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


BACKEND_DIR = Path(__file__).resolve().parent.parent
REVISION_INITIALE = '0001'        # schéma des bases créées avant Alembic (create_all)
_VERROU_MIGRATIONS = 724519        # verrou PostgreSQL : une seule instance migre à la fois


def preparer_base() -> None:
    """Met le schéma à jour (migrations Alembic de backend/migrations) ; sous PostgreSQL, active RLS.

    Une base créée avant Alembic est d'abord marquée à la révision initiale, puis mise à jour.
    Supabase expose le schéma public par son API REST avec une clé publique : RLS sans aucune règle
    y bloque tout accès. L'API se connecte en propriétaire des tables, non concerné par RLS.
    """
    from alembic import command
    from alembic.config import Config

    import app.models  # noqa: F401 — enregistre les tables dans Base.metadata, même hors de l'application

    config = Config()                  # backend/alembic.ini sert à la ligne de commande
    config.set_main_option('script_location', str(BACKEND_DIR / 'migrations'))
    postgres = engine.dialect.name == 'postgresql'
    # Une seule transaction : en serverless, plusieurs instances peuvent démarrer en même temps.
    with engine.begin() as conn:
        if postgres:
            conn.exec_driver_sql(f'SELECT pg_advisory_xact_lock({_VERROU_MIGRATIONS})')
        config.attributes['connection'] = conn
        tables = inspect(conn).get_table_names()
        if 'alembic_version' not in tables and 'entreprises' in tables:
            command.stamp(config, REVISION_INITIALE)
        command.upgrade(config, 'head')
        if postgres:
            for table in [*inspect(conn).get_table_names()]:
                conn.exec_driver_sql(f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY')


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
