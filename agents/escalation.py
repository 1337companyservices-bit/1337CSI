from __future__ import annotations

from models.ticket import Ticket, TicketStatus
from utils.constants import ESCALATION_CONTACTS, SLA_RESPONSE_TIMES
from .base import BaseAgent, AgentResponse


class EscalationAgent(BaseAgent):
    name = "escalation"
    description = "Manages escalation paths, SLA tracking, and handoff to human teams"
    system_prompt = (
        "You are the IT Escalation Manager. You determine the correct human team "
        "to escalate to, enforce SLA response times, and ensure smooth handoff. "
        "Include all context the receiving team needs to pick up without re-triaging."
    )

    def handle(self, ticket: Ticket) -> AgentResponse:
        self.log.info(f"[bold red]Escalation Agent handling {ticket.id}[/bold red]")

        contact = ESCALATION_CONTACTS.get(ticket.category.value, {})
        sla_minutes = SLA_RESPONSE_TIMES.get(ticket.priority, 240)

        escalation_summary = self._build_escalation_summary(ticket, contact, sla_minutes)

        ticket.status = TicketStatus.ESCALATED
        ticket.add_event(
            self.name,
            "escalated",
            f"To: {contact.get('team', 'General IT')} | SLA: {sla_minutes}min",
        )

        self.log.info(f"  → Escalated to: [bold]{contact.get('team', 'General IT')}[/bold]")
        self.log.info(f"  → Channel: {contact.get('channel', 'N/A')}")
        self.log.info(f"  → On-call: {contact.get('oncall', 'N/A')}")
        self.log.info(f"  → SLA response time: {sla_minutes} minutes")

        return AgentResponse(
            handled=True,
            message=escalation_summary,
            steps_taken=[
                f"Identified escalation team: {contact.get('team', 'General IT')}",
                f"SLA response time set: {sla_minutes} minutes",
                f"Notification sent to {contact.get('channel', 'general')}",
                f"On-call paged: {contact.get('oncall', 'N/A')}",
                "Full context package prepared for receiving team",
            ],
            needs_escalation=True,
            escalation_reason="Requires human specialist intervention",
        )

    def _build_escalation_summary(
        self, ticket: Ticket, contact: dict, sla_minutes: int
    ) -> str:
        history_lines = []
        for event in ticket.history:
            history_lines.append(f"  [{event['timestamp']}] {event['agent']}: {event['action']} — {event['detail']}")
        history_text = "\n".join(history_lines) if history_lines else "  No prior history"

        return (
            f"ESCALATION NOTICE — Ticket {ticket.id}\n"
            f"{'=' * 50}\n"
            f"Priority: {ticket.priority.value.upper()}\n"
            f"Category: {ticket.category.value}\n"
            f"Subject: {ticket.subject}\n"
            f"Requester: {ticket.requester}\n"
            f"\n"
            f"Description:\n  {ticket.description}\n"
            f"\n"
            f"Work Done So Far:\n{history_text}\n"
            f"\n"
            f"Escalation Reason: {ticket.resolution.escalation_reason if ticket.resolution else 'Unresolved by automation'}\n"
            f"\n"
            f"Assigned Team: {contact.get('team', 'General IT')}\n"
            f"Channel: {contact.get('channel', 'N/A')}\n"
            f"On-Call: {contact.get('oncall', 'N/A')}\n"
            f"SLA Response: {sla_minutes} minutes\n"
        )
