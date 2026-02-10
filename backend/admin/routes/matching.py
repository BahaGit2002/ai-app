import logging
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from db.async_database import get_async_db
from core.auth import get_current_user
from models.user import User
from schemas import MatchingResumeResponse
from services.matching_service import MatchingService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/match")


@router.get("", response_model=list[MatchingResumeResponse])
async def get_matches(
    ids: list[int] | None = Query(default=None),
    start_id: int | None = None,
    end_id: int | None = None,
    limit: int = 100,
    db: AsyncSession = Depends(get_async_db),
    current_admin: User = Depends(get_current_user),
):
    """
    Retrieve matching data with flexible filtering.

    Requires admin access.

    Parameters:
    - **ids**: List of specific match IDs to retrieve
    - **start_id**: Starting ID for range query
    - **end_id**: Ending ID for range query
    - **limit**: Maximum number of results (default: 100)

    Returns list of matches with resume data.
    """
    if ids:
        matches = await MatchingService.get_matches_by_ids(db, ids)
    elif start_id is not None and end_id is not None:
        matches = await MatchingService.get_matches_by_interval(db, start_id, end_id)
    else:
        matches = await MatchingService.get_all(db, limit)

    return [
        {
            "match_id": m.id,
            "resume": m.resume,
        }
        for m in matches
    ]
