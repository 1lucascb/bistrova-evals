from bistrova.agent.prompts import ORDER_ASSISTANT_SYSTEM_PROMPT
from agno.models.groq.groq import Groq
from agno.agent import Agent
from agno.db.in_memory.in_memory_db import InMemoryDb
import os

from bistrova.agent.tools.menu import list_menu_items
from bistrova.agent.tools.order import (
    add_order_item,
    remove_order_item,
    get_current_order,
    create_payment_link,
    request_human_handoff,
)

agent = Agent(
    name="Bistrova Order Assistant",
    model=Groq(
        id="qwen/qwen3.8-27b",
        api_key=os.environ["GROQ_API_KEY"],
        temperature=0.3,
        max_tokens=999,
    ),
    instructions=ORDER_ASSISTANT_SYSTEM_PROMPT,
    db=InMemoryDb(),
    add_history_to_context=True,
    telemetry=False,
    add_datetime_to_context=False,

    tools=[
        list_menu_items,
        add_order_item,
        remove_order_item,
        get_current_order,
        create_payment_link,
        request_human_handoff
    ]
)