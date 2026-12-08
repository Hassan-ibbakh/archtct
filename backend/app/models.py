"""Modèle de données : entreprises (isolement des données), utilisateurs, projets, plans, analyses."""
from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import JSON, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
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
    # Coordonnées saisies par le client (« Mon compte »), reprises sur les factures.
    ice: Mapped[str] = mapped_column(String(20), default='', server_default='')
    adresse: Mapped[str] = mapped_column(String(300), default='', server_default='')
    ville: Mapped[str] = mapped_column(String(100), default='', server_default='')
    telephone: Mapped[str] = mapped_column(String(30), default='', server_default='')

    utilisateurs: Mapped[list[Utilisateur]] = relationship(back_populates='entreprise')
    abonnement: Mapped[Abonnement | None] = relationship(back_populates='entreprise', uselist=False,
                                                          cascade='all, delete-orphan')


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


# ------------------------------------------------------------ abonnements
class Abonnement(Base):
    """Abonnement d'une entreprise (un seul par entreprise). Créé « en_attente » à l'inscription."""
    __tablename__ = 'abonnements'
    id: Mapped[int] = mapped_column(primary_key=True)
    entreprise_id: Mapped[int] = mapped_column(ForeignKey('entreprises.id', ondelete='CASCADE'), unique=True)
    # en_attente (inscription à valider) | essai | actif | suspendu. « Expiré » se déduit de la date de fin.
    statut: Mapped[str] = mapped_column(String(20), default='en_attente')
    offre: Mapped[str] = mapped_column(String(30), default='')           # code de app.offres
    periodicite: Mapped[str] = mapped_column(String(10), default='')     # mensuel | annuel
    debut: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    fin: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    motif_suspension: Mapped[str] = mapped_column(Text, default='')
    modifie_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=maintenant, onupdate=maintenant)

    entreprise: Mapped[Entreprise] = relationship(back_populates='abonnement')


class Paiement(Base):
    """Paiement reçu (virement, chèque…) et enregistré par un administrateur."""
    __tablename__ = 'paiements'
    id: Mapped[int] = mapped_column(primary_key=True)
    entreprise_id: Mapped[int] = mapped_column(ForeignKey('entreprises.id', ondelete='CASCADE'), index=True)
    montant_ttc: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    mode: Mapped[str] = mapped_column(String(20))                         # virement | cheque | especes | carte | autre
    date_paiement: Mapped[date] = mapped_column(Date)
    reference: Mapped[str] = mapped_column(String(120), default='')
    numero_facture: Mapped[str] = mapped_column(String(60), default='')
    offre: Mapped[str] = mapped_column(String(30), default='')
    periodicite: Mapped[str] = mapped_column(String(10), default='')
    periode_debut: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    periode_fin: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    enregistre_par: Mapped[str] = mapped_column(String(254), default='')
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=maintenant)


class Consommation(Base):
    """Pages de plans analysées par une entreprise pendant un mois civil (survit à la suppression des projets)."""
    __tablename__ = 'consommations'
    __table_args__ = (UniqueConstraint('entreprise_id', 'mois'),)
    id: Mapped[int] = mapped_column(primary_key=True)
    entreprise_id: Mapped[int] = mapped_column(ForeignKey('entreprises.id', ondelete='CASCADE'), index=True)
    mois: Mapped[str] = mapped_column(String(7))                          # AAAA-MM
    pages: Mapped[int] = mapped_column(Integer, default=0)
    analyses: Mapped[int] = mapped_column(Integer, default=0)


class Tentative(Base):
    """Tentatives limitées dans le temps (connexions échouées, demandes de réinitialisation).

    En base plutôt qu'en mémoire : en serverless, chaque instance a sa propre mémoire.
    """
    __tablename__ = 'tentatives'

    id: Mapped[int] = mapped_column(primary_key=True)
    cle: Mapped[str] = mapped_column(String(300), index=True)       # ex. « connexion:email », « connexion-ip:1.2.3.4 »
    moment: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=maintenant, index=True)
