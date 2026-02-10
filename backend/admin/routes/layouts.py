import logging
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from admin.crud import layout_crud
from db.database import get_db
from core.auth import get_current_user
from admin.models import Layout
from models.user import User
from schemas import LayoutCreate, LayoutUpdate, LayoutResponse
from schemas.layout import LayoutListResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/layouts")


@router.post("")
def create_layout(
    layout_data: LayoutCreate,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user)
):
    """Create new HTML layout. Requires admin access."""
    if db.query(Layout).filter(Layout.name == layout_data.name).first():
        raise HTTPException(
            status_code=400, detail="Layout name already exists"
        )

    try:
        new_layout = Layout(
            name=layout_data.name,
            description=layout_data.description,
            html_content=layout_data.html_content,
            preview_image=layout_data.preview_image,
            user_id=current_admin.id
        )
        db.add(new_layout)
        db.commit()
        logger.info(
            f"Admin {current_admin.id} created layout: {layout_data.name}"
        )
        return {"status": "success", "layout_id": new_layout.id}
    except Exception as e:
        db.rollback()
        logger.error(
            f"Admin {current_admin.id} failed to create layout: {str(e)}"
        )
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/{layout_id}")
def update_layout(
    layout_id: int,
    layout_data: LayoutUpdate,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user)
):
    """Update HTML layout. Requires admin access."""
    layout = db.query(Layout).filter(Layout.id == layout_id).first()
    if not layout:
        raise HTTPException(status_code=404, detail="Layout not found")

    try:
        if layout_data.name is not None:
            existing = db.query(Layout).filter(
                Layout.name == layout_data.name,
                Layout.id != layout_id
            ).first()
            if existing:
                raise HTTPException(
                    status_code=400, detail="Layout name already exists"
                )
            layout.name = layout_data.name

        if layout_data.html_content is not None:
            layout.html_content = layout_data.html_content

        if layout_data.preview_image is not None:
            layout.preview_image = layout_data.preview_image

        if layout_data.description is not None:
            layout.description = layout_data.description

        db.commit()
        logger.info(f"Admin {current_admin.id} updated layout {layout_id}")
        return {"status": "success", "layout_id": layout.id}
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.error(
            f"Admin {current_admin.id} failed to update layout {layout_id}: {str(e)}"
        )
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/{layout_id}")
def delete_layout(
    layout_id: int,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user)
):
    """Delete HTML layout. Requires admin access."""
    layout = db.query(Layout).filter(Layout.id == layout_id).first()
    if not layout:
        raise HTTPException(status_code=404, detail="Layout not found")

    try:
        db.delete(layout)
        db.commit()
        logger.info(f"Admin {current_admin.id} deleted layout {layout_id}")
        return {"status": "success", "message": "Layout deleted"}
    except Exception as e:
        db.rollback()
        logger.error(
            f"Admin {current_admin.id} failed to delete layout {layout_id}: {str(e)}"
        )
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/", response_model=LayoutListResponse)
def get_all_layout(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user)
):
    layouts = layout_crud.get_multi(db, skip=skip, limit=limit)
    return {
        "total": len(layouts),
        "items": layouts
    }


@router.get("/{layout_id}", response_model=LayoutResponse)
def get_layout(
    layout_id: int,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user)
):
    """Get specific HTML layout. Requires admin access."""
    layout = layout_crud.get(db, id=layout_id)
    if not layout:
        raise HTTPException(status_code=404, detail="Layout not found")
    return layout
