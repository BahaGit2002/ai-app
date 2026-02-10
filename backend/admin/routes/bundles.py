from typing import List, Optional
from fastapi import (
    APIRouter, Depends, HTTPException, Query, status,
    BackgroundTasks,
)
from sqlalchemy.orm import Session

from admin.services.mappers.prompt_bundle_mapper import PromptBundleMapper
from admin.services.prompt_bundle_service import PromptBundleService
from core.auth import get_current_user
from core.dependencies import get_db
from admin.crud import prompt_bundle_crud, prompt_crud
from admin.schemas.prompt_bundle import (
    PromptBundleCreate,
    PromptBundleUpdate,
    PromptBundleResponse,
    BundleTestRequest,
    BundleTestResponse,
)
from models import User

router = APIRouter(prefix="/bundles")


@router.get("/", response_model=List[PromptBundleResponse])
async def read_bundles(
    db: Session = Depends(get_db),
    module_name: Optional[str] = None,
    active_only: bool = Query(True, description="Только активные бандлы"),
    current_admin: User = Depends(get_current_user),
):
    if module_name:
        return PromptBundleService.list_bundles(
            db=db,
            module_name=module_name,
            active_only=active_only,
        )
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Не указан параметр module_name"
        )


@router.get("/{bundle_id}", response_model=PromptBundleResponse)
async def read_bundle(
    bundle_id: int,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user),
):
    return PromptBundleService.get_bundle(db, bundle_id=bundle_id)


@router.post(
    "/", response_model=PromptBundleResponse,
    status_code=status.HTTP_201_CREATED
)
async def create_bundle(
    bundle_in: PromptBundleCreate,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user),
):
    existing_bundle = prompt_crud.get_by_name(db, name=bundle_in.name)
    if existing_bundle:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Бандл с таким именем уже существует"
        )

    return PromptBundleService.create_bundle(
        db=db,
        bundle_in=bundle_in
    )


@router.put("/{bundle_id}", response_model=PromptBundleResponse)
async def update_bundle(
    bundle_id: int,
    bundle_in: PromptBundleUpdate,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user),
):
    if not prompt_bundle_crud.get(db, id=bundle_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Бандл не найден"
        )
    return PromptBundleService.update_bundle(db, bundle_id=bundle_id, bundle_in=bundle_in)


@router.delete("/{bundle_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_bundle(
    bundle_id: int,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user),
):
    bundle = prompt_bundle_crud.get(db, id=bundle_id)
    if not bundle:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Бандл не найден"
        )
    prompt_bundle_crud.remove(db, id=bundle_id)
    return {"message": "Бандл успешно удалён"}


@router.post("/{bundle_id}/activate", response_model=PromptBundleResponse)
async def activate_bundle(
    bundle_id: int,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user),
):
    """
    Активировать бандл для его модуля (деактивирует другие бандлы этого модуля)
    """
    bundle = prompt_bundle_crud.get(db, id=bundle_id)
    if not bundle:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Бандл не найден"
        )

    bundle = prompt_bundle_crud.set_active_for_module(
        db,
        module_name=bundle.module_name,
        bundle_id=bundle_id
    )
    return PromptBundleMapper.to_response(bundle)


@router.post("/test", response_model=BundleTestResponse)
async def test_bundle(
    test_request: BundleTestRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user),
):
    """
    Протестировать бандл в Sandbox режиме
    """
    bundle = prompt_bundle_crud.get_with_details(db, id=test_request.bundle_id)
    if not bundle:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Бандл не найден"
        )

    # TODO реализовать логику тестирования, пока на паузе. Ставлю заглушку
    return BundleTestResponse(
        success=True,
        raw_response="Sandbox режим будет реализован позже",
        parsed_response=None,
        validation_errors=[],
        tokens_used=0,
        duration_ms=0
    )
