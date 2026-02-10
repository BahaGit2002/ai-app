import json
import logging
from fastapi import HTTPException
from starlette import status

logger = logging.getLogger(__name__)


def validate_ai_response(content: str) -> dict:
    """
    Валидирует и парсит ответ от AI.

    Args:
        content: JSON-строка от AI

    Returns:
        Парсированный словарь

    Raises:
        HTTPException: Если JSON невалиден
    """
    try:
        content = content.strip()
        if not content:
            raise ValueError("Empty response from AI")

        parsed_data = json.loads(content)
        logger.debug(f"AI response parsed successfully, keys: {list(parsed_data.keys())}")
        return parsed_data
    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON from AI: {e}. Content preview: {content[:200]}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Invalid JSON response from AI: {str(e)}"
        )
    except Exception as e:
        logger.error(f"Error parsing AI response: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error processing AI response: {str(e)}"
        )
