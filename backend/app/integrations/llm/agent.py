import json
from typing import Any

from langchain_core.messages import BaseMessage, ToolMessage
from pydantic import ValidationError

from app.core.exceptions.errors import AppError
from app.integrations.llm.client import llm
from app.integrations.llm.tools import TOOLS, ToolContext

llm_with_tools = llm.bind_tools(TOOLS)
TOOLS_BY_NAME = {t.name: t for t in TOOLS}

# a confused model can call tools forever; stop and hand over to a human
MAX_TOOL_ROUNDS = 5
FALLBACK_REPLY = "Sorry, let me check with the team and get back to you shortly."


async def run_agent(messages: list[BaseMessage], ctx: ToolContext) -> str:
    for _ in range(MAX_TOOL_ROUNDS):
        response = await llm_with_tools.ainvoke(messages)
        messages.append(response)

        if not response.tool_calls:
            return response.text or FALLBACK_REPLY

        # every tool_call id must get a ToolMessage back, or the next call is rejected
        for call in response.tool_calls:
            result = await run_tool(call, ctx)
            messages.append(
                # default=str: prices are Decimal and ids are UUID
                ToolMessage(content=json.dumps(result, default=str), tool_call_id=call["id"])
            )

    return FALLBACK_REPLY


async def run_tool(call: dict, ctx: ToolContext) -> Any:
    tool = TOOLS_BY_NAME.get(call["name"])
    if tool is None:
        return {"error": f"Unknown tool {call['name']}."}
    try:
        # savepoint: a tool that fails halfway can't leave partial writes behind
        async with ctx.session.begin_nested():
            return await tool.ainvoke({**call["args"], "ctx": ctx})
    except AppError as e:
        return {"error": str(e)}
    except ValidationError as e:
        # model sent bad arguments; tell it so it can retry
        return {"error": f"Invalid arguments: {e.errors(include_url=False)}"}
