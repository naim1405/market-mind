from typing import Annotated

from fastapi import Depends

from app.db.session import SessionDep
from app.modules.mcp_tokens.repositories import McpTokenRepository
from app.modules.mcp_tokens.services import McpTokenService


def get_mcp_token_service(session: SessionDep) -> McpTokenService:
    return McpTokenService(McpTokenRepository(session))


McpTokenServiceDep = Annotated[McpTokenService, Depends(get_mcp_token_service)]
