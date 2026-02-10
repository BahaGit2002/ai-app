import hashlib
import json
import logging
import tempfile
import os
from typing import Optional, Dict, Any

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from admin.services.ai_bundle import AIBundleFactory
from models.vacancy import VacancySourceType
from services.vacancy_parser import VacancyParser
from services.chat_service import ai_chat_service
from utils.pdf_file import extract_text_from_pdf

logger = logging.getLogger(__name__)


class VacancyAnalysisService:
    """Service for processing and analyzing vacancies."""

    @staticmethod
    def extract_text_from_source(source_type: VacancySourceType, content: str) -> Optional[str]:
        """
        Extract text from a source based on its type.
        """
        try:
            if source_type == VacancySourceType.TEXT:
                return content

            elif source_type == VacancySourceType.PDF:
                with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp:
                    if content.startswith('data:application/pdf;base64,'):
                        import base64
                        base64_data = content.split(',')[1]
                        pdf_data = base64.b64decode(base64_data)
                        tmp.write(pdf_data)
                    else:
                        with open(content, 'rb') as f:
                            tmp.write(f.read())

                    tmp_path = tmp.name

                text = extract_text_from_pdf(tmp_path)
                os.unlink(tmp_path)
                return text

            elif source_type == VacancySourceType.URL:
                return VacancyParser.parse_url(content)

            else:
                raise ValueError(f"Unsupported source type: {source_type}")

        except Exception as e:
            logger.error(f"Error extracting text from {source_type}: {str(e)}")
            return None

    @staticmethod
    async def analyze_with_ai(text: str, db: Session) -> Optional[Dict[str, Any]]:
        """
        Analyze vacancy text with AI.
        """
        try:
            if not text or len(text.strip()) < 50:
                logger.warning("Text too short for AI analysis")
                return None

            bundle = AIBundleFactory.from_module(db, "vacancy_analyze")

            result = await ai_chat_service(bundle, text)
            ai_response = result.choices[0].message.content.strip()

            try:
                parsed_data = json.loads(ai_response)
            except json.JSONDecodeError:
                logger.error(f"Invalid JSON from AI: {ai_response[:200]}...")
                return None

            text_hash = hashlib.sha256(text.encode()).hexdigest()
            final_data_for_db = {
                "parsed_data": parsed_data,
                "original_text_hash": text_hash
            }

            metadata = VacancyParser.extract_vacancy_metadata(text)
            parsed_data["_metadata"] = metadata

            return final_data_for_db

        except Exception as e:
            logger.error(f"Error analyzing with AI: {str(e)}")
            raise

    @classmethod
    async def process_vacancy(cls, source_type: VacancySourceType, content: str, db: Session) -> Dict[str, Any]:
        """
        Process a vacancy based on its source and content.
        """
        result = {
            "text": None,
            "analysis": None,
            "error": None
        }

        try:
            extracted_text = cls.extract_text_from_source(source_type, content)
            if not extracted_text:
                result["error"] = "Failed to extract text from source"
                return result

            result["text"] = extracted_text

            analyzed_data = await cls.analyze_with_ai(extracted_text, db)
            if analyzed_data:
                result["analysis"] = analyzed_data
            else:
                result["error"] = "AI analysis failed"

        except Exception as e:
            logger.error(f"Error processing vacancy: {str(e)}")
            raise

        return result