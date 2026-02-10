import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from admin.models import Layout
from core.enums import Roles
from core.dependencies import check_access_dependency
from db.database import get_db
from schemas import LayoutResponse

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/layouts", tags=["layout"], dependencies=[Depends(check_access_dependency)])
router.ALLOWED_ROLE = Roles.USER


@router.get("")
def get_layouts(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    """
    Get available layouts (public access)
    """
    return {
        "total": db.query(Layout).count(),
        "items": db.query(Layout).offset(skip).limit(limit).all()
    }


@router.get("/{layout_id}", response_model=LayoutResponse)
def get_layout(
    layout_id: int,
    db: Session = Depends(get_db),
):
    layout = db.query(Layout).filter(Layout.id == layout_id).first()
    if not layout:
        raise HTTPException(status_code=404, detail="Layout not found")
    return layout
