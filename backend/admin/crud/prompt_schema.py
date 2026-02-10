from typing import List, Optional
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import and_

from admin.models.prompt_schema import PromptSchema
from admin.schemas.prompt_schema import PromptSchemaCreate, PromptSchemaUpdate
from .base import CRUDBase


class CRUDPromptSchema(CRUDBase[PromptSchema, PromptSchemaCreate, PromptSchemaUpdate]):
    def get_by_bundle(self, db: Session, *, bundle_id: int) -> List[PromptSchema]:
        return db.query(PromptSchema).filter(
            PromptSchema.bundle_id == bundle_id
        ).order_by(PromptSchema.order).all()

    def get_by_bundle_and_schema(
            self, db: Session, *, bundle_id: int, schema_id: int
    ) -> Optional[PromptSchema]:
        return db.query(PromptSchema).filter(
            and_(
                PromptSchema.bundle_id == bundle_id,
                PromptSchema.schema_id == schema_id
            )
        ).first()

    def get_schemas_for_bundle(
            self, db: Session, *, bundle_id: int
    ) -> List[PromptSchema]:
        return db.query(PromptSchema).options(
            joinedload(PromptSchema.schema)
        ).filter(
            PromptSchema.bundle_id == bundle_id
        ).order_by(PromptSchema.order).all()


prompt_schema = CRUDPromptSchema(PromptSchema)