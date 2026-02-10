from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from core.auth import get_current_user
from core.dependencies import get_db
from admin.crud import json_schema_crud
from admin.schemas.json_schema import (
    JsonSchemaCreate,
    JsonSchemaUpdate,
    JsonSchemaResponse,
)
from models import User

router = APIRouter(prefix="/schemas")


@router.get("", response_model=List[JsonSchemaResponse])
async def read_schemas(
    db: Session = Depends(get_db),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    current_admin: User = Depends(get_current_user),
):
    return json_schema_crud.get_multi(db, skip=skip, limit=limit)


@router.get("/{schema_id}", response_model=JsonSchemaResponse)
async def read_schema(
    schema_id: int,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user),
):
    schema = json_schema_crud.get(db, id=schema_id)
    if not schema:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Схема не найдена"
        )
    return schema


@router.post(
    "", response_model=JsonSchemaResponse, status_code=status.HTTP_201_CREATED
)
async def create_schema(
    schema_in: JsonSchemaCreate,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user),
):
    existing = json_schema_crud.get_by_name(db, name=schema_in.name)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Схема с таким именем уже существует"
        )

    return json_schema_crud.create_with_version(db, obj_in=schema_in)


@router.put("/{schema_id}", response_model=JsonSchemaResponse)
async def update_schema(
    schema_id: int,
    schema_in: JsonSchemaUpdate,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user),
):
    schema = json_schema_crud.get(db, id=schema_id)
    if not schema:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Схема не найдена"
        )

    return json_schema_crud.update(db, db_obj=schema, obj_in=schema_in)


@router.delete("/{schema_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_schema(
    schema_id: int,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user),
):
    schema = json_schema_crud.remove(db, id=schema_id)
    if not schema:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Схема не найден"
        )
    return None


@router.get("/name/{schema_name}")
def read_schema_by_name(
    schema_name: str,
    version: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    if version:
        schema = json_schema_crud.get_by_name_and_version(
            db,
            name=schema_name,
            version=version,
        )
    else:
        schema = json_schema_crud.get_current_version(
            db,
            name=schema_name,
        )

    if not schema:
        raise HTTPException(
            status_code=404,
            detail="Схема не найдена",
        )

    return schema
