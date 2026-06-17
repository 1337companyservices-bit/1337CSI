from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

import anthropic

from models.ticket import Ticket
from utils.logger import get_logger


@dataclass
class AgentResponse:
    handled: bool
    message: str
    steps_taken: list[str] = field(default_factory=list)
    needs_escalation: bool = False
    escalation_reason: str = ""


class BaseAgent(ABC):
    name: str = "base"
    description: str = "Base agent"
    system_prompt: str = ""

    def __init__(self, client: anthropic.Anthropic | None = None):
        self.client = client or anthropic.Anthropic()
        self.model = "claude-sonnet-4-6"
        self.log = get_logger(self.name)

    def _call_llm(self, prompt: str, max_tokens: int = 1024) -> str:
        response = self.client.messages.create(
            model=self.model,
            max_tokens=max_tokens,
            system=self.system_prompt,
            messages=[{"role": "user", "content": prompt}],
        )
        return response.content[0].text

    @abstractmethod
    def handle(self, ticket: Ticket) -> AgentResponse:
        ...

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__}: {self.name}>"
