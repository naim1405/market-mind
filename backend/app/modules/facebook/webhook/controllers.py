from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import PlainTextResponse

from app.core.config import get_settings
from app.modules.facebook.webhook.dependencies import verify_meta_signature
from app.modules.facebook.webhook.schemas import WebhookPayloadSchema
from app.workers.tasks.facebook import reply_to_page_message_task

router = APIRouter(prefix="/facebook/webhook", tags=["webhook"])


# webhook verification endpoint
@router.get("/")
async def verify_callback(req: Request):
    setting = get_settings()
    params = req.query_params

    mode = params.get("hub.mode")
    token = params.get("hub.verify_token")
    challenge = params.get("hub.challenge")

    if mode == "subscribe" and token == setting.META_WEBHOOK_TOKEN:
        return PlainTextResponse(challenge, status_code=200)

    raise HTTPException(status_code=403, detail="Verification failed")


# webhook callback endpoint
@router.post("/", dependencies=[Depends(verify_meta_signature)])
async def webhook_callback(payload: WebhookPayloadSchema):
    if payload.object != "page":
        raise HTTPException(status_code=404, detail="Unsupported object")

    for entry in payload.entry:
        for event in entry.messaging:
            # only handle text messages sent by customers, skip our own echoes
            if event.message and event.message.text and not event.message.is_echo:
                await reply_to_page_message_task.kiq(event.model_dump())

    return {"message": "EVENT_RECEIVED"}
