from __future__ import annotations

from models.ticket import Ticket, TicketCategory, TicketPriority, TicketStatus
from .base import BaseAgent, AgentResponse


CATEGORY_KEYWORDS: dict[TicketCategory, list[str]] = {
    TicketCategory.ACCESS_IDENTITY: [
        "password", "reset", "login", "mfa", "2fa", "access", "permission",
        "locked out", "account", "sso", "active directory", "ad", "ldap",
        "onboarding", "offboarding", "new hire", "termination", "role",
        "group", "oauth", "saml", "vpn credentials",
    ],
    TicketCategory.SOFTWARE_SUPPORT: [
        "install", "update", "crash", "error", "application", "software",
        "license", "outlook", "teams", "office", "adobe", "slack", "zoom",
        "browser", "plugin", "extension", "slow", "freeze", "unresponsive",
        "blue screen", "bsod", "driver",
    ],
    TicketCategory.NETWORK_OPS: [
        "network", "wifi", "internet", "dns", "dhcp", "connectivity",
        "firewall", "port", "latency", "packet loss", "switch", "router",
        "vlan", "vpn", "proxy", "bandwidth", "outage", "down",
    ],
    TicketCategory.HARDWARE_ASSETS: [
        "laptop", "new laptop", "macbook", "imac", "desktop", "workstation",
        "tablet", "ipad", "monitor", "keyboard", "mouse", "dock",
        "docking station", "printer", "scanner", "headset", "webcam", "phone",
        "cable", "charger", "replacement", "broken", "damaged",
        "new equipment", "asset", "inventory", "warranty",
    ],
    TicketCategory.SECURITY_INCIDENT: [
        "phishing", "malware", "virus", "ransomware", "breach", "suspicious",
        "compromised", "unauthorized", "data leak", "incident", "threat",
        "vulnerability", "exploit", "spam", "spoofing", "security",
    ],
}

PRIORITY_KEYWORDS: dict[TicketPriority, list[str]] = {
    TicketPriority.CRITICAL: [
        "outage", "down", "breach", "ransomware", "entire team",
        "all users", "production", "critical", "emergency", "urgent",
        "ceo", "executive", "board",
    ],
    TicketPriority.HIGH: [
        "locked out", "cannot work", "blocked", "deadline", "asap",
        "high priority", "multiple users", "department",
    ],
    TicketPriority.LOW: [
        "when you get a chance", "low priority", "nice to have",
        "cosmetic", "minor", "someday",
    ],
}


class TriageAgent(BaseAgent):
    name = "triage"
    description = "Classifies and routes incoming IT requests"
    system_prompt = (
        "You are an IT triage specialist. Your job is to classify incoming "
        "IT support requests by category and priority, then route them to "
        "the correct specialist team. Be decisive and accurate."
    )

    def handle(self, ticket: Ticket) -> AgentResponse:
        self.log.info(f"[bold cyan]Triaging ticket {ticket.id}[/bold cyan]: {ticket.subject}")

        category = self._classify_category(ticket)
        priority = self._classify_priority(ticket)

        ticket.category = category
        ticket.priority = priority
        ticket.status = TicketStatus.IN_PROGRESS
        ticket.add_event(self.name, "classified", f"category={category.value}, priority={priority.value}")

        self.log.info(
            f"  → Category: [yellow]{category.value}[/yellow] | "
            f"Priority: [red]{priority.value}[/red]"
        )

        return AgentResponse(
            handled=True,
            message=f"Classified as {category.value} with {priority.value} priority",
            steps_taken=[
                f"Analyzed request: '{ticket.subject}'",
                f"Assigned category: {category.value}",
                f"Assigned priority: {priority.value}",
                "Routed to specialist agent",
            ],
        )

    def _classify_category(self, ticket: Ticket) -> TicketCategory:
        text = f"{ticket.subject} {ticket.description}".lower()
        matches: dict[TicketCategory, list[str]] = {
            category: [kw for kw in keywords if kw in text]
            for category, keywords in CATEGORY_KEYWORDS.items()
        }
        best_count = max(len(kws) for kws in matches.values())
        if best_count == 0:
            return self._llm_classify_category(ticket)

        tied = [cat for cat, kws in matches.items() if len(kws) == best_count]
        if len(tied) == 1:
            return tied[0]

        # Tie: prefer the category with more matched-keyword evidence
        # (longer keywords are more specific), then ask the LLM to decide.
        by_evidence = sorted(tied, key=lambda cat: sum(len(kw) for kw in matches[cat]), reverse=True)
        if sum(len(kw) for kw in matches[by_evidence[0]]) > sum(len(kw) for kw in matches[by_evidence[1]]):
            return by_evidence[0]
        return self._llm_classify_category(ticket, candidates=tied) or by_evidence[0]

    def _classify_priority(self, ticket: Ticket) -> TicketPriority:
        text = f"{ticket.subject} {ticket.description}".lower()
        for priority, keywords in PRIORITY_KEYWORDS.items():
            if any(kw in text for kw in keywords):
                return priority
        return TicketPriority.MEDIUM

    def _llm_classify_category(
        self, ticket: Ticket, candidates: list[TicketCategory] | None = None
    ) -> TicketCategory | None:
        options = candidates or [c for c in TicketCategory if c != TicketCategory.UNKNOWN]
        prompt = (
            f"Classify this IT support request into exactly one category.\n\n"
            f"Subject: {ticket.subject}\n"
            f"Description: {ticket.description}\n\n"
            f"Categories: {', '.join(c.value for c in options)}\n\n"
            f"Respond with ONLY the category name, nothing else."
        )
        try:
            result = self._call_llm(prompt, max_tokens=50).strip().lower()
            for cat in options:
                if cat.value in result:
                    return cat
        except Exception as e:
            self.log.warning(f"LLM classification failed: {e}")
        # Only the no-keyword-match path needs a hard default; tie-breaking
        # callers have their own deterministic fallback.
        return None if candidates else TicketCategory.SOFTWARE_SUPPORT
