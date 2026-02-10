import json
import logging
import redis
from datetime import datetime
from sqlalchemy.orm import Session
from core.config import Config
from services.endpoint_utils import build_endpoints_data

logger = logging.getLogger(__name__)


class CacheService:
    def __init__(self):
        try:
            self.redis = redis.Redis(
                host=Config.REDIS_HOST,
                port=Config.REDIS_PORT,
                db=Config.REDIS_DB,
                decode_responses=True,
                socket_connect_timeout=2
            )
            self.redis.ping()
            logger.info("Redis connected")
            self.is_available = True
        except Exception as e:
            logger.warning(f"Redis unavailable: {e}")
            self.redis = None
            self.is_available = False

        self.endpoints_key = "endpoints:all"
        self.pending_token_key = "pending_token:{user_id}"
        self.ttl = 86400

    def load_endpoints(self, db: Session):
        if not self.is_available:
            return
        try:
            data = build_endpoints_data(db)
            self.redis.set(self.endpoints_key, json.dumps(data), ex=self.ttl)
            logger.info(f"Cached {len(data)} endpoints")
        except Exception as e:
            logger.error(f"Failed to cache endpoints: {e}")

    def get_endpoints(self) -> list | None:
        if not self.is_available:
            return None
        try:
            raw = self.redis.get(self.endpoints_key)
            return json.loads(raw) if raw else None
        except Exception as e:
            logger.error(f"Failed to get endpoints: {e}")
            return None

    def sync_redis_with_db(self, db: Session):
        if self.is_available:
            self.load_endpoints(db)
            logger.info("Redis synced (endpoints)")

    def set_session(self, session_id: str, data: dict):
        if not self.is_available:
            return
        key = f"session:{session_id}"
        try:
            self.redis.hset(key, mapping={
                "user_id": str(data["user_id"]),
                "refresh_token": data["refresh_token"],
                "is_active": "1" if data["is_active"] else "0",
                "device_info": data.get("device_info", ""),
                "last_activity": datetime.utcnow().isoformat()
            })
            self.redis.expire(key, 30 * 86400)
            logger.debug(f"Session {session_id} cached in Redis")
        except Exception as e:
            logger.error(f"set_session error: {e}")

    def get_session(self, session_id: str) -> dict | None:
        if not self.is_available:
            return None
        key = f"session:{session_id}"
        try:
            data = self.redis.hgetall(key)
            if not data:
                return None
            return {
                "user_id": int(data["user_id"]),
                "refresh_token": data["refresh_token"],
                "is_active": data["is_active"] == "1",
                "device_info": data.get("device_info"),
            }
        except Exception as e:
            logger.error(f"get_session error: {e}")
            return None

    def deactivate_session(self, session_id: str):
        if not self.is_available:
            return
        key = f"session:{session_id}"
        try:
            self.redis.hset(key, "is_active", "0")
            logger.info(f"Session {session_id} deactivated in Redis")
        except Exception as e:
            logger.error(f"deactivate_session error: {e}")

    def set_pending_token(self, user_id: int, access: str, refresh: str):
        if not self.is_available:
            return
        key = self.pending_token_key.format(user_id=user_id)
        try:
            self.redis.hset(key, mapping={
                "access_token": access,
                "refresh_token": refresh,
                "created_at": datetime.utcnow().isoformat()
            })
            self.redis.expire(key, self.ttl)
        except Exception as e:
            logger.error(f"set_pending_token error: {e}")

    def get_pending_token(self, user_id: int) -> dict | None:
        if not self.is_available:
            return None
        key = self.pending_token_key.format(user_id=user_id)
        try:
            data = self.redis.hgetall(key)
            if not data:
                return None
            return {
                "access_token": data.get("access_token"),
                "refresh_token": data.get("refresh_token")
            }
        except Exception as e:
            logger.error(f"get_pending_token error: {e}")
            return None

    def delete_pending_token(self, user_id: int):
        if not self.is_available:
            return
        key = self.pending_token_key.format(user_id=user_id)
        try:
            self.redis.delete(key)
        except Exception as e:
            logger.error(f"delete_pending_token error: {e}")

    def flush(self):
        if self.is_available:
            self.redis.flushdb()
            logger.info("Redis flushed")

    def healthy(self) -> bool:
        return self.is_available


cache_service = CacheService()
