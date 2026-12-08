import os
import sys

import anyio

from app.db.session import SessionLocal
from app.mcp import dependencies
from app.mcp.server import mcp
from app.modules.mcp_tokens.repositories import McpTokenRepository
from app.modules.mcp_tokens.services import McpTokenService


async def main() -> None:
    token = os.environ.get("MARKET_MIND_TOKEN")
    if not token:
        sys.exit("Set MARKET_MIND_TOKEN to a token from Settings → Connect an AI app")
    async with SessionLocal() as session:
        verified = await McpTokenService(McpTokenRepository(session)).verify(token)
        await session.commit()
    if verified is None:
        sys.exit("MARKET_MIND_TOKEN is invalid, expired or revoked")
    dependencies.stdio_page_id = verified.page.id  # only ever set here
    await mcp.run_stdio_async()


anyio.run(main)
