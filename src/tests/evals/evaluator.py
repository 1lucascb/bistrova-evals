
from typing import Any
from uuid import uuid4

from agno.agent import Agent
from agno.models.message import Message
from pydantic import BaseModel, Field


class TokenUsage(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0


class EvaluationResult(BaseModel):
    session_id: str
    response: str = ""
    messages: list[dict[str, Any]] = Field(default_factory=list)
    tool_calls: list[dict[str, Any]] = Field(default_factory=list)
    token_usage: TokenUsage = Field(default_factory=TokenUsage)

    @property
    def total_tokens(self) -> int:
        return self.token_usage.total_tokens

    def tool_names(self) -> list[str]:
        return [tool["name"] for tool in self.tool_calls]

    def conversation_text(self) -> str:
        lines = []

        for message in self.messages:
            role = message.get("role", "unknown").upper()
            content = message.get("content")

            if content:
                lines.append(f"[{role}] {content}")

            for tool_call in message.get("tool_calls", []) or []:
                lines.append(f"[TOOL CALL] {tool_call}")

            if message.get("tool_result"):
                lines.append(f"[TOOL RESULT] {message['tool_result']}")

        return "\n".join(lines)


class AgentEvaluator:
    def __init__(self, agent: Agent):
        self.agent = agent

    def run(
        self,
        input: str | list[dict[str, Any]],
        session_id: str | None = None,
    ) -> EvaluationResult:
        session_id = session_id or str(uuid4())

        if isinstance(input, str):
            agent_input = input
        else:
            agent_input = [
                Message(**message)
                for message in input
            ]

        run = self.agent.run(
            input=agent_input,
            user_id="evaluator",
            session_id=session_id,
        )

        return self._normalize(run, session_id)

    def _normalize(self, run: Any, session_id: str) -> EvaluationResult:
        metrics = run.metrics

        messages = getattr(run, "messages", []) or []
        tools = getattr(run, "tools", []) or []

        return EvaluationResult(
            session_id=session_id,
            response=str(run.content or ""),
            messages=[
                self._serialize(message)
                for message in messages
            ],
            tool_calls=[
                {
                    "name": tool.tool_name,
                    "arguments": self._serialize(tool.tool_args),
                    "result": self._serialize(tool.result),
                }
                for tool in tools
            ],
            token_usage=TokenUsage(
                input_tokens=metrics.input_tokens or 0 if metrics else 0,
                output_tokens=metrics.output_tokens or 0 if metrics else 0,
                total_tokens=metrics.total_tokens or 0 if metrics else 0,
            ),
        )

    @staticmethod
    def _serialize(value: Any) -> Any:
        if hasattr(value, "model_dump"):
            return value.model_dump(mode="json", exclude_none=True)

        if hasattr(value, "to_dict"):
            return value.to_dict()

        if isinstance(value, (str, int, float, bool, list, dict)) or value is None:
            return value

        return str(value)
