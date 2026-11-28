import logging

from rq import Worker
from rq.serializers import JSONSerializer

from app.redis.connection import redis_conn
from app.redis.queue import queue

logging.basicConfig(level=logging.INFO)

if __name__ == "__main__":
    worker = Worker(
        [queue],
        connection=redis_conn,
        serializer=JSONSerializer,
    )

    worker.work(
        with_scheduler=True,
        logging_level="INFO",
    )
