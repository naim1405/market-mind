import uuid

from mcp.server.mcpserver.exceptions import ResourceError, ToolError

from app.mcp.tools import get_order, get_sales_summary, list_low_stock_products


async def low_stock() -> list[dict]:
    """Products with 5 or fewer in stock, sold out ones included."""
    return await list_low_stock_products(threshold=5)


async def sales_summary() -> dict:
    """Order count and value for the last 7 days, broken down by status."""
    return await get_sales_summary(last_days=7)


async def order(order_id: str) -> dict:
    """One order with its items, customer details, courier and tracking id."""
    # template params arrive as raw strings, and the SDK hides any error that isn't ResourceError
    try:
        return await get_order(uuid.UUID(order_id))
    except ValueError:
        raise ResourceError("Not a valid order id") from None
    except ToolError as e:
        raise ResourceError(str(e)) from e


OWNER_RESOURCES = {
    "products://low-stock": low_stock,
    "reports://sales-summary": sales_summary,
    "orders://{order_id}": order,
}
