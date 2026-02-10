"""refactor bundles and switch to unique name only

Revision ID: 35047a92ba45
Revises: da0d34c005b1
Create Date: 2026-01-20

"""

from typing import Sequence, Union
from alembic import op


revision: str = "35047a92ba45"
down_revision: Union[str, Sequence[str], None] = "da0d34c005b1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM pg_constraint
                WHERE conname = 'uq_prompt_name_version'
            ) THEN
                ALTER TABLE prompts DROP CONSTRAINT uq_prompt_name_version;
            END IF;
        END$$;
    """)

    op.execute("""
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM pg_constraint
                WHERE conname = 'prompts_name_key'
            ) THEN
                ALTER TABLE prompts
                ADD CONSTRAINT prompts_name_key UNIQUE (name);
            END IF;
        END$$;
    """)

    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM pg_constraint
                WHERE conname = 'uq_schema_name_version'
            ) THEN
                ALTER TABLE json_schemas DROP CONSTRAINT uq_schema_name_version;
            END IF;
        END$$;
    """)

    op.execute("""
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM pg_constraint
                WHERE conname = 'json_schemas_name_key'
            ) THEN
                ALTER TABLE json_schemas
                ADD CONSTRAINT json_schemas_name_key UNIQUE (name);
            END IF;
        END$$;
    """)

    op.execute("""
               ALTER TABLE prompt_bundles
                   ALTER COLUMN module_name SET NOT NULL;
               """)

    op.execute("""
               CREATE UNIQUE INDEX IF NOT EXISTS uq_active_bundle_per_module
                   ON prompt_bundles (module_name)
                   WHERE is_active = true;
               """)


def downgrade() -> None:
    op.execute("""
               DROP INDEX IF EXISTS uq_active_bundle_per_module;
               """)

    op.execute("""
               ALTER TABLE prompt_bundles
                   ALTER COLUMN module_name DROP NOT NULL;
               """)

    op.execute("""
               ALTER TABLE json_schemas
               DROP CONSTRAINT IF EXISTS json_schemas_name_key;
               """)

    op.execute("""
               ALTER TABLE json_schemas
                   ADD CONSTRAINT uq_schema_name_version UNIQUE (name, version);
               """)

    op.execute("""
               ALTER TABLE prompts
               DROP CONSTRAINT IF EXISTS prompts_name_key;
               """)

    op.execute("""
               ALTER TABLE prompts
                   ADD CONSTRAINT uq_prompt_name_version UNIQUE (name, version);
               """)
