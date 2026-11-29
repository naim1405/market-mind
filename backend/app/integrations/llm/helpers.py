from langchain_core.messages import AIMessage, BaseMessage, HumanMessage

from app.modules.messages.models import Message, MessageRole


def create_history_from_messages(
    messages: list[Message],
) -> list[BaseMessage]:
    history: list[BaseMessage] = []

    for message in messages:
        if message.role == MessageRole.USER:
            history.append(HumanMessage(content=message.content))

        elif message.role == MessageRole.MODEL:
            history.append(AIMessage(content=message.content))

    return history
