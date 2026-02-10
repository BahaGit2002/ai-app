import logging
from typing import Sequence, Optional

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from models.vacancy import Vacancy
from schemas import VacancyCreate, VacancyUpdate

logger = logging.getLogger(__name__)


async def get_vacancy(
    db: AsyncSession,
    vacancy_id: int,
    user_id: int = None
):
    """
    Получает вакансию с опциональной проверкой владения.

    Args:
        db: Асинхронная сессия БД
        vacancy_id: ID вакансии
        user_id: ID пользователя для проверки владения (опционально)

    Returns:
        Объект Vacancy или None
    """
    try:
        query = select(Vacancy).where(Vacancy.id == vacancy_id)

        if user_id is not None:
            query = query.where(Vacancy.user_id == user_id)

        result = await db.execute(query)
        return result.scalar_one_or_none()

    except SQLAlchemyError as e:
        logger.error(f"Database error getting vacancy {vacancy_id}: {str(e)}")
        raise


async def get_vacancies_by_user(
    db: AsyncSession,
    user_id: int,
    skip: int = 0,
    limit: int = 100
) -> Sequence[Vacancy]:
    """
    Получает список вакансий пользователя с пагинацией.

    Args:
        db: Асинхронная сессия БД
        user_id: ID пользователя
        skip: Количество вакансий для пропуска (по умолчанию 0)
        limit: Максимальное количество вакансий для возврата (по умолчанию 100)

    Returns:
        Список объектов Vacancy
    """
    try:
        result = await db.execute(
            select(Vacancy)
            .where(Vacancy.user_id == user_id)
            .order_by(Vacancy.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        return result.scalars().all()

    except SQLAlchemyError as e:
        logger.error(f"Database error getting vacancies for user {user_id}: {str(e)}")
        raise


async def create_vacancy(
    db: AsyncSession,
    vacancy: VacancyCreate,
    user_id: int
) -> Vacancy:
    """
    Создает новую вакансию для пользователя.

    Args:
        db: Асинхронная сессия БД
        vacancy: Объект VacancyCreate для создания
        user_id: ID пользователя

    Returns:
        Созданный объект Vacancy
    """
    try:
        db_vacancy = Vacancy(
            **vacancy.model_dump(),
            user_id=user_id
        )

        db.add(db_vacancy)
        await db.flush()
        await db.refresh(db_vacancy)
        return db_vacancy

    except SQLAlchemyError as e:
        logger.error(f"Database error creating vacancy: {str(e)}")
        raise


async def update_vacancy(
    db: AsyncSession,
    vacancy_id: int,
    vacancy_update: VacancyUpdate,
    user_id: int = None
) -> Optional[Vacancy]:
    """
    Обновляет вакансию с проверкой прав доступа.

    Args:
        db: Асинхронная сессия БД
        vacancy_id: ID вакансии для обновления
        vacancy_update: Объект VacancyUpdate для обновления
        user_id: ID пользователя для проверки владения (опционально)

    Returns:
        Обновленный объект Vacancy или None
    """
    try:
        db_vacancy = await get_vacancy(db, vacancy_id, user_id)
        if not db_vacancy:
            return None

        update_data = vacancy_update.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(db_vacancy, field, value)

        await db.flush()
        await db.refresh(db_vacancy)
        return db_vacancy

    except SQLAlchemyError as e:
        logger.error(f"Database error updating vacancy {vacancy_id}: {str(e)}")
        raise


async def delete_vacancy(
    db: AsyncSession,
    vacancy_id: int,
    user_id: int = None
) -> bool:
    """
    Удаление вакансии

    Args:
        db: Асинхронная сессия БД
        vacancy_id: ID вакансии для удаления
        user_id: ID пользователя для проверки владения

    Returns:
        True если удалено, False если не найдено или нет прав
    """
    try:
        vacancy = await get_vacancy(db, vacancy_id, user_id)

        if not vacancy:
            return False

        await db.delete(vacancy)
        await db.flush()

        logger.info(f"Vacancy {vacancy_id} deleted by user {user_id}")
        return True
    except SQLAlchemyError as e:
        logger.error(f"Database error deleting vacancy {vacancy_id}: {str(e)}")
        raise
