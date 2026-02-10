from datetime import datetime
from pathlib import Path
from typing import Optional

import logging
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from admin.services.export_service import ExportService
from core.auth import get_current_user
from core.dependencies import get_db
from admin.crud import prompt_crud
from admin.schemas.prompt import (
    PromptCreate,
    PromptUpdate,
    PromptResponse,
    PromptWithVersionsResponse,
    PromptCreateVersion,
    PromptListResponse,
)
from models import User

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/prompts")


@router.get("/", response_model=PromptListResponse)
async def read_prompts(
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    query: Optional[str] = None,
    module_name: Optional[str] = None,
    is_current: Optional[bool] = None
):
    """
    Получить список промптов с фильтрацией
    """
    if query or module_name or is_current is not None:
        # Поиск с фильтрами
        prompts = prompt_crud.search(
            db,
            query=query,
            module_name=module_name,
            is_current=is_current,
            skip=skip,
            limit=limit
        )
        total = len(prompts)
    else:
        prompts = prompt_crud.get_multi(db, skip=skip, limit=limit)
        total = prompt_crud.count(db)

    return PromptListResponse(
        items=prompts,
        total=total,
        page=skip // limit + 1 if limit > 0 else 1,
        size=limit
    )


@router.get("/{prompt_id}", response_model=PromptWithVersionsResponse)
async def read_prompt(
    prompt_id: int,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user)
):
    """
    Получить промпт по ID со всеми версиями
    """
    prompt = prompt_crud.get(db, id=prompt_id)
    if not prompt:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Промпт не найден"
        )

    versions = prompt_crud.get_versions(db, name=prompt.name)

    response = PromptWithVersionsResponse.model_validate(prompt)
    response.versions = versions
    if prompt.previous_version_id:
        response.previous_version = prompt_crud.get(
            db, id=prompt.previous_version_id
        )

    return response


@router.post(
    "/", response_model=PromptResponse, status_code=status.HTTP_201_CREATED
)
async def create_prompt(
    prompt_in: PromptCreate,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user)
):
    """
    Создать новый промпт
    """
    logger.info(f"Admin {current_admin.id} creating prompt: {prompt_in.name}")
    if prompt_in.name != prompt_in.name.upper():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Имя промпта должно быть в верхнем регистре"
        )

    existing = prompt_crud.get_by_name(db, name=prompt_in.name)
    if existing and existing.version == prompt_in.version:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Промпт с таким именем и версией уже существует"
        )

    try:
        if prompt_in.make_current:
            current = prompt_crud.get_current_version(
                db, name=prompt_in.name
            )
            if current:
                current.is_current = False
                db.add(current)
                db.commit()

        prompt_data = prompt_in.dict(exclude={"make_current"})
        prompt_data["is_current"] = prompt_in.make_current

        return prompt_crud.create(db, obj_in=prompt_data)

    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Ошибка при создании промпта: {str(e)}"
        )


@router.put("/{prompt_id}", response_model=PromptResponse)
async def update_prompt(
    prompt_id: int,
    prompt_in: PromptUpdate,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user)
):
    """
    Обновить промпт
    """
    prompt = prompt_crud.get(db, id=prompt_id)
    if not prompt:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Промпт не найден"
        )

    return prompt_crud.update(db, db_obj=prompt, obj_in=prompt_in)


@router.delete("/{prompt_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_prompt(
    prompt_id: int,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user)
):
    """
    Удалить промпт
    """
    prompt = prompt_crud.get(db, id=prompt_id)
    if not prompt:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Промпт не найден"
        )
    prompt_crud.remove(db, id=prompt_id)
    return None


@router.post("/{prompt_id}/versions", response_model=PromptResponse)
async def create_prompt_version(
    prompt_id: int,
    version_in: PromptCreateVersion,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user)
):
    """
    Создать новую версию промпта
    """
    # Получаем текущую версию
    current = prompt_crud.get(db, id=prompt_id)
    if not current:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Промпт не найден"
        )

    if version_in.name.upper() != current.name:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Имя версии должно совпадать с именем оригинального промпта"
        )

    return prompt_crud.create_with_version(
        db,
        obj_in=version_in,
        previous_version_id=current.id
    )


@router.get("/name/{prompt_name}", response_model=PromptResponse)
async def read_prompt_by_name(
    prompt_name: str,
    version: Optional[str] = Query(
        None, description="Версия промпта (если не указана - текущая)"
    ),
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user)
):
    """
    Получить промпт по имени (для интеграции с существующим кодом)
    """
    if version:
        prompts = prompt_crud.get_versions(db, name=prompt_name)
        for p in prompts:
            if p.version == version:
                return p
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Версия {version} промпта {prompt_name} не найдена"
        )
    else:
        prompt = prompt_crud.get_current_version(db, name=prompt_name)
        if not prompt:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Промпт {prompt_name} не найден"
            )
        return prompt


@router.post("/export/all")
async def export_all_prompts_and_schemas(
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user)
):
    """
    Экспортировать все промпты и схемы в файлы
    """
    export_service = ExportService(db)

    base_dir = Path("data").resolve()
    if not base_dir.exists():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Директория data/ не существует"
        )

    export_dir = base_dir / "exports" / f"export_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"

    try:
        export_dir_str = str(export_dir.resolve().relative_to(Path.cwd().resolve()))
    except ValueError:
        export_dir_str = str(export_dir.resolve())

    stats = export_service.export_prompts_to_files(export_dir)

    return {
        "success": True,
        "message": f"Экспортировано {stats['prompts_exported']} промптов и {stats['schemas_exported']} схем",
        "export_dir": export_dir_str,
        "stats": stats
    }


@router.post("/export/prompt/{prompt_id}")
async def export_single_prompt(
    prompt_id: int,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user)
):
    """
    Экспортировать один промпт в файл
    """
    export_service = ExportService(db)
    export_dir = Path("data") / "exports" / "single"

    success = export_service.export_single_prompt(prompt_id, export_dir)

    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Промпт не найден"
        )

    return {"success": True, "message": "Промпт экспортирован"}


@router.post("/export/schema/{schema_id}")
async def export_single_schema(
    schema_id: int,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user)
):
    """
    Экспортировать одну схему в файл
    """
    export_service = ExportService(db)
    export_dir = Path("data") / "exports" / "single"

    success = export_service.export_single_schema(schema_id, export_dir)

    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Схема не найдена"
        )

    return {"success": True, "message": "Схема экспортирована"}
