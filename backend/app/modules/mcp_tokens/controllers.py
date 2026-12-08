import uuid

from fastapi import APIRouter, status

from app.modules.mcp_tokens.dependencies import McpTokenServiceDep
from app.modules.mcp_tokens.schemas import (
    McpTokenCreate,
    McpTokenCreated,
    McpTokenResponse,
)
from app.modules.pages.dependencies import PageIdDep
from app.modules.users.dependencies import ShopOwnerDep

router = APIRouter(prefix="/pages/{page_id}/mcp-tokens", tags=["mcp tokens"])


@router.post("/", response_model=McpTokenCreated, status_code=status.HTTP_201_CREATED)
async def create_mcp_token(
    page_id: PageIdDep,
    user: ShopOwnerDep,
    data: McpTokenCreate,
    service: McpTokenServiceDep,
):
    token, raw = await service.create(page_id, user.id, data.name)
    return McpTokenCreated(
        **McpTokenResponse.model_validate(token).model_dump(), token=raw
    )


@router.get("/", response_model=list[McpTokenResponse])
async def list_mcp_tokens(page_id: PageIdDep, service: McpTokenServiceDep):
    return await service.list_tokens(page_id)


@router.delete("/{token_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_mcp_token(
    page_id: PageIdDep, token_id: uuid.UUID, service: McpTokenServiceDep
):
    await service.revoke(page_id, token_id)
