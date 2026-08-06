from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class TicketPriority(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class TicketCategory(str, Enum):
    ACCESS_IDENTITY = "access_identity"
    SOFTWARE_SUPPORT = "software_support"
    NETWORK_OPS = "network_ops"
    HARDWARE_ASSETS = "hardware_assets"
    SECURITY_INCIDENT = "security_incident"
    UNKNOWN = "unknown"


class TicketStatus(str, Enum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    ESCALATED = "escalated"
    RESOLVED = "resolved"
    CLOSED = "closed"


class Resolution(BaseModel):
    resolved_by: str
    summary: str
    steps_taken: list[str] = Field(default_factory=list)
    escalated: bool = False
    escalation_reason: str | None = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class Ticket(BaseModel):
    id: str = Field(default_factory=lambda: f"IT-{uuid.uuid4().hex[:8].upper()}")
    subject: str
    description: str
    requester: str = "unknown"
    category: TicketCategory = TicketCategory.UNKNOWN
    priority: TicketPriority = TicketPriority.MEDIUM
    status: TicketStatus = TicketStatus.OPEN
    assigned_agent: str | None = None
    resolution: Resolution | None = None
    history: list[dict[str, Any]] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    def add_event(self, agent: str, action: str, detail: str) -> None:
        self.history.append({
            "agent": agent,
            "action": action,
            "detail": detail,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        self.updated_at = datetime.now(timezone.utc)

    def resolve(self, agent: str, summary: str, steps: list[str]) -> None:
        self.resolution = Resolution(
            resolved_by=agent,
            summary=summary,
            steps_taken=steps,
        )
        self.status = TicketStatus.RESOLVED
        self.add_event(agent, "resolved", summary)

    def escalate(self, agent: str, reason: str) -> None:
        self.status = TicketStatus.ESCALATED
        self.resolution = Resolution(
            resolved_by=agent,
            summary=f"Escalated: {reason}",
            steps_taken=[],
            escalated=True,
            escalation_reason=reason,
        )
        self.add_event(agent, "escalated", reason)
