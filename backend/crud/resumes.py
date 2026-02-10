from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from admin.models import Layout
from models.resume import Resume
from schemas import ResumeCreate, ResumeUpdate


async def get_resume(
    db: AsyncSession, resume_id: int, user_id: int | None = None
) -> Resume:
    """Get a resume. If user_id is specified, ensure the owner matches."""
    stmt = select(Resume).where(Resume.id == resume_id)

    if user_id is not None:
        stmt = stmt.where(Resume.user_id == user_id)

    result = await db.execute(stmt)
    resume = result.scalar_one_or_none()

    if resume is None:
        raise HTTPException(status_code=404, detail="Резюме не найдено")

    return resume


async def get_all_resumes(db: AsyncSession) -> list[Resume]:
    """Retrieve all resumes."""
    result = await db.execute(select(Resume))
    return result.scalars().all()


async def delete_resume(db: AsyncSession, resume_id: int) -> None:
    """Delete resume by ID."""
    resume = await db.get(Resume, resume_id)
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found")

    await db.delete(resume)


async def create_resume(
    db: AsyncSession, resume_data: ResumeCreate, user_id: int
) -> Resume:
    """Create a new resume in the database."""
    layout = await db.get(Layout, resume_data.layout_id)
    if layout is None:
        raise HTTPException(status_code=400, detail="Layout not found")

    new_resume = Resume(
        user_id=user_id,
        title=resume_data.title,
        layout_id=resume_data.layout_id,
        data=resume_data.data
    )

    db.add(new_resume)
    await db.flush()
    await db.refresh(new_resume)

    return new_resume


async def update_resume(
    db: AsyncSession, resume: Resume, request: ResumeUpdate
) -> dict:
    """Update an existing resume."""
    if request.title is not None:
        resume.title = request.title

    if request.layout_id is not None:
        layout = await db.get(Layout, request.layout_id)
        if layout is None:
            raise HTTPException(
                status_code=400,
                detail="Указанный layout_id не существует"
            )
        resume.layout_id = request.layout_id

    if request.data is not None:
        resume.data = request.data

    await db.flush()
    return {"message": "Резюме успешно обновлено"}
