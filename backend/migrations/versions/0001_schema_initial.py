"""Schéma initial : entreprises, utilisateurs, projets, plans, analyses, abonnements, paiements, consommation.

Correspond aux bases créées avant Alembic (create_all) : elles sont marquées à cette révision au premier
démarrage, sans rien modifier (voir app.database.preparer_base).

Révision : 0001
Précédente : aucune
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def _date(nom: str, nullable: bool = False) -> sa.Column:
    return sa.Column(nom, sa.DateTime(timezone=True), nullable=nullable)


def _entreprise() -> sa.Column:
    return sa.Column('entreprise_id', sa.Integer(), sa.ForeignKey('entreprises.id', ondelete='CASCADE'), nullable=False)


def _projet() -> sa.Column:
    return sa.Column('projet_id', sa.Integer(), sa.ForeignKey('projets.id', ondelete='CASCADE'), nullable=False)


def upgrade() -> None:
    op.create_table(
        'entreprises',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('nom', sa.String(200), nullable=False),
        sa.Column('bpu', sa.JSON(), nullable=False),
        _date('cree_le'),
    )
    op.create_table(
        'utilisateurs',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('email', sa.String(254), nullable=False),
        sa.Column('nom', sa.String(200), nullable=False),
        sa.Column('mot_de_passe_hash', sa.String(100), nullable=False),
        _entreprise(),
        _date('cree_le'),
    )
    op.create_index('ix_utilisateurs_email', 'utilisateurs', ['email'], unique=True)
    op.create_index('ix_utilisateurs_entreprise_id', 'utilisateurs', ['entreprise_id'])

    op.create_table(
        'projets',
        sa.Column('id', sa.Integer(), primary_key=True),
        _entreprise(),
        sa.Column('nom', sa.String(200), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('metre', sa.JSON(), nullable=True),
        _date('cree_le'),
        _date('modifie_le'),
    )
    op.create_index('ix_projets_entreprise_id', 'projets', ['entreprise_id'])

    op.create_table(
        'documents',
        sa.Column('id', sa.Integer(), primary_key=True),
        _projet(),
        sa.Column('nom', sa.String(255), nullable=False),
        sa.Column('chemin', sa.String(500), nullable=False),
        sa.Column('taille', sa.Integer(), nullable=False),
        sa.Column('nb_pages', sa.Integer(), nullable=False),
        _date('cree_le'),
    )
    op.create_index('ix_documents_projet_id', 'documents', ['projet_id'])

    op.create_table(
        'analyses',
        sa.Column('id', sa.Integer(), primary_key=True),
        _projet(),
        sa.Column('statut', sa.String(20), nullable=False),
        sa.Column('message', sa.Text(), nullable=False),
        sa.Column('pages_traitees', sa.Integer(), nullable=False),
        sa.Column('pages_total', sa.Integer(), nullable=False),
        sa.Column('resultat', sa.JSON(), nullable=True),
        _date('cree_le'),
        _date('termine_le', nullable=True),
    )
    op.create_index('ix_analyses_projet_id', 'analyses', ['projet_id'])

    op.create_table(
        'abonnements',
        sa.Column('id', sa.Integer(), primary_key=True),
        _entreprise(),
        sa.Column('statut', sa.String(20), nullable=False),
        sa.Column('offre', sa.String(30), nullable=False),
        sa.Column('periodicite', sa.String(10), nullable=False),
        _date('debut', nullable=True),
        _date('fin', nullable=True),
        sa.Column('motif_suspension', sa.Text(), nullable=False),
        _date('modifie_le'),
        sa.UniqueConstraint('entreprise_id'),
    )
    op.create_table(
        'paiements',
        sa.Column('id', sa.Integer(), primary_key=True),
        _entreprise(),
        sa.Column('montant_ttc', sa.Numeric(12, 2), nullable=False),
        sa.Column('mode', sa.String(20), nullable=False),
        sa.Column('date_paiement', sa.Date(), nullable=False),
        sa.Column('reference', sa.String(120), nullable=False),
        sa.Column('numero_facture', sa.String(60), nullable=False),
        sa.Column('offre', sa.String(30), nullable=False),
        sa.Column('periodicite', sa.String(10), nullable=False),
        _date('periode_debut', nullable=True),
        _date('periode_fin', nullable=True),
        sa.Column('enregistre_par', sa.String(254), nullable=False),
        _date('cree_le'),
    )
    op.create_index('ix_paiements_entreprise_id', 'paiements', ['entreprise_id'])

    op.create_table(
        'consommations',
        sa.Column('id', sa.Integer(), primary_key=True),
        _entreprise(),
        sa.Column('mois', sa.String(7), nullable=False),
        sa.Column('pages', sa.Integer(), nullable=False),
        sa.Column('analyses', sa.Integer(), nullable=False),
        sa.UniqueConstraint('entreprise_id', 'mois'),
    )
    op.create_index('ix_consommations_entreprise_id', 'consommations', ['entreprise_id'])


def downgrade() -> None:
    for table in ('consommations', 'paiements', 'abonnements', 'analyses', 'documents', 'projets',
                  'utilisateurs', 'entreprises'):
        op.drop_table(table)
