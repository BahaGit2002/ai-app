import logging
import re
from typing import Optional
from core.config import Config
from services.redis_cache_service import cache_service

logger = logging.getLogger(__name__)


class GuestLimitService:
    """Сервис для управления лимитами вызовов для гостей по IP"""

    def __init__(self):
        self.redis_key_prefix = "guest_limit"

    def _get_redis_key(self, ip: str, endpoint_path: str, method: str) -> str:
        """Генерирует ключ Redis для IP + endpoint"""
        return f"{self.redis_key_prefix}:{ip}:{method}:{endpoint_path}"

    def _path_matches(self, template_path: str, actual_path: str) -> bool:
        """Проверяет соответствие пути с учетом параметров {id}"""
        pattern = re.sub(r'{[^/]+}', r'[^/]+', template_path)
        pattern = f"^{pattern}$"
        return re.match(pattern, actual_path) is not None

    def _find_limited_endpoint(self, endpoint_path: str, method: str) -> \
            Optional[dict]:
        """Находит конфигурацию лимита для эндпоинта"""
        for endpoint_config in Config.GUEST_LIMITED_ENDPOINTS:
            if (endpoint_config["method"] == method and
                    self._path_matches(
                        endpoint_config["path"], endpoint_path
                    )):
                return endpoint_config
        return None

    def is_endpoint_limited(self, endpoint_path: str, method: str) -> bool:
        """Проверяет, ограничен ли эндпоинт для гостей"""
        return self._find_limited_endpoint(endpoint_path, method) is not None

    def check_and_increment(
        self, ip: str, endpoint_path: str, method: str
    ) -> bool:
        """
        Проверяет лимит и инкрементирует счетчик вызовов для IP

        Returns:
            True - если доступ разрешен
            False - если лимит исчерпан
        """
        if not cache_service.is_available:
            logger.warning(
                "Redis unavailable, allowing guest access by default"
            )
            return True

        endpoint_config = self._find_limited_endpoint(endpoint_path, method)
        if not endpoint_config:
            return True

        max_calls = endpoint_config["max_calls"]
        redis_key = self._get_redis_key(ip, endpoint_path, method)

        try:
            current_calls = cache_service.redis.get(redis_key)

            if current_calls is None:
                cache_service.redis.set(
                    redis_key,
                    1,
                    nx=True
                )
                logger.info(
                    f"Guest IP {ip} first call to {method} {endpoint_path} (1/{max_calls})"
                )
                return True

            current_calls = int(current_calls)

            if current_calls >= max_calls:
                logger.warning(
                    f"Guest IP {ip} exceeded limit for {method} {endpoint_path} "
                    f"({current_calls}/{max_calls})"
                )
                return False

            new_count = cache_service.redis.incr(redis_key)
            logger.info(
                f"Guest IP {ip} call to {method} {endpoint_path} "
                f"({new_count}/{max_calls})"
            )
            return True

        except Exception as e:
            logger.error(f"Error checking guest limit: {e}")
            return True


guest_limit_service = GuestLimitService()
