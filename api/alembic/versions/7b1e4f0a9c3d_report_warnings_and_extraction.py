"""analysis_results: warnings and extraction path

Revision ID: 7b1e4f0a9c3d
Revises: c2ff5a1d4d1b
Create Date: 2026-12-16 02:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '7b1e4f0a9c3d'
down_revision: Union[str, Sequence[str], None] = 'c2ff5a1d4d1b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table('analysis_results', schema=None) as batch_op:
        batch_op.add_column(sa.Column('warnings', sa.JSON(), nullable=False, server_default='[]'))
        batch_op.add_column(sa.Column('extraction', sa.JSON(), nullable=False, server_default='{}'))


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table('analysis_results', schema=None) as batch_op:
        batch_op.drop_column('extraction')
        batch_op.drop_column('warnings')
