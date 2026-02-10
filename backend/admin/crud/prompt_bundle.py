from typing import List, Optional
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import and_, desc

from admin.models.prompt_bundle import PromptBundle
from admin.models.prompt_schema import PromptSchema
from admin.schemas.prompt_bundle import PromptBundleCreate, PromptBundleUpdate
from .base import CRUDBase


class CRUDPromptBundle(CRUDBase[PromptBundle, PromptBundleCreate, PromptBundleUpdate]):
    def get_with_details(self, db: Session, *, id: int) -> Optional[PromptBundle]:
        return db.query(PromptBundle).options(
            joinedload(PromptBundle.prompt),
            joinedload(PromptBundle.prompt_schemas).joinedload(PromptSchema.schema)
        ).filter(PromptBundle.id == id).first()

    def get_by_module(self, db: Session, *, module_name: str, active_only: bool = True):
        query = db.query(PromptBundle).filter(PromptBundle.module_name == module_name)
        if active_only:
            query = query.filter(PromptBundle.is_active == True)
        return query.order_by(desc(PromptBundle.weight)).first()

    def get_all_by_module(self, db: Session, *, module_name: str, active_only: bool = True) -> List[PromptBundle]:
        query = db.query(PromptBundle).filter(PromptBundle.module_name == module_name)
        if active_only:
            query = query.filter(PromptBundle.is_active == True)
        return query.options(
            joinedload(PromptBundle.prompt),
            joinedload(PromptBundle.prompt_schemas).joinedload(PromptSchema.schema)
        ).order_by(desc(PromptBundle.weight)).all()

    def get_active_for_module(self, db: Session, *, module_name: str) -> Optional[PromptBundle]:
        """Получить активный бандл для модуля (с максимальным weight)"""
        return db.query(PromptBundle).options(
            joinedload(PromptBundle.prompt),
            joinedload(PromptBundle.prompt_schemas).joinedload(PromptSchema.schema)
        ).filter(
            and_(
                PromptBundle.module_name == module_name,
                PromptBundle.is_active == True
            )
        ).order_by(desc(PromptBundle.weight)).first()

    def create_with_schemas(
        self, db: Session, *, obj_in: PromptBundleCreate
    ) -> PromptBundle:
        """ Создаем бандл """
        bundle_data = obj_in.dict(exclude={"schema_ids"})
        db_obj = PromptBundle(**bundle_data)
        db.add(db_obj)
        db.commit()
        db.refresh(db_obj)

        for order, schema_id in enumerate(obj_in.schema_ids):
            prompt_schema = PromptSchema(
                bundle_id=db_obj.id,
                schema_id=schema_id,
                order=order,
                is_required=True
            )
            db.add(prompt_schema)

        db.commit()
        db.refresh(db_obj)
        return db_obj

    def update_schemas(
        self, db: Session, *, bundle_id: int, schema_ids: List[int]
    ) -> Optional[PromptBundle]:
        """ Обновляем связи с схемами """
        bundle = self.get(db, id=bundle_id)
        if not bundle:
            return None

        db.query(PromptSchema).filter(
            PromptSchema.bundle_id == bundle_id
        ).delete()

        for order, schema_id in enumerate(schema_ids):
            prompt_schema = PromptSchema(
                bundle_id=bundle_id,
                schema_id=schema_id,
                order=order,
                is_required=True
            )
            db.add(prompt_schema)

        db.commit()
        db.refresh(bundle)
        return bundle

    def set_active_for_module(
        self, db: Session, *, module_name: str, bundle_id: int
    ) -> PromptBundle:
        """ Устанавливаем активность бандла для модуля """
        db.query(PromptBundle).filter(
            PromptBundle.module_name == module_name
        ).update({"is_active": False})

        bundle = self.get(db, id=bundle_id)
        if bundle:
            bundle.is_active = True
            db.add(bundle)
            db.commit()
            db.refresh(bundle)

        return bundle


prompt_bundle = CRUDPromptBundle(PromptBundle)
