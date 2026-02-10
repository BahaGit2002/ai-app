"""add cascade delete for matchings.resume_id

Revision ID: da0d34c005b1
Revises: 2a87176fc3db
Create Date: 2026-01-14 12:05:22.744561

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'da0d34c005b1'
down_revision: Union[str, Sequence[str], None] = '2a87176fc3db'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.drop_constraint(
        "matchings_resume_id_fkey",
        "matchings",
        type_="foreignkey"
    )

    op.create_foreign_key(
        "matchings_resume_id_fkey",
        "matchings",
        "resume",
        ["resume_id"],
        ["id"],
        ondelete="CASCADE"
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(
        "matchings_resume_id_fkey",
        "matchings",
        type_="foreignkey"
    )

    op.create_foreign_key(
        "matchings_resume_id_fkey",
        "matchings",
        "resume",
        ["resume_id"],
        ["id"]
    )
