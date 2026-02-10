import logging
from openai import AsyncOpenAI

from admin.services.ai_bundle import AIBundle
from core.config import Config

logger = logging.getLogger(__name__)

async_client = AsyncOpenAI(
    api_key=Config.API_KEY,
    base_url=Config.BASE_URL,
)


async def ai_chat_service(bundle: AIBundle, user_content: str):
    """
    Обрабатывает текст через AI сервис.

    Args:
        bundle: AI бандл с конфигурацией
        user_content: Текст для обработки

    Returns:
        Результат обработки AI

    Raises:
        Exception: При ошибке взаимодействия с AI сервисом
    """
    try:
        logger.info(f"Начало обработки текста через AI. Длина текста: {len(user_content)} символов")
        messages = bundle.build_messages(user_content)

        chat_completion = await async_client.chat.completions.create(
            model=bundle.model,
            messages=messages,
            temperature=bundle.temperature,
            response_format={"type": "json_object"}
        )

        logger.info(
            f"AI обработка завершена. Модель: {bundle.model}, токены использовано: {chat_completion.usage.total_tokens}")
        return chat_completion
    except Exception as e:
        logger.error(f"Ошибка при обработке текста через AI: {str(e)}", exc_info=True)
        raise
