"""Tentatives limitées dans le temps : connexions échouées et demandes de réinitialisation.

Révision : 0002
Précédente : 0001
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'tentatives',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('cle', sa.String(300), nullable=False),
        sa.Column('moment', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_tentatives_cle', 'tentatives', ['cle'])
    op.create_index('ix_tentatives_moment', 'tentatives', ['moment'])


def downgrade() -> None:
    op.drop_table('tentatives')
