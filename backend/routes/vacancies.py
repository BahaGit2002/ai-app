import logging
import uuid
from typing import Optional, List, Any, Coroutine

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query, status, BackgroundTasks
from sqlalchemy.exc import SQLAlchemyError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from core.enums import Roles
from db.async_database import get_async_db
from db.database import get_db
from models import Vacancy
from models.user import User
from models.vacancy import VacancySourceType
from core.dependencies import check_access_dependency
from schemas import VacancyResponse, VacancyCreate, VacancyUpdate
from core.auth import get_current_user
from crud.vacancies import (
    get_vacancy, get_vacancies_by_user, create_vacancy,
    update_vacancy, delete_vacancy
)
from services.vacancy_service import VacancyAnalysisService
import base64

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/vacancies", tags=["vacancies"], dependencies=[Depends(check_access_dependency)])
router.ALLOWED_ROLE = Roles.USER


@router.post(
    "/upload",
    status_code=status.HTTP_201_CREATED,
    response_model=VacancyResponse,
    summary="Создание вакансии из сырых данных"
)
async def create_vacancy_from_source(
    title: Optional[str] = Form(..., min_length=1, max_length=255, description="Vacancy title"),
    description: Optional[str] = Form(None, max_length=2000, description="Optional vacancy description"),
    source_type: VacancySourceType = Form(..., description="Type of the source content"),
    text_content: Optional[str] = Form(None, description="Text content (for TEXT or URL types)"),
    pdf_file: Optional[UploadFile] = File(None, description="PDF file (for PDF type)"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db),
) -> Vacancy:
    """
    Универсальный эндпоинт для создания вакансии.
    Принимает исходные данные для анализа и опциональные поля для сохранения.

    - **title**: The title of the vacancy (default: "Вакансия")
    - **description**: The description of the vacancy (default: None)
    - **source_type**: The source type of the vacancy (PDF, TEXT, URL)
    - **text_content**: The text content of the vacancy (default: None)
    - **pdf_file**: The PDF file for the vacancy (default: None)
    """
    try:
        task_id = str(uuid.uuid4())

        if source_type == VacancySourceType.PDF:
            if not pdf_file:
                raise HTTPException(
                    status_code=400,
                    detail="PDF file required for source_type 'pdf'"
                )
            if not pdf_file.filename.lower().endswith('.pdf'):
                raise HTTPException(
                    status_code=400,
                    detail="Only PDF files are allowed"
                )

            pdf_content = await pdf_file.read()
            content = f"data:application/pdf;base64,{base64.b64encode(pdf_content).decode('utf-8')}"

        elif source_type in [VacancySourceType.TEXT, VacancySourceType.URL]:
            if not text_content:
                raise HTTPException(
                    status_code=400,
                    detail=f"text_content required for source_type '{source_type}'"
                )
            content = text_content
        else:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported source type: {source_type}"
            )

        db_sync = next(get_db())
        analysis_result = await VacancyAnalysisService.process_vacancy(source_type, content, db_sync)

        if analysis_result.get("error"):
            logger.warning(f"Vacancy analysis failed: {analysis_result['error']}")
            raise HTTPException(
                status_code=400,
                detail=f"Analysis failed: {analysis_result['error']}"
            )

        vacancy_data = VacancyCreate(
            title=title or analysis_result.get("analysis", {}).get("title", "Vacancy"),
            description=description,
            source_type=source_type,
            processed_data=analysis_result.get("analysis", {})
        )

        db_vacancy = await create_vacancy(db, vacancy_data, current_user.id)
        logger.info(f"User {current_user.id} created vacancy {db_vacancy.id}")
        return db_vacancy

    except HTTPException:
        raise
    except IntegrityError as e:
        logger.error(f"Data integrity error: {str(e)}")
        raise HTTPException(status_code=400, detail="Invalid data provided")
    except SQLAlchemyError as e:
        logger.error(f"Database error: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="Database error")
    except Exception as e:
        logger.error(f"Error creating vacancy: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to create vacancy: {str(e)}"
        )


@router.get("/", response_model=List[VacancyResponse], summary="Get all vacancies")
async def get_vacancies(
    skip: int = Query(0, ge=0, description="Number of items to skip"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of items to return"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db)
):
    """
    Retrieve a list of all vacancies for the authenticated user.

    - **skip**: Number of items to skip (default: 0).
    - **limit**: Maximum number of items to return (default: 100).
    - **current_user**: Authenticated user object.
    - **db**: Database session dependency.
    - Returns: List of vacancy objects.
    - Raises: 500 if database query fails.
    """
    try:
        vacancies = await get_vacancies_by_user(db, current_user.id, skip=skip, limit=limit)
        return vacancies
    except SQLAlchemyError as e:
        logger.error(f"Database error getting vacancies for user {current_user.id}: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="Database query failed"
        )
    except Exception as e:
        logger.error(f"Unexpected error getting vacancies: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )


@router.get("/{vacancy_id}", response_model=VacancyResponse, summary="Get a vacancy by ID")
async def get_vacancy_endpoint(
    vacancy_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db)
):
    """Gets a vacancy by ID.

    - **vacancy_id**: The ID of the vacancy to retrieve.
    - **current_user**: The current authenticated user.
    - **db**: The database session.
    """
    vacancy = await get_vacancy(db, vacancy_id, current_user.id)
    if not vacancy:
        raise HTTPException(
            status_code=404,
            detail="Vacancy not found"
        )
    return vacancy


@router.put("/{vacancy_id}", response_model=VacancyResponse, summary="Update a vacancy")
async def update_vacancy_endpoint(
    vacancy_id: int,
    vacancy_update: VacancyUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db)
):
    """Updates a vacancy by ID.

    - **vacancy_id**: The ID of the vacancy to update.
    - **vacancy_update**: The data to update the vacancy with.
    - **current_user**: The current authenticated user.
    - **db**: The database session.
    """
    vacancy = await update_vacancy(db, vacancy_id, vacancy_update, current_user.id)
    if not vacancy:
        raise HTTPException(
            status_code=404,
            detail="Vacancy not found or access denied"
        )

    logger.info(f"User {current_user.id} updated vacancy {vacancy_id}")
    return vacancy


@router.delete("/{vacancy_id}", summary="Delete a vacancy")
async def delete_vacancy_endpoint(
    vacancy_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db)
):
    """Deletes a vacancy by ID.

    - **vacancy_id**: The ID of the vacancy to delete.
    - **current_user**: The current authenticated user.
    - **db**: The database session.
    """
    success = await delete_vacancy(db, vacancy_id, current_user.id)
    if not success:
        raise HTTPException(
            status_code=404,
            detail="Vacancy not found or access denied"
        )

    logger.info(f"User {current_user.id} deleted vacancy {vacancy_id}")
    return {"message": "Vacancy deleted"}
