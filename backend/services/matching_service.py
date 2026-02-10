import asyncio
import json
import logging
from typing import Dict, List, Any
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from admin.services.ai_bundle import AIBundleFactory
from crud.matching import (
    create_matching, get_matching_by_id, get_matchings_by_user,
    get_matchings_by_ids, get_matchings_by_interval, get_all_matchings,
)
from models import Matching
from schemas import MatchingCreate
from services.chat_service import ai_chat_service

logger = logging.getLogger(__name__)


class MatchingService:
    """Service for matching resumes with vacancies."""

    @classmethod
    def extract_skills_from_resume(cls, resume_data: Dict[str, Any]) -> List[str]:
        if not resume_data:
            return []

        skills_raw = resume_data.get("skills") or resume_data.get("Skills") or {}
        result = []

        if isinstance(skills_raw, str):
            result = [s.strip() for s in skills_raw.split(",") if s.strip()]

        elif isinstance(skills_raw, list):
            for item in skills_raw:
                if isinstance(item, str):
                    result.append(item.strip())
                elif isinstance(item, dict) and item.get("name"):
                    result.append(item["name"].strip())

        elif isinstance(skills_raw, dict):
            for item in skills_raw.get("items", []):
                if item.get("name"):
                    result.append(item["name"].strip())

        return list(set([s.lower() for s in result if s]))

    @staticmethod
    def normalize_skills(value) -> List[str]:
        if not value:
            return []

        if isinstance(value, str):
            return [s.strip().lower() for s in value.split(",") if s.strip()]

        if isinstance(value, list):
            result = []
            for item in value:
                if isinstance(item, str):
                    result.append(item.strip().lower())
                elif isinstance(item, dict) and item.get("name"):
                    result.append(item["name"].strip().lower())
            return result

        return []

    @classmethod
    async def perform_skills_matching(
        cls,
        db: Session,
        must_have_skills: List[str],
        nice_to_have_skills: List[str],
        resume_skills: List[str]
    ) -> Dict[str, Any]:
        """Requests LLM to perform skills matching."""
        try:
            bundle = await asyncio.to_thread(AIBundleFactory.from_module, db, "skills_matching")

            user_content = f"""
            Must have: {json.dumps(must_have_skills, ensure_ascii=False)}
            Nice to have: {json.dumps(nice_to_have_skills, ensure_ascii=False)}
            Resume skills: {json.dumps(resume_skills, ensure_ascii=False)}
            """

            result = await ai_chat_service(bundle, user_content)
            ai_response = result.choices[0].message.content.strip()

            try:
                return json.loads(ai_response)
            except json.JSONDecodeError as e:
                logger.error(f"Invalid JSON from AI: {ai_response[:200]}...")
                return cls._simple_skills_match(...)

        except Exception as e:
            logger.error(f"Error in skills matching: {str(e)}")
            return cls._simple_skills_match(
                must_have_skills, nice_to_have_skills, resume_skills
            )

    @staticmethod
    def _simple_skills_match(
        must_have: List[str], nice_to_have: List[str], resume: List[str]
    ) -> Dict[str, Any]:
        """Simple skills matching without LLM."""
        must_have_lower = [s.lower().strip() for s in must_have]
        nice_have_lower = [s.lower().strip() for s in nice_to_have]
        resume_lower = [s.lower().strip() for s in resume]

        matched_must = [s for s in must_have if
                        s.lower().strip() in resume_lower]
        missing_must = [s for s in must_have if
                        s.lower().strip() not in resume_lower]
        matched_nice = [s for s in nice_to_have if
                        s.lower().strip() in resume_lower]
        missing_nice = [s for s in nice_to_have if
                        s.lower().strip() not in resume_lower]

        return {
            "normalized_must_have": must_have,
            "normalized_nice_to_have": nice_to_have,
            "normalized_resume_skills": resume,
            "matched_must": matched_must,
            "missing_must": missing_must,
            "matched_nice": matched_nice,
            "missing_nice": missing_nice
        }

    @classmethod
    async def evaluate_experience_relevance(
        cls,
        db: Session,
        position: str,
        requirements: List[str],
        experience_text: str
    ) -> Dict[str, Any]:
        """Requests LLM to evaluate experience relevance."""
        try:
            bundle = await asyncio.to_thread(AIBundleFactory.from_module, db, "experience_relevance")

            user_content = f"""
            Vacancy: {position}
            Requirements: {', '.join(requirements[:5])}
            Experience: {experience_text[:1000]}
            """

            result = await ai_chat_service(bundle, user_content)

            if not result.choices or not result.choices[0].message.content:
                logger.error("AI returned no response in evaluate_experience_relevance")
                return {
                    "relevance_score": 50,
                    "explanation": "AI returned no response"
                }

            ai_response = result.choices[0].message.content
            if not ai_response or ai_response.isspace():
                logger.error("AI returned empty response in evaluate_experience_relevance")
                return {
                    "relevance_score": 50,
                    "explanation": "AI returned empty response"
                }
            ai_response = ai_response.strip()

            try:
                return json.loads(ai_response)
            except json.JSONDecodeError as e:
                logger.error(f"Invalid JSON from AI in evaluate_experience_relevance: {ai_response[:200]}...")
                return {
                    "relevance_score": 50,
                    "explanation": f"Invalid JSON from AI: {str(e)}"
                }

        except Exception as e:
            logger.error(f"Error evaluating experience relevance: {str(e)}")
            return {
                "relevance_score": 50,
                "explanation": "No explanation available"
            }

    @classmethod
    def calculate_final_score(
        cls, matching_result: Dict[str, Any], experience_scores: List[int]
    ) -> Dict[str, Any]:
        """Calculates final score based on matching and experience scores."""
        must_have_len = len(matching_result.get("normalized_must_have", []))
        nice_have_len = len(matching_result.get("normalized_nice_to_have", []))

        matched_must_len = len(matching_result.get("matched_must", []))
        matched_nice_len = len(matching_result.get("matched_nice", []))

        must_score = matched_must_len / must_have_len if must_have_len else 0.7
        nice_score = matched_nice_len / nice_have_len if nice_have_len else 0.5

        matching_score = (must_score**1.2) * 0.7 + (nice_score**1.1) * 0.3
        matching_score = min(matching_score, 1.0)

        avg_experience_score = max(
            experience_scores
        ) if experience_scores else 50
        normalized_experience_score = avg_experience_score / 100.0
        normalized_experience_score = min(normalized_experience_score, 0.85)

        final_score = (matching_score * 0.6) + (
                normalized_experience_score * 0.4)

        if must_score < 0.4:
            final_score *= must_score / 0.4

        if final_score >= 0.75:
            decision = "strong_match"
        elif final_score >= 0.5:
            decision = "consider_with_adaptation"
        else:
            decision = "weak_match"

        if must_score >= 0.8:
            must_status = "good"
        elif must_score >= 0.4:
            must_status = "partial"
        else:
            must_status = "poor"

        if matching_score >= 0.75:
            skills_level = "high"
        elif matching_score >= 0.5:
            skills_level = "medium"
        else:
            skills_level = "low"

        if normalized_experience_score >= 0.7:
            experience_impact = "high"
        elif normalized_experience_score >= 0.4:
            experience_impact = "medium"
        else:
            experience_impact = "low"

        why_not_strong = None
        if decision != "strong_match":
            if must_status == "poor":
                why_not_strong = "Too many missing must-have requirements"
            elif skills_level != "high":
                why_not_strong = "Insufficient skills coverage"
            elif experience_impact != "high":
                why_not_strong = "Relevant experience is limited"

        return {
            "matching_score": round(matching_score, 3),
            "experience_score": round(avg_experience_score, 1),
            "final_score": round(final_score, 3),
            "decision": decision,
            "score_breakdown": {
                "skills_weight": 0.6,
                "experience_weight": 0.4,
                "must_have_coverage": round(must_score, 3),
                "nice_to_have_coverage": round(nice_score, 3)
            },
            "explain": {
                "must_have_status": must_status,
                "skills_fit_level": skills_level,
                "experience_impact": experience_impact,
                "why_not_strong": why_not_strong
            }
        }

    @classmethod
    async def save_matching(
        cls,
        db: AsyncSession,
        user_id: int,
        resume_id: int,
        vacancy_id: int,
        matching_result: dict,
        scoring_result: dict,
        report: dict
    ):
        skills_match_count = (
                len(matching_result.get("matched_must", [])) +
                len(matching_result.get("matched_nice", []))
        )

        resume_vacancy_match_count = len(
            matching_result.get("matched_must", [])
        )

        data = MatchingCreate(
            user_id=user_id,
            resume_id=resume_id,
            vacancy_id=vacancy_id,
            skills_match_count=skills_match_count,
            resume_vacancy_match_count=resume_vacancy_match_count,
            final_score=scoring_result["final_score"],
            match_data=report,
        )

        matching = await create_matching(db=db, data=data)
        logger.info(
            "Matching created",
            extra={
                "matching_id": matching.id,
                "user_id": user_id,
                "resume_id": resume_id,
                "vacancy_id": vacancy_id,
                "final_score": data.final_score,
            }
        )
        return matching

    @staticmethod
    async def get_match(db: AsyncSession, match_id: int) -> Matching | None:
        return await get_matching_by_id(db, match_id)

    @staticmethod
    async def get_matches_by_ids(db: AsyncSession, ids: list[int]):
        return await get_matchings_by_ids(db, ids)

    @staticmethod
    async def get_matches_by_interval(
        db: AsyncSession, start_id: int, end_id: int
    ):
        return await get_matchings_by_interval(db, start_id, end_id)

    @staticmethod
    async def get_all(db: AsyncSession, limit: int = 100):
        return await get_all_matchings(db, limit)

    @staticmethod
    async def get_matchings_by_user(db: AsyncSession, user_id: int, skip: int = 0, limit: int = 100):
        return await get_matchings_by_user(db, user_id, skip, limit)

    @classmethod
    async def adapt_resume_with_ai(
        cls,
        db: Session,
        candidate_json: Dict[str, Any],
        vacancy_json: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Sends resume and vacancy JSON to LLM to adapt resume for the vacancy.
        """
        try:
            bundle = AIBundleFactory.from_module(db, "resume_improve")

            user_content = f"""
            ДАННЫЕ ДЛЯ АДАПТАЦИИ:
            
            Резюме кандидата:
            {json.dumps(candidate_json, ensure_ascii=False, indent=2)}
            
            Описание вакансии:
            {json.dumps(vacancy_json, ensure_ascii=False, indent=2)}
            """

            result = await ai_chat_service(bundle, user_content)

            ai_response = result.choices[0].message.content
            if not ai_response or ai_response.isspace():
                raise HTTPException(
                    status_code=500,
                    detail="AI returned empty response"
                )
            ai_response = ai_response.strip()

            try:
                return json.loads(ai_response)
            except json.JSONDecodeError as e:
                logger.error(f"Invalid JSON from AI: {ai_response[:200]}...")
                raise HTTPException(
                    status_code=500,
                    detail=f"Invalid JSON response from AI: {str(e)}"
                )

        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error in adapt_resume_with_ai: {str(e)}")
            raise HTTPException(
                status_code=500,
                detail=f"Failed to adapt resume: {str(e)}"
            )

    @classmethod
    async def adapt_resume_with_matching(
        cls,
        db: Session,
        candidate_json: Dict[str, Any],
        vacancy_json: Dict[str, Any],
        matching_result: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Sends resume, vacancy, and matching JSON to LLM to adapt resume.
        """
        bundle = AIBundleFactory.from_module(db, "resume_review_match")

        user_content = json.dumps(
            {
                "resume": candidate_json,
                "vacancy": vacancy_json,
                "matching": matching_result
            }, ensure_ascii=False
        )

        result = await ai_chat_service(bundle, user_content)

        ai_response = result.choices[0].message.content.strip()
        if not ai_response:
            raise HTTPException(
                status_code=500, detail="LLM returned empty response"
            )

        try:
            adapted_resume = json.loads(ai_response)
        except json.JSONDecodeError:
            raise HTTPException(
                status_code=500, detail="LLM returned invalid JSON"
            )
        return adapted_resume
