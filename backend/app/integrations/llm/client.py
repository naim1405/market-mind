from langchain.chat_models import init_chat_model

from app.core.config import get_settings


def create_chat_model():
    settings = get_settings()
    return init_chat_model(
        model=settings.AI_MODEL,
        model_provider=settings.AI_PROVIDER,
        api_key=settings.AI_API_KEY,
    )


llm = create_chat_model()
