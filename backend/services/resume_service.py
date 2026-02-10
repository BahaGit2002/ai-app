from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from crud.users import get_user
from db.database import get_db
from models.user import Log
from crud.resumes import create_resume
from services.user import load_bio_from_resume


async def create_resume_with_bio(
    db: AsyncSession,
    resume_data,
    target_user_id: int,
    actor_user_id: int
):
    """
    Unified resume creation logic for both user and admin.
    Includes validation, biography loading, and logging.
    """

    sync_db = next(get_db())
    target_user = get_user(sync_db, target_user_id)
    if not target_user:
        raise HTTPException(status_code=404, detail=f"User with id={target_user_id} not found")

    try:
        resume = await create_resume(db, resume_data, target_user_id)
        await load_bio_from_resume(db, target_user, resume)

        db.add(Log(
            user_id=actor_user_id,
            action="create_resume",
            source="user_action",
            details=f"User {actor_user_id} created resume {resume.id} for user {target_user_id}"
        ))

        await db.flush()
        await db.refresh(resume)
        return resume

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=500, detail="Failed to create resume")
