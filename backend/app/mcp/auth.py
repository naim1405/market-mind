from mcp.server.auth.provider import AccessToken

from app.db.session import SessionLocal
from app.modules.mcp_tokens.repositories import McpTokenRepository
from app.modules.mcp_tokens.services import McpTokenService


class McpTokenVerifier:
    async def verify_token(self, token: str) -> AccessToken | None:
        async with SessionLocal() as session:
            verified = await McpTokenService(McpTokenRepository(session)).verify(token)
            await session.commit()
            if verified is None:
                return None
            return AccessToken(
                token=token,
                client_id=str(verified.token.id),
                scopes=[],
                expires_at=int(verified.token.expires_at.timestamp()),
                subject=str(verified.user.id),
                claims={"page_id": str(verified.token.page_id)},
                )

