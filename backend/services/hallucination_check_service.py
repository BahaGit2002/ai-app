import asyncio
import json
import logging
from typing import Dict, Any
from sqlalchemy.orm.session import Session

from admin.services.ai_bundle import AIBundleFactory
from services.chat_service import ai_chat_service

logger = logging.getLogger(__name__)


class HallucinationCheckService:
    """Service for detecting hallucinations in AI-generated resume adaptations."""

    @classmethod
    def check_resume_hallucinations(
        cls,
        original_resume: Dict[str, Any],
        ai_adapted_resume: Dict[str, Any],
        vacancy_context: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        ...

    def audit_ai_result(
        self,
        ai_adapted_resume: Dict[str, Any],
        original_resume: Dict[str, Any],
        vacancy_context: Dict[str, Any] = None
    ):
        ...

    @classmethod
    async def audit_ai_output(
        cls,
        db: Session,
        original_resume: Dict[str, Any],
        ai_adapted_resume: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Sends original and AI-adapted resume to LLM to detect hallucinations.
        """
        try:
            bundle = await asyncio.to_thread(
                AIBundleFactory.from_module, db, "hallucination_check"
            )

            user_content = f"""
                ОРИГИНАЛЬНОЕ РЕЗЮМЕ (источник правды):
                {json.dumps(original_resume, ensure_ascii=False, indent=2)}

                AI-Адаптированное резюме:
                {json.dumps(ai_adapted_resume, ensure_ascii=False, indent=2)}
            """

            result = await ai_chat_service(bundle, user_content)

            if not result.choices or not result.choices[0].message.content:
                logger.error("AI returned empty response in hallucination check")
                raise ValueError("AI returned empty response")

            ai_response = result.choices[0].message.content.strip()

            try:
                return json.loads(ai_response)
            except json.JSONDecodeError as e:
                logger.error(f"Invalid JSON from AI in hallucination check: {ai_response[:200]}...")
                raise ValueError(f"Invalid JSON from AI: {str(e)}")

        except Exception as e:
            logger.error(
                "Hallucination audit failed",
                extra={"error": str(e)},
            )

            return {
                "has_hallucinations": False,
                "hallucinated_items": [],
                "cleaned_resume": ai_adapted_resume,
            }
