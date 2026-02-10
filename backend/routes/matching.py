import asyncio
import logging
from typing import Dict, Any, List

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from crud.matching import update_matching
from db.async_database import get_async_db
from models.user import User
from core.enums import Roles
from db.database import get_db
from core.dependencies import check_access_dependency
from core.auth import get_current_user
from schemas import MatchingResponse
from schemas.matching import (
    MatchingAnalyzeRequest, MatchingAnalyzeResponse,
    MatchingSaveRequest, ResumeAnalyzeRequest, AdaptedResumePayload,
    AdaptedResumeResponse, HallucinationPreviewResponse,
    HallucinationAnalyzeRequest, SaveResponse, CleanedResumePayload,
)
from services.hallucination_check_service import HallucinationCheckService
from services.matching_service import MatchingService

logger = logging.getLogger(__name__)
router = APIRouter(
    prefix="/api/match", tags=["matching"],
    dependencies=[Depends(check_access_dependency)]
)
router.ALLOWED_ROLE = Roles.USER


@router.post("/analyze", response_model=MatchingAnalyzeResponse)
async def match_resume_vacancy_ai(
    payload: MatchingAnalyzeRequest,
    db: Session = Depends(get_db),
):
    """
    Analyze resume and vacancy compatibility using AI.
    Supports both AI normalized pipeline and Guest raw payload.
    """

    resume_data = payload.resume_data
    vacancy_data = payload.vacancy_data

    for _ in range(2):
        if isinstance(vacancy_data, dict) and "parsed_data" in vacancy_data:
            vacancy_data = vacancy_data.get("parsed_data")

    must_have_skills = MatchingService.normalize_skills(vacancy_data.get("requirements"))
    nice_to_have_skills = MatchingService.normalize_skills(vacancy_data.get("skills"))

    resume_skills = MatchingService.extract_skills_from_resume(resume_data)

    matching_result = await MatchingService.perform_skills_matching(
        db=db,
        must_have_skills=must_have_skills,
        nice_to_have_skills=nice_to_have_skills,
        resume_skills=resume_skills
    )

    experience_scores = []
    tasks = []

    exp_raw = resume_data.get("experience")

    if isinstance(exp_raw, list):
        for exp in exp_raw[:3]:
            if isinstance(exp, dict) and exp.get("description"):
                tasks.append(
                    MatchingService.evaluate_experience_relevance(
                        position=vacancy_data.get("position", ""),
                        requirements=must_have_skills,
                        experience_text=exp["description"],
                        db=db,
                    )
                )

    elif isinstance(exp_raw, str) and exp_raw.strip():
        tasks.append(
            MatchingService.evaluate_experience_relevance(
                position=vacancy_data.get("position", ""),
                requirements=must_have_skills,
                experience_text=exp_raw,
                db=db,
            )
        )

    if tasks:
        results = await asyncio.gather(*tasks, return_exceptions=True)

        for result in results:
            if isinstance(result, dict):
                experience_scores.append(result.get("relevance_score", 50))
            else:
                logger.error(f"[MATCHING] Experience eval error: {result}")
                experience_scores.append(50)

    scoring_result = MatchingService.calculate_final_score(
        matching_result=matching_result,
        experience_scores=experience_scores
    )

    missing_must_count = len(matching_result.get("missing_must", []))

    vacancy_position = (
            vacancy_data.get("position")
            or vacancy_data.get("title")
            or vacancy_data.get("job_title")
    )

    report = {
        "vacancy_position": vacancy_position,
        "summary": {
            **scoring_result,
            "skills_fit_percent": round(
                scoring_result["matching_score"] * 100, 1
            ),
            "strengths": matching_result.get("matched_must", [])[:5],
            "weaknesses": matching_result.get("missing_must", [])[:5],
        },
        "detailed_matching": matching_result,
        "experience_evaluation": {
            "scores": experience_scores,
            "average": scoring_result["experience_score"],
            "normalized": round(scoring_result["experience_score"] / 100, 3)
        } if experience_scores else None,
        "recommendations": [
            "Automatically adapt a resume to a vacancy"
            if scoring_result["decision"] == "consider_with_adaptation"
               and missing_must_count <= 1
            else "The resume fits well"
            if scoring_result["decision"] == "strong_match"
            else "Consider other candidates"
        ]
    }

    return report


@router.post("/", status_code=status.HTTP_201_CREATED)
async def save_matching(
    payload: MatchingSaveRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db),
):
    """
    Save resume and vacancy matching result.

    Stores AI-generated matching report, scoring results,
    and decision outcome for further review.
    """

    report = payload.report

    matching_result = report.get("detailed_matching", {})
    scoring_result = report.get("summary", {})

    if not matching_result or not scoring_result:
        raise HTTPException(
            status_code=400,
            detail="Invalid report structure"
        )

    matching = await MatchingService.save_matching(
        db=db,
        user_id=current_user.id,
        resume_id=payload.resume_id,
        vacancy_id=payload.vacancy_id,
        matching_result=matching_result,
        scoring_result=scoring_result,
        report=report,
    )

    return {
        "matching_id": matching.id,
        "final_score": scoring_result.get("final_score"),
        "decision": scoring_result.get("decision")
    }


