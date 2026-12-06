"""Modèle de données : entreprises (isolement des données), utilisateurs, projets, plans, analyses."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def maintenant() -> datetime:
    return datetime.now(timezone.utc)


class Entreprise(Base):
    __tablename__ = 'entreprises'
    id: Mapped[int] = mapped_column(primary_key=True)
    nom: Mapped[str] = mapped_column(String(200))
    # Bordereau des prix unitaires de l'entreprise : {poste: prix en DH}. Aucun prix prérempli.
    bpu: Mapped[dict] = mapped_column(JSON, default=dict)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=maintenant)

    utilisateurs: Mapped[list[Utilisateur]] = relationship(back_populates='entreprise')


class Utilisateur(Base):
    __tablename__ = 'utilisateurs'
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    nom: Mapped[str] = mapped_column(String(200))
    mot_de_passe_hash: Mapped[str] = mapped_column(String(100))
    entreprise_id: Mapped[int] = mapped_column(ForeignKey('entreprises.id', ondelete='CASCADE'), index=True)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=maintenant)

    entreprise: Mapped[Entreprise] = relationship(back_populates='utilisateurs')


class Projet(Base):
    __tablename__ = 'projets'
    id: Mapped[int] = mapped_column(primary_key=True)
    entreprise_id: Mapped[int] = mapped_column(ForeignKey('entreprises.id', ondelete='CASCADE'), index=True)
    nom: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default='')
    # Métré assisté (structure de agent_metre.calcul.metre_assiste.donnees_vides()).
    metre: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=maintenant)
    modifie_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=maintenant, onupdate=maintenant)

    documents: Mapped[list[Document]] = relationship(back_populates='projet', cascade='all, delete-orphan',
                                                     order_by='Document.id')
    analyses: Mapped[list[Analyse]] = relationship(back_populates='projet', cascade='all, delete-orphan',
                                                   order_by='Analyse.id')


class Document(Base):
    __tablename__ = 'documents'
    id: Mapped[int] = mapped_column(primary_key=True)
    projet_id: Mapped[int] = mapped_column(ForeignKey('projets.id', ondelete='CASCADE'), index=True)
    nom: Mapped[str] = mapped_column(String(255))
    # Chemin relatif au dossier de stockage.
    chemin: Mapped[str] = mapped_column(String(500))
    taille: Mapped[int] = mapped_column(Integer)
    nb_pages: Mapped[int] = mapped_column(Integer, default=1)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=maintenant)

    projet: Mapped[Projet] = relationship(back_populates='documents')


class Analyse(Base):
    """Analyse automatique de tous les plans d'un projet (tâche de fond)."""
    __tablename__ = 'analyses'
    id: Mapped[int] = mapped_column(primary_key=True)
    projet_id: Mapped[int] = mapped_column(ForeignKey('projets.id', ondelete='CASCADE'), index=True)
    # en_attente | en_cours | terminee | erreur | annulee
    statut: Mapped[str] = mapped_column(String(20), default='en_attente')
    message: Mapped[str] = mapped_column(Text, default='')
    pages_traitees: Mapped[int] = mapped_column(Integer, default=0)
    pages_total: Mapped[int] = mapped_column(Integer, default=0)
    resultat: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=maintenant)
    termine_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    projet: Mapped[Projet] = relationship(back_populates='analyses')
