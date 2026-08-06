from __future__ import annotations

from models.ticket import Ticket
from .base import BaseAgent, AgentResponse


PROCEDURES: dict[str, dict] = {
    "laptop_replacement": {
        "match": ["laptop", "replacement", "new laptop", "broken laptop", "upgrade laptop"],
        "steps": [
            "Verify replacement eligibility (warranty, refresh cycle, damage report)",
            "Check inventory for available matching hardware",
            "Create asset transfer record in ITAM system",
            "Image new device with standard SOE (Standard Operating Environment)",
            "Migrate user data from old device (if recoverable)",
            "Enroll device in MDM (Intune/JAMF)",
            "Configure user profile and applications",
            "Schedule handoff with user and collect old device",
            "Update asset records (assign new, retire old)",
        ],
        "resolution": "Replacement laptop provisioned and deployed to user.",
    },
    "monitor_request": {
        "match": ["monitor", "display", "screen", "second monitor", "dual monitor"],
        "steps": [
            "Verify request approval and budget allocation",
            "Check warehouse inventory for available monitors",
            "Verify compatibility with user's docking station/laptop",
            "Order if not in stock (standard: Dell P2422H or equivalent)",
            "Schedule delivery and setup",
            "Update asset inventory with assignment",
        ],
        "resolution": "Monitor request fulfilled and asset inventory updated.",
    },
    "peripheral_request": {
        "match": ["keyboard", "mouse", "headset", "webcam", "dock", "docking", "cable", "charger"],
        "steps": [
            "Verify item is on standard peripherals catalog",
            "Check immediate availability in IT supply room",
            "If in stock, prepare for pickup/delivery",
            "If not in stock, create purchase order",
            "Update asset tracking for serialized items",
            "Provide user with pickup location or delivery ETA",
        ],
        "resolution": "Peripheral request fulfilled.",
    },
    "hardware_repair": {
        "match": ["broken", "damaged", "cracked", "not working", "hardware issue", "repair"],
        "steps": [
            "Assess damage — is it under warranty?",
            "If warranty: initiate RMA with manufacturer",
            "If out of warranty: get repair quote vs replacement cost",
            "Provide loaner device if repair will take >1 business day",
            "Track repair status with vendor",
            "Test repaired device before returning to user",
            "Update asset records with repair history",
        ],
        "resolution": "Hardware repair initiated. User provided loaner if needed.",
    },
    "new_hire_hardware": {
        "match": ["new hire", "onboarding", "equipment", "setup workstation", "new employee"],
        "steps": [
            "Receive hardware request from onboarding checklist",
            "Allocate standard hardware kit (laptop, monitor, dock, peripherals)",
            "Image laptop with department-specific SOE",
            "Pre-configure user account and applications",
            "Set up workstation at assigned desk (if office-based)",
            "Ship hardware kit (if remote employee)",
            "Create asset records and assign to new user",
            "Prepare welcome guide with hardware setup instructions",
        ],
        "resolution": "New hire hardware kit provisioned and ready for day one.",
    },
}


class HardwareAssetsAgent(BaseAgent):
    name = "hardware_assets"
    description = "Manages hardware requests, asset lifecycle, and equipment procurement"
    system_prompt = (
        "You are an IT Hardware & Asset Management specialist. You handle "
        "equipment requests, hardware repairs, asset tracking, procurement, "
        "and lifecycle management. Track all assets in the ITAM system and "
        "maintain accurate inventory records."
    )

    def handle(self, ticket: Ticket) -> AgentResponse:
        self.log.info(f"[bold yellow]Hardware & Assets handling {ticket.id}[/bold yellow]")
        ticket.assigned_agent = self.name

        procedure = self._match_procedure(ticket)
        if procedure:
            return self._execute_procedure(ticket, procedure)

        return self._llm_handle(ticket)

    def _match_procedure(self, ticket: Ticket) -> dict | None:
        text = f"{ticket.subject} {ticket.description}".lower()
        best_match = None
        best_score = 0
        for name, proc in PROCEDURES.items():
            score = sum(1 for kw in proc["match"] if kw in text)
            if score > best_score:
                best_score = score
                best_match = proc
        return best_match if best_score > 0 else None

    def _execute_procedure(self, ticket: Ticket, procedure: dict) -> AgentResponse:
        self.log.info("  → Matched hardware procedure, executing steps")
        for step in procedure["steps"]:
            ticket.add_event(self.name, "procedure_step", step)
            self.log.info(f"    ✓ {step}")

        ticket.resolve(self.name, procedure["resolution"], procedure["steps"])
        return AgentResponse(
            handled=True,
            message=procedure["resolution"],
            steps_taken=procedure["steps"],
        )

    def _llm_handle(self, ticket: Ticket) -> AgentResponse:
        prompt = (
            f"As a hardware/asset management specialist, handle this request:\n\n"
            f"Subject: {ticket.subject}\n"
            f"Description: {ticket.description}\n\n"
            f"Provide steps to fulfill. If this requires budget approval >$500 "
            f"or vendor coordination, say ESCALATE: <reason>"
        )
        try:
            result = self._call_llm(prompt)
            if "ESCALATE:" in result:
                reason = result.split("ESCALATE:")[1].strip()
                return AgentResponse(
                    handled=False,
                    message=reason,
                    needs_escalation=True,
                    escalation_reason=reason,
                )
            ticket.resolve(self.name, result, ["LLM-guided hardware process"])
            return AgentResponse(handled=True, message=result, steps_taken=["LLM-guided hardware process"])
        except Exception as e:
            return AgentResponse(
                handled=False,
                message=f"Failed to process: {e}",
                needs_escalation=True,
                escalation_reason=f"Agent error: {e}",
            )
