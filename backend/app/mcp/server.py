from mcp.server import MCPServer
from mcp.server.auth.settings import AuthSettings

from app.core.config import get_settings
from app.mcp.auth import McpTokenVerifier
from app.mcp.prompts import OWNER_PROMPTS
from app.mcp.resources import OWNER_RESOURCES
from app.mcp.tools import OWNER_TOOLS

settings = get_settings()
mcp = MCPServer(
    "Market Mind",
    token_verifier=McpTokenVerifier(),
    auth=AuthSettings(
        issuer_url=settings.API_URL,
        resource_server_url=f"{settings.API_URL}/mcp",
        validate_token_resource=False,
    ),
)


for fn in OWNER_TOOLS:
    mcp.add_tool(fn)

for uri, fn in OWNER_RESOURCES.items():
    mcp.resource(uri, mime_type="application/json")(fn)

for fn in OWNER_PROMPTS:
    mcp.prompt()(fn)

mcp_app = mcp.streamable_http_app(streamable_http_path="/")
