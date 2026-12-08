from fastapi.routing import APIRouter

from app.modules.auth.controllers import router as auth_router
from app.modules.delivery.controllers import router as delivery_router
from app.modules.facebook.webhook.controllers import router as webhook_router
from app.modules.knowledge.controllers import router as knowledge_router
from app.modules.mcp_tokens.controllers import router as mcp_tokens_router
from app.modules.orders.controllers import router as orders_router
from app.modules.overview.controllers import router as overview_router
from app.modules.pages.controllers import page_router
from app.modules.pages.controllers import router as pages_router
from app.modules.products.controllers import router as products_router
from app.modules.shipping.controllers import router as shipping_router
from app.modules.test_chat.controllers import router as test_chat_router

api_router = APIRouter(prefix="/api/v1")

api_router.include_router(auth_router)
api_router.include_router(webhook_router)
api_router.include_router(pages_router)
api_router.include_router(products_router)
api_router.include_router(orders_router)
api_router.include_router(knowledge_router)
api_router.include_router(page_router)
api_router.include_router(delivery_router)
api_router.include_router(test_chat_router)
api_router.include_router(overview_router)
api_router.include_router(shipping_router)
api_router.include_router(mcp_tokens_router)
