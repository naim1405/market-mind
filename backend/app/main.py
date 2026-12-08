import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api.v1.router import api_router
from app.core.config import Settings, get_settings
from app.core.exceptions.handlers import register_exception_handlers
from app.core.http import http_client
from app.db.session import SessionDep, SessionLocal
from app.mcp.server import mcp
from app.modules.users.repositories import UserRepository
from app.workers.broker import broker

settings = get_settings()
logger = logging.getLogger("uvicorn.error")

worker_process = None

mcp_app = mcp.streamable_http_app()

# no admin sign-up endpoint: the admin registers normally, then ADMIN_EMAIL promotes them on deploy
async def promote_admin(email: str) -> None:
    async with SessionLocal() as session:
        promoted = await UserRepository(session).promote_to_admin(email)
        await session.commit()
    if not promoted:
        logger.warning("ADMIN_EMAIL %s isn't registered yet; register, then restart", email)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # startup code
    async with mcp.session_manager.run():
        try:
            if not broker.is_worker_process:
                await broker.startup()
            if settings.ADMIN_EMAIL:
                await promote_admin(settings.ADMIN_EMAIL)
            yield
        # shutdown code
        finally:
            if not broker.is_worker_process:
                await broker.shutdown()
            await http_client.aclose()

app = FastAPI(title=settings.APP_NAME, lifespan=lifespan)
# credentials: the dashboard must send the refresh cookie to /auth/refresh
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_URL],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
register_exception_handlers(app)
app.include_router(api_router)


@app.get("/health")
async def health_check(settings: Settings = Depends(get_settings)) -> dict:
    return {"status": "ok", "app_name": settings.APP_NAME, "debug": settings.DEBUG, "port": settings.PORT}

@app.get("/health/db")
async def health_check_db(session: SessionDep) -> dict:
    result = await session.execute(text("SELECT version();"))
    version= result.scalar()
    ext = await session.execute(text("SELECT extversion FROM pg_extension WHERE extname = 'vector'"))
    has_vector = ext.scalar_one_or_none() is not None
    return {"status": "ok", "db_version": version, "vector_extension":has_vector} 

app.mount("/", mcp_app)
