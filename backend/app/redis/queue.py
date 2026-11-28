from rq import Queue
from rq.serializers import JSONSerializer

from app.core.config import get_settings
from app.redis.connection import redis_conn

queue = Queue(
    "default",
    connection=redis_conn,
    serializer=JSONSerializer,
    default_timeout=get_settings().RQ_JOB_TIMEOUT,
)
