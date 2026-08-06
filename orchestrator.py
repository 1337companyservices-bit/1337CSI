from __future__ import annotations

import anthropic

from models.ticket import Ticket, TicketCategory
from agents import (
    TriageAgent,
    AccessIdentityAgent,
    SoftwareSupportAgent,
    NetworkOpsAgent,
    HardwareAssetsAgent,
    SecurityIncidentAgent,
    EscalationAgent,
    KnowledgeBaseAgent,
    AgentResponse,
)
from utils.logger import get_logger

log = get_logger("orchestrator")

CATEGORY_TO_AGENT = {
    TicketCategory.ACCESS_IDENTITY: AccessIdentityAgent,
    TicketCategory.SOFTWARE_SUPPORT: SoftwareSupportAgent,
    TicketCategory.NETWORK_OPS: NetworkOpsAgent,
    TicketCategory.HARDWARE_ASSETS: HardwareAssetsAgent,
    TicketCategory.SECURITY_INCIDENT: SecurityIncidentAgent,
}


class ITDepartmentOrchestrator:
    def __init__(self, client: anthropic.Anthropic | None = None):
        self.client = client or anthropic.Anthropic()
        self.triage = TriageAgent(self.client)
        self.escalation = EscalationAgent(self.client)
        self.knowledge_base = KnowledgeBaseAgent(self.client)
        self._specialist_cache: dict[TicketCategory, object] = {}

    def _get_specialist(self, category: TicketCategory):
        if category not in self._specialist_cache:
            agent_cls = CATEGORY_TO_AGENT.get(category, SoftwareSupportAgent)
            self._specialist_cache[category] = agent_cls(self.client)
        return self._specialist_cache[category]

    def process_ticket(self, ticket: Ticket) -> dict:
        log.info(f"\n{'=' * 60}")
        log.info(f"[bold]Processing ticket {ticket.id}[/bold]: {ticket.subject}")
        log.info(f"{'=' * 60}")

        # Phase 1: Check knowledge base for existing solutions
        log.info("\n[dim]Phase 1: Knowledge Base Lookup[/dim]")
        kb_result = self.knowledge_base.handle(ticket)
        if kb_result.handled and "Found" in kb_result.message:
            log.info(f"  KB hit: {kb_result.message}")

        # Phase 2: Triage — classify and route
        log.info("\n[dim]Phase 2: Triage & Classification[/dim]")
        triage_result = self.triage.handle(ticket)

        # Phase 3: Specialist handling
        log.info("\n[dim]Phase 3: Specialist Agent[/dim]")
        specialist = self._get_specialist(ticket.category)
        specialist_result = specialist.handle(ticket)

        # Phase 4: Escalation if needed
        escalation_result = None
        if specialist_result.needs_escalation:
            log.info("\n[dim]Phase 4: Escalation[/dim]")
            escalation_result = self.escalation.handle(ticket)

        # Phase 5: Store in knowledge base
        log.info("\n[dim]Phase 5: Knowledge Base Update[/dim]")
        self.knowledge_base.handle(ticket)

        # Build final result
        result = self._build_result(ticket, triage_result, specialist_result, escalation_result)

        log.info(f"\n{'=' * 60}")
        log.info(f"[bold]Ticket {ticket.id} — Final Status: {ticket.status.value.upper()}[/bold]")
        log.info(f"{'=' * 60}\n")

        return result

    def process_request(self, subject: str, description: str, requester: str = "user") -> dict:
        ticket = Ticket(subject=subject, description=description, requester=requester)
        return self.process_ticket(ticket)

    def _build_result(
        self,
        ticket: Ticket,
        triage_result: AgentResponse,
        specialist_result: AgentResponse,
        escalation_result: AgentResponse | None,
    ) -> dict:
        return {
            "ticket_id": ticket.id,
            "status": ticket.status.value,
            "category": ticket.category.value,
            "priority": ticket.priority.value,
            "assigned_agent": ticket.assigned_agent,
            "resolution": ticket.resolution.model_dump() if ticket.resolution else None,
            "escalated": escalation_result is not None,
            "escalation_details": escalation_result.message if escalation_result else None,
            "steps_taken": specialist_result.steps_taken,
            "history": ticket.history,
        }
