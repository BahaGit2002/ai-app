from typing import Optional, Dict, Any
from functools import lru_cache

import logging
from sqlalchemy.orm import Session
from fastapi import Depends

from admin.models import PromptBundle
from core.dependencies import get_db
from admin.crud import prompt_crud, prompt_bundle_crud
from admin.schemas.prompt_bundle import BundleSchemaInfo

logger = logging.getLogger(__name__)


class PromptManager:
    """
    Сервис для работы с промптами, схемами и бандлами.
    Заменяет использование Config.PROMPTS в коде.
    """

    def __init__(self, db: Session):
        self.db = db
        self._prompt_cache: Dict[str, str] = {}
        self._bundle_cache: Dict[str, Dict[str, Any]] = {}

    def get_prompt(self, prompt_name: str, version: Optional[str] = None) -> \
            Optional[str]:
        """
        Получить промпт по имени (аналог Config.PROMPTS.get())

        Args:
            prompt_name: Имя промпта (например, "SKILLS_MATCHING")
            version: Конкретная версия (если None - берется текущая)

        Returns:
            Текст промпта или None если не найден
        """
        cache_key = f"{prompt_name}:{version or 'current'}"

        if cache_key in self._prompt_cache:
            return self._prompt_cache[cache_key]

        if version:
            prompts = prompt_crud.get_versions(self.db, name=prompt_name)
            for prompt in prompts:
                if prompt.version == version:
                    self._prompt_cache[cache_key] = prompt.content
                    return prompt.content
        else:
            prompt = prompt_crud.get_current_version(self.db, name=prompt_name)
            if prompt:
                self._prompt_cache[cache_key] = prompt.content
                return prompt.content

        # Fallback к файлам (Config.PROMPTS) если нет в БД/Это важно для обратной совместимости во время миграции
        from core.config import Config
        if hasattr(Config, 'PROMPTS') and prompt_name in Config.PROMPTS:
            fallback_content = Config.PROMPTS[prompt_name]
            logger.info(
                f"Prompt {prompt_name} not found in DB, using fallback from files"
            )
            return fallback_content

        return None

    def get_prompt_with_metadata(
        self, prompt_name: str, version: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Получить промпт с метаданными
        """
        if version:
            prompts = prompt_crud.get_versions(self.db, name=prompt_name)
            for prompt in prompts:
                if prompt.version == version:
                    return {
                        "content": prompt.content,
                        "metadata": prompt.meta,
                        "version": prompt.version,
                        "prompt_id": prompt.id,
                        "temperature": prompt.temperature,
                        "model": prompt.model
                    }
        else:
            prompt = prompt_crud.get_current_version(self.db, name=prompt_name)
            if prompt:
                return {
                    "content": prompt.content,
                    "metadata": prompt.meta,
                    "version": prompt.version,
                    "prompt_id": prompt.id,
                    "temperature": prompt.temperature,
                    "model": prompt.model
                }

        return None

    def get_bundle_for_module(self, module_name: str) -> Optional[
        Dict[str, Any]]:
        """
        Получить активный бандл для модуля

        Args:
            module_name: Имя модуля (например, "resume_checker")

        Returns:
            Словарь с промптом и схемами или None
        """
        cache_key = f"bundle:{module_name}"

        if cache_key in self._bundle_cache:
            return self._bundle_cache[cache_key]

        bundle = prompt_bundle_crud.get_active_for_module(
            self.db, module_name=module_name
        )
        if not bundle:
            return None

        if not bundle.prompt or not bundle.prompt_schemas:
            bundle = prompt_bundle_crud.get_with_details(self.db, id=bundle.id)
            if not bundle:
                return None

        result = self._build_bundle_response(bundle)

        self._bundle_cache[cache_key] = result
        return result

    def _build_bundle_response(self, bundle: PromptBundle) -> Dict[str, Any]:
        prompt = bundle.prompt

        schemas = []
        for ps in sorted(bundle.prompt_schemas, key=lambda x: x.order):
            if ps.schema:
                schemas.append(
                    BundleSchemaInfo(
                        id=ps.schema.id,
                        name=ps.schema.name,
                        title=ps.schema.title,
                        order=ps.order,
                        is_required=ps.is_required,
                        content=ps.schema.content
                    )
                )

        return {
            "bundle_id": bundle.id,
            "bundle_name": bundle.name,
            "prompt": {
                "id": prompt.id,
                "name": prompt.name,
                "content": prompt.content,
                "metadata": prompt.meta,
                "version": prompt.version,
                "temperature": prompt.temperature,
                "model": prompt.model
            },
            "schemas": schemas,
            "module_name": bundle.module_name,
            "weight": bundle.weight
        }

    def format_prompt(self, prompt_name: str, **kwargs) -> Optional[str]:
        """
        Форматирование промпта с подстановкой значений

        Args:
            prompt_name: Имя промпта
            **kwargs: Значения для подстановки

        Returns:
            Отформатированный промпт или None
        """
        template = self.get_prompt(prompt_name)
        if not template:
            logger.warning(f"Prompt '{prompt_name}' not found")
            return None

        try:
            return template.format(**kwargs)
        except KeyError as e:
            logger.error(f"Missing parameter for prompt '{prompt_name}': {e}")
            raise ValueError(
                f"Missing required parameter for prompt {prompt_name}: {e}"
            )
        except Exception as e:
            logger.error(f"Error formatting prompt '{prompt_name}': {e}")
            return template

    def increment_usage(self, prompt_id: int, tokens_used: int) -> None:
        """
        Увеличить счетчик использования промпта

        Args:
            prompt_id: ID промпта
            tokens_used: Количество использованных токенов
        """
        prompt_crud.increment_usage(
            self.db, prompt_id=prompt_id, tokens_used=tokens_used
        )

    def clear_cache(self) -> None:
        """Очистить кэш промптов и бандлов"""
        self._prompt_cache.clear()
        self._bundle_cache.clear()


# Dependency для FastAPI
@lru_cache()
def get_prompt_manager(db: Session = Depends(get_db)) -> PromptManager:
    return PromptManager(db)