@router.post("/review/analyze", response_model=Dict[str, Any])
async def ai_adapt_resume(
    payload: ResumeAnalyzeRequest,
    db: Session = Depends(get_db)
):
    """
    Generate AI-adapted resume preview.

    Creates an optimized resume version based on vacancy requirements
    and matching analysis without saving it to the database.
    """

    review_data = await MatchingService.adapt_resume_with_matching(
        db,
        payload.resume_data,
        payload.vacancy_data,
        payload.match_data
    )

    return {"review_data": review_data}


@router.post("/review/{match_id}", response_model=Dict[str, Any])
async def save_adapted_resume(
    match_id: int,
    payload: AdaptedResumePayload,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db)
):
    """
    Save AI-adapted resume for a matching.

    Persists optimized resume version into review data.
    access is limited to the matching owner.
    """
    match = await MatchingService.get_match(db, match_id)

    if not match:
        raise HTTPException(status_code=404, detail="Matching not found")

    if match.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")

    await update_matching(
        db,
        match.id,
        {"review_data": payload.review_data}
    )

    return {"match_id": match.id, "saved": True}


@router.get("/resume/{match_id}", response_model=AdaptedResumeResponse)
async def get_match_resume(
    match_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db),
):
    """
    Generate and return AI-adapted resume.

    Automatically adapts resume using vacancy data and
    saves the generated version to matching history.
    """
    match = await MatchingService.get_match(db, match_id)

    if not match:
        raise HTTPException(status_code=404, detail="Matching not found")

    if match.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")

    if not match.vacancy.processed_data:
        raise HTTPException(
            status_code=404,
            detail="Vacancy data is missing"
        )

    resume_data = match.resume.data
    vacancy_data = match.vacancy.processed_data

    sync_db = next(get_db())
    try:
        adapted_resume = await MatchingService.adapt_resume_with_ai(
            db=sync_db,
            candidate_json=resume_data,
            vacancy_json=vacancy_data
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="Failed to generate adapted resume"
        )

    await update_matching(
        db,
        match.id,
        {"adapted_resume_data": adapted_resume}
    )

    return {
        "match_id": match.id,
        "resume": adapted_resume
    }


@router.get(
    "/all", response_model=List[MatchingResponse], summary="Get all matchings"
)
async def get_all_matchings(
    skip: int = Query(0, ge=0, description="Number of items to skip"),
    limit: int = Query(
        100, ge=1, le=1000, description="Maximum number of items to return"
    ),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db),
):
    """
    Retrieve a list of all matchings for the authenticated user.

    - **skip**: Number of items to skip (default: 0).
    - **limit**: Maximum number of items to return (default: 100).
    - **current_user**: Authenticated user object.
    - **db**: Database session dependency.
    - Returns: List of vacancy objects.
    - Raises: 500 if database query fails.
    """
    try:
        matchings = await MatchingService.get_matchings_by_user(
            db, current_user.id, skip=skip, limit=limit
        )
        return matchings
    except SQLAlchemyError as e:
        logger.error(
            f"Database error getting matchings for user {current_user.id}: {str(e)}"
        )
        raise HTTPException(
            status_code=500,
            detail="Database query failed"
        )
    except Exception as e:
        logger.error(f"Unexpected error getting matchings: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )


@router.get("/{match_id}", response_model=MatchingResponse)
async def get_match(
    match_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db),
):
    """
    Retrieve matching details by ID.

    Returns full matching data including scores,
    reports, and stored resume information.
    """
    match = await MatchingService.get_match(db, match_id)

    if not match:
        raise HTTPException(status_code=404, detail="Matching not found")

    if match.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")

    return match


@router.post(
    "/review/hallucination-check/analyze",
    response_model=HallucinationPreviewResponse
)
async def hallucination_check_preview(
    payload: HallucinationAnalyzeRequest,
    db: Session = Depends(get_db),
):
    """
    Audit AI-generated resume for hallucinations and factual accuracy.
    """
    audit_result = await HallucinationCheckService.audit_ai_output(
        original_resume=payload.resume_data,
        ai_adapted_resume=payload.adapted_resume,
        db=db,
    )

    has_hallucinations = audit_result.get("has_hallucinations", False)
    hallucinated_items = audit_result.get("hallucinated_items", [])
    cleaned_resume = audit_result.get("cleaned_resume")

    if has_hallucinations and not hallucinated_items:
        has_hallucinations = False

    if has_hallucinations and hallucinated_items:
        skills_count = len(payload.adapted_resume.get("skills", []))
        confidence_score = 1.0 - (
                len(hallucinated_items) / max(skills_count, 1))
    else:
        confidence_score = 1.0

    return {
        "has_hallucinations": has_hallucinations,
        "confidence_score": confidence_score,
        "flagged_items": hallucinated_items,
        "cleaned_resume": cleaned_resume,
        "audit_result": audit_result,
    }


@router.post(
    "/review/{match_id}/hallucination-check",
    response_model=SaveResponse
)
async def save_cleaned_resume(
    match_id: int,
    payload: CleanedResumePayload,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db),
):
    """
    Save cleaned resume after hallucination validation.

    Stores verified and corrected resume version
    as final review result.
    """

    match = await MatchingService.get_match(db, match_id)

    if not match:
        raise HTTPException(status_code=404, detail="Matching not found")

    if match.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")

    await update_matching(
        db,
        match.id,
        {"review_data": payload.cleaned_resume}
    )

    return {"match_id": match.id, "saved": True}
