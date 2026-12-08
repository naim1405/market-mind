import json

from mcp.server.mcpserver.prompts.base import Message, UserMessage
from mcp.shared.exceptions import MCPError
from mcp.types import INVALID_PARAMS, EmbeddedResource, TextResourceContents

from app.mcp.tools import list_low_stock_products


def whole_number(value: str, name: str, lo: int, hi: int) -> int:
    # prompt arguments arrive as raw strings; only MCPError messages reach the client
    try:
        number = int(value)
    except ValueError:
        number = None
    if number is None or not lo <= number <= hi:
        raise MCPError(
            INVALID_PARAMS, f"{name} must be a whole number from {lo} to {hi}"
        )
    return number


def attach(uri: str, data: object) -> UserMessage:
    return UserMessage(
        EmbeddedResource(
            type="resource",
            resource=TextResourceContents(
                uri=uri, mime_type="application/json", text=json.dumps(data, indent=2)
            ),
        )
    )


async def daily_briefing(last_days: str = "1") -> list[Message]:
    """Morning summary of the shop: sales, orders to ship, and what to restock."""
    days = whole_number(last_days, "last_days", 1, 365)
    return [
        attach("products://low-stock", await list_low_stock_products(threshold=5)),
        UserMessage(
            f"Give me a short briefing on my shop for the last {days} day(s).\n"
            f"1. Sales: call get_sales_summary(last_days={days}). Give order count, "
            "order value and delivered value.\n"
            "2. To ship: call list_orders(status='confirmed', limit=100). These are not yet "
            "with a courier. Group them by delivery zone and flag any placed more than 2 days ago.\n"
            "3. Restock: use the low-stock list attached above. Call out sold out products first.\n"
            "End with the 3 most important things to do today. Money is in BDT. Keep it short."
        ),
    ]


async def restock_plan(threshold: str = "5", last_days: str = "30") -> list[Message]:
    """What to reorder first and how many, from current stock and recent sales."""
    stock = whole_number(threshold, "threshold", 0, 10_000)
    days = whole_number(last_days, "last_days", 1, 365)
    return [
        attach(
            f"products://low-stock?threshold={stock}",
            await list_low_stock_products(threshold=stock),
        ),
        UserMessage(
            f"Plan my restock. Attached are products with {stock} or fewer in stock.\n"
            f"1. Call list_orders(last_days={days}, limit=100) and count units sold per "
            "product, skipping cancelled and returned orders.\n"
            "2. For each attached product, give: stock now, units sold in that period, "
            "and a suggested reorder quantity to cover the next "
            f"{days} days at the same pace.\n"
            "3. Order the list by urgency: sold out first, then fewest days of stock left.\n"
            "Products that didn't sell, say so and suggest not reordering. "
            "Don't change any product; this is a plan for me to act on."
        ),
    ]


OWNER_PROMPTS = [daily_briefing, restock_plan]
