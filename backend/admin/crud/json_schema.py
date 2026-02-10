from typing import Optional
from sqlalchemy.orm import Session
from sqlalchemy import and_, desc

from admin.models.json_schema import JsonSchema
from admin.schemas.json_schema import JsonSchemaCreate, JsonSchemaUpdate
from .base import CRUDBase


class CRUDJsonSchema(CRUDBase[JsonSchema, JsonSchemaCreate, JsonSchemaUpdate]):
    def get_by_name(self, db: Session, *, name: str) -> Optional[JsonSchema]:
        return db.query(JsonSchema).filter(
            JsonSchema.name == name.upper()
        ).first()

    def get_current_version(self, db: Session, *, name: str) -> Optional[
        JsonSchema]:
        return db.query(JsonSchema).filter(
            and_(
                JsonSchema.name == name.upper(),
                JsonSchema.is_current == True
            )
        ).first()

    def get_versions(self, db: Session, *, name: str) -> list[
        type[JsonSchema]]:
        return db.query(JsonSchema).filter(
            JsonSchema.name == name.upper()
        ).order_by(desc(JsonSchema.created_at)).all()

    def get_by_name_and_version(
        self, db: Session, *, name: str, version: str
    ) -> JsonSchema | None:
        return (
            db.query(JsonSchema)
            .filter(
                JsonSchema.name == name.upper(),
                JsonSchema.version == version,
            )
            .first()
        )

    def create_with_version(
        self, db: Session, *, obj_in: JsonSchemaCreate,
        previous_version_id: Optional[int] = None
    ) -> JsonSchema:
        """ Снимаем флаг is_current у предыдущей версии и создаем новую """
        db.query(JsonSchema).filter(
            and_(
                JsonSchema.name == obj_in.name.upper(),
                JsonSchema.is_current == True
            )
        ).update({"is_current": False})

        schema_data = obj_in.dict()
        schema_data.update(
            {
                "is_current": True,
                "previous_version_id": previous_version_id
            }
        )

        db_obj = JsonSchema(**schema_data)
        db.add(db_obj)
        db.commit()
        db.refresh(db_obj)
        return db_obj

    def increment_usage(self, db: Session, *, schema_id: int) -> Optional[JsonSchema]:
        schema = self.get(db, id=schema_id)

        if not schema:
            return None

        schema.usage_count += 1
        db.add(schema)
        db.commit()
        db.refresh(schema)
        return schema


json_schema = CRUDJsonSchema(JsonSchema)
