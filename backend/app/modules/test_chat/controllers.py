from fastapi import APIRouter

from app.modules.pages.dependencies import PageIdDep
from app.modules.test_chat.dependencies import TestChatServiceDep
from app.modules.test_chat.schemas import TestChatRequest, TestChatResponse

router = APIRouter(prefix="/pages/{page_id}/test-chat", tags=["test chat"])


# the owner chats with their assistant as a customer would; nothing is kept or sent
@router.post("", response_model=TestChatResponse)
async def test_chat(
    page_id: PageIdDep, data: TestChatRequest, service: TestChatServiceDep
):
    return await service.reply(page_id, data.messages)
