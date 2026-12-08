from mcp.server import MCPServer

from app.mcp.tools import OWNER_TOOLS

mcp = MCPServer(
    "Market Mind",
)


for fn in OWNER_TOOLS:
    mcp.add_tool(fn)

mcp_app = mcp.streamable_http_app(streamable_http_path="/")
