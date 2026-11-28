from redis import Redis

from app.core.config import get_settings

settins = get_settings()

redis_conn = Redis.from_url(settins.REDIS_URL, decode_responses=False)
