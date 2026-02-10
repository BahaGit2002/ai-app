from typing import Optional

from sqlalchemy.orm import Session
from fastapi import HTTPException, status

from admin.crud import prompt_bundle_crud, prompt_crud, json_schema_crud
from admin.schemas import PromptBundleUpdate, PromptBundleResponse
from admin.services.mappers.prompt_bundle_mapper import PromptBundleMapper


class PromptBundleService:

    @staticmethod
    def create_bundle(
        db: Session,
        *,
        bundle_in
    ) -> PromptBundleResponse:
        prompt = prompt_crud.get(db, id=bundle_in.prompt_id)
        if not prompt:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Промпт не найден"
            )

        for schema_id in bundle_in.schema_ids:
            if not json_schema_crud.get(db, id=schema_id):
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Схема с ID {schema_id} не найдена"
                )
        bundle = prompt_bundle_crud.create_with_schemas(
            db, obj_in=bundle_in
        )

        return PromptBundleMapper.to_response(bundle)

    @staticmethod
    def list_bundles(
        db: Session,
        *,
        module_name: Optional[str] = None,
        active_only: bool = True,
    ) -> list[PromptBundleResponse]:

        if module_name:
            bundles = prompt_bundle_crud.get_all_by_module(
                db,
                module_name=module_name,
                active_only=active_only,
            )
        else:
            bundles = prompt_bundle_crud.get_multi(db)

        return [PromptBundleMapper.to_response(b) for b in bundles]

    @classmethod
    def get_bundle(
        cls, db: Session, *, bundle_id: int
    ) -> PromptBundleResponse:
        bundle = prompt_bundle_crud.get_with_details(db, id=bundle_id)
        if not bundle:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Бандл не найден"
            )
        return PromptBundleMapper.to_response(bundle)

    @classmethod
    def update_bundle(
        cls, db: Session, *, bundle_id: int, bundle_in: PromptBundleUpdate
    ) -> PromptBundleResponse:
        bundle = prompt_bundle_crud.get(db, id=bundle_id)
        if not bundle:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Бандл не найден"
            )

        bundle = prompt_bundle_crud.update(db, db_obj=bundle, obj_in=bundle_in)
        return PromptBundleMapper.to_response(bundle)
