"""add_adapted_resume_and_review_to_matching

Revision ID: 66e432c9116c
Revises: 6ad1260c7267
Create Date: 2025-12-25 12:55:59.227675

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSON

# revision identifiers, used by Alembic.
revision: str = '66e432c9116c'
down_revision: Union[str, Sequence[str], None] = '6ad1260c7267'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        'matchings', sa.Column('adapted_resume_data', JSON, nullable=True)
    )
    op.add_column('matchings', sa.Column('review_data', JSON, nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('matchings', 'review_data')
    op.drop_column('matchings', 'adapted_resume_data')
