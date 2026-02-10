from typing import Optional, Sequence, Dict, Any
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from models import Matching
from schemas import MatchingCreate


async def create_matching(db: AsyncSession, data: MatchingCreate) -> Matching:
    matching = Matching(
        user_id=data.user_id,
        resume_id=data.resume_id,
        vacancy_id=data.vacancy_id,
        skills_match_count=data.skills_match_count,
        resume_vacancy_match_count=data.resume_vacancy_match_count,
        final_score=data.final_score,
        match_data=data.match_data,
    )

    db.add(matching)
    await db.flush()
    await db.refresh(matching)

    return matching


async def get_matching_by_id(
    db: AsyncSession, match_id: int
) -> Optional[Matching]:
    stmt = (
        select(Matching)
        .options(
            joinedload(Matching.resume),
            joinedload(Matching.vacancy),
        )
        .where(Matching.id == match_id)
    )

    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def get_matchings_by_ids(
    db: AsyncSession, ids: list[int]
) -> Sequence[Matching]:
    stmt = (
        select(Matching)
        .options(joinedload(Matching.resume))
        .where(Matching.id.in_(ids))
    )
    result = await db.execute(stmt)
    return result.scalars().all()


async def get_matchings_by_interval(
    db: AsyncSession, start_id: int, end_id: int
) -> Sequence[Matching]:
    stmt = (
        select(Matching)
        .options(joinedload(Matching.resume))
        .where(Matching.id.between(start_id, end_id))
    )
    result = await db.execute(stmt)
    return result.scalars().all()


async def get_matchings_by_user(
    db: AsyncSession,
    user_id: int,
    skip: int = 0,
    limit: int = 100
) -> Sequence[Matching]:
    stmt = (
        select(Matching)
        .where(Matching.user_id == user_id)
        .order_by(Matching.created_at.desc())
        .offset(skip)
        .limit(limit)
    )

    result = await db.execute(stmt)
    return result.scalars().all()


async def get_all_matchings(
    db: AsyncSession, limit: int = 100
) -> Sequence[Matching]:
    stmt = (
        select(Matching)
        .options(joinedload(Matching.resume))
        .order_by(Matching.id.desc())
        .limit(limit)
    )
    result = await db.execute(stmt)
    return result.scalars().all()


async def update_matching(
    db: AsyncSession, match_id: int, updates: Dict[str, Any]
) -> Optional[Matching]:
    """
    Updates the Matching record by match_id.
    `updates` is a dictionary with the fields to update.
    """
    matching = await get_matching_by_id(db, match_id)
    if not matching:
        return None

    for key, value in updates.items():
        if hasattr(matching, key):
            setattr(matching, key, value)

    await db.flush()
    await db.refresh(matching)
    return matching
