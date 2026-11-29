import httpx
from taskiq import SmartRetryMiddleware, TaskiqEvents, TaskiqState
from taskiq_redis import (
    RedisAsyncResultBackend,
    RedisStreamBroker,
)

from app.core.config import get_settings
from app.core.http import http_client
from app.db.session import engine

settings = get_settings()

result_backend = RedisAsyncResultBackend(
    redis_url=settings.REDIS_URL,
    result_ex_time=settings.TASK_RESULT_TTL,
)

broker = RedisStreamBroker(
    url=settings.REDIS_URL,
    queue_name="mind:tasks",
    consumer_group_name="mind:workers",
    # Recover abandoned messages after a worker crash.
    idle_timeout=15 * 60 * 1000,
    # Protect the recovery lock.
    unacknowledged_lock_timeout=30,
    # Connection pool capacity.
    max_connection_pool_size=30,
)

broker = broker.with_result_backend(result_backend)

broker = broker.with_middlewares(
    SmartRetryMiddleware(
        default_retry_count=5,
        default_delay=5,
        use_jitter=True,
        use_delay_exponent=True,
        max_delay_exponent=120,
        types_of_exceptions=(
            TimeoutError,
            ConnectionError,
            # httpx network errors (connect/read timeouts, dropped connections)
            # don't inherit from the builtins above
            httpx.TransportError,
        ),
    )
)


# the worker shares one engine and http client across all tasks; close them on exit
@broker.on_event(TaskiqEvents.WORKER_SHUTDOWN)
async def close_worker_resources(state: TaskiqState) -> None:
    await http_client.aclose()
    await engine.dispose()
