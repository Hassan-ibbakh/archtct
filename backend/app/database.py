"""Connexion SQLAlchemy et session par requête."""
from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

from sqlalchemy import create_engine, event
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


def creer_tables() -> None:
    """Crée les tables manquantes. Sous PostgreSQL (Supabase), active aussi la sécurité par ligne (RLS).

    Supabase expose le schéma public par son API REST avec une clé publique : RLS sans aucune règle
    y bloque tout accès. L'API se connecte en propriétaire des tables, non concerné par RLS.
    """
    import app.models  # noqa: F401 — enregistre les tables dans Base.metadata, même hors de l'application
    Base.metadata.create_all(engine)
    if engine.dialect.name == 'postgresql':
        with engine.begin() as conn:
            for table in Base.metadata.sorted_tables:
                conn.exec_driver_sql(f'ALTER TABLE "{table.name}" ENABLE ROW LEVEL SECURITY')


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
