"""Coordonnées de l'entreprise, saisies par le client dans « Mon compte » : ICE, adresse, ville, téléphone.

Révision : 0003
Précédente : 0002
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None

COLONNES = (('ice', 20), ('adresse', 300), ('ville', 100), ('telephone', 30))


def upgrade() -> None:
    for nom, taille in COLONNES:
        op.add_column('entreprises', sa.Column(nom, sa.String(taille), nullable=False, server_default=''))


def downgrade() -> None:
    with op.batch_alter_table('entreprises') as table:
        for nom, _ in COLONNES:
            table.drop_column(nom)
