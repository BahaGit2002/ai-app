import logging
import tempfile

import pypandoc
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from fastapi import Query
from typing import Optional
from fastapi.responses import FileResponse

from core.enums import Roles
from db.async_database import get_async_db
from models import Resume, User
from core.dependencies import check_access_dependency
from schemas import (
    ResumeResponse, ResumeCreate, ResumeUpdate,
    ResumePaginatedResponse,
)
from db.database import get_db
from core.auth import get_current_user
from crud.resumes import get_resume, update_resume, get_all_resumes
from services.resume_service import create_resume_with_bio
from utils.converters import (
    create_temp_file_and_response,
    render_pdf_playwright,
)

logger = logging.getLogger(__name__)
router = APIRouter(
    prefix="/api/resumes", tags=["resumes"],
    dependencies=[Depends(check_access_dependency)]
)
router.ALLOWED_ROLE = Roles.USER


@router.get(
    "/", response_model=List[ResumeResponse],
    summary="Get all resumes for the current user"
)
async def get_resumes(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db)
):
    """
    Retrieve a list of resumes for the authenticated user.

    - **current_user**: Authenticated user object.
    - **db**: Database session dependency.
    - Returns: List of ResumeResponse objects.
    - Raises: 500 if database query fails.
    """
    try:
        return await get_all_resumes(db)
    except Exception as e:
        raise HTTPException(
            status_code=500, detail="Failed to retrieve resumes"
        )


@router.get(
    "/{resume_id}", response_model=ResumeResponse,
    summary="Get a specific resume by ID"
)
async def get_resume_endpoint(
    resume_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db)
):
    """
    Retrieve a specific resume by its ID for the authenticated user.

    - **resume_id**: The ID of the resume to retrieve.
    - **current_user**: Authenticated user object.
    - **db**: Database session dependency.
    - Returns: ResumeResponse object.
    - Raises: 404 if resume not found, 500 if database query fails.
    """
    resume = await get_resume(
        db=db, resume_id=resume_id, user_id=current_user.id
    )

    if not resume:
        raise HTTPException(status_code=404, detail="Резюме не найдено")

    return resume


@router.post(
    "/", status_code=status.HTTP_201_CREATED, response_model=ResumeResponse,
    summary="Create a new resume"
)
async def create_resume_endpoint(
    resume_data: ResumeCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db)
):
    """
    Create a new resume for the authenticated user.

    - **resume_data**: Resume data including title, layout_id, and data.
    - **current_user**: Authenticated user object.
    - **db**: Database session dependency.
    - Returns: Created ResumeResponse object.
    - Raises: 400 if validation fails, 500 if creation fails.
    """
    return await create_resume_with_bio(
        db=db,
        resume_data=resume_data,
        target_user_id=current_user.id,
        actor_user_id=current_user.id
    )


@router.put("/{resume_id}", summary="Update an existing resume")
async def update_resume_endpoint(
    resume_id: int,
    request: ResumeUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db)
):
    """
    Update an existing resume for the authenticated user.

    - **resume_id**: The ID of the resume to update.
    - **request**: ResumeUpdate object with optional title, layout_id, and data.
    - **current_user**: Authenticated user object.
    - **db**: Database session dependency.
    - Returns: Success message.
    - Raises: 404 if resume not found, 400 if layout_id is invalid, 500 if update fails.
    """
    resume = await get_resume(db, resume_id, user_id=current_user.id)
    return await update_resume(db, resume, request)


@router.delete("/{resume_id}", summary="Delete a specific resume")
async def delete_resume(
    resume_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db)
):
    """
    Delete a specific resume for the authenticated user.

    - **resume_id**: The ID of the resume to delete.
    - **current_user**: Authenticated user object.
    - **db**: Database session dependency.
    - Returns: Success message.
    - Raises: 404 if resume not found, 500 if deletion fails.
    """
    try:
        resume = await get_resume(
            db=db, resume_id=resume_id, user_id=current_user.id
        )

        await db.flush()
        await db.delete(resume)
        return {"message": "Резюме успешно удалено"}
    except HTTPException as e:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail="Failed to delete resume")


@router.get(
    "/list/paginated", response_model=ResumePaginatedResponse,
    summary="Get paginated list of resumes"
)
async def get_resumes_paginated(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    page: int = Query(1, ge=1, description="Page number"),
    per_page: int = Query(10, ge=1, le=100, description="Items per page"),
    search: Optional[str] = Query(None, description="Search term for title")
):
    """
    Retrieve a paginated list of resumes for the authenticated user.

    - **page**: Page number (minimum 1).
    - **per_page**: Number of items per page (1 to 100).
    - **search**: Optional search term to filter resumes by title.
    - **current_user**: Authenticated user object.
    - **db**: Database session dependency.
    - Returns: Paginated response with total, pages, and resume list.
    - Raises: 500 if database query fails.
    """
    try:
        query = db.query(Resume).filter(Resume.user_id == current_user.id)

        if search:
            query = query.filter(Resume.title.ilike(f"%{search}%"))

        total = query.with_entities(func.count(Resume.id)).scalar()
        resumes = (
            query.order_by(Resume.created_at.desc())
            .offset((page - 1) * per_page)
            .limit(per_page)
            .all()
        )

        return ResumePaginatedResponse(
            total=total,
            pages=(total + per_page - 1) // per_page,
            current_page=page,
            per_page=per_page,
            resumes=[ResumeResponse.model_validate(resume) for resume in
                     resumes]
        )
    except Exception as e:
        raise HTTPException(
            status_code=500, detail="Failed to retrieve paginated resumes"
        )


@router.post("/download/pdf", summary="Convert HTML to PDF")
async def download_pdf(
    html_request: dict,
):
    """
    Convert HTML to PDF using Playwright.

    Args:
        html_request: JSON with 'html_content' field

    Returns:
        FileResponse: PDF file
    """
    try:
        html_content = html_request.get("html_content")
        if not html_content:
            raise HTTPException(
                status_code=400, detail="html_content required"
            )

        with tempfile.NamedTemporaryFile(
                delete=False, suffix=".pdf"
        ) as tmp_pdf:
            tmp_pdf_path = tmp_pdf.name

        await render_pdf_playwright(html_content, tmp_pdf_path)

        return FileResponse(
            tmp_pdf_path,
            media_type="application/pdf",
            filename="resume.pdf",
            background=None
        )

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate PDF: {str(e)}"
        )


@router.post("/download/docx", summary="Convert HTML to DOCX")
async def download_docx(
    html_request: dict,
):
    """
    Convert HTML to DOCX.

    Args:
        html_request: JSON with 'html_content' field

    Returns:
        FileResponse: DOCX file
    """
    try:
        html_content = html_request.get("html_content")
        if not html_content:
            raise HTTPException(
                status_code=400, detail="html_content required"
            )

        return create_temp_file_and_response(
            html_content,
            suffix=".docx",
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            filename="resume.docx",
            convert_func=lambda h, path: pypandoc.convert_text(
                h, 'docx', format='html', outputfile=path
            )
        )
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to generate DOCX: {str(e)}"
        )
