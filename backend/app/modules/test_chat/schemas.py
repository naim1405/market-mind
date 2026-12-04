from typing import Any

from pydantic import BaseModel, Field, model_validator

from app.modules.messages.models import MessageRole

# same window the live webhook sends to the model
HISTORY_LIMIT = 20


class TestChatMessage(BaseModel):
    role: MessageRole
    content: str = Field(min_length=1, max_length=2000)


# stateless: the dashboard keeps the conversation and sends it every turn
class TestChatRequest(BaseModel):
    messages: list[TestChatMessage] = Field(min_length=1, max_length=HISTORY_LIMIT)

    @model_validator(mode="after")
    def ends_with_customer(self):
        if self.messages[-1].role != MessageRole.USER:
            raise ValueError("The last message must be the customer's")
        return self


# one tool the assistant used for this reply: the "why it answered that" view
class TestChatStep(BaseModel):
    tool: str
    args: dict[str, Any]
    result: Any


class TestChatResponse(BaseModel):
    reply: str
    steps: list[TestChatStep]
