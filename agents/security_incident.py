from __future__ import annotations

from models.ticket import Ticket, TicketPriority
from .base import BaseAgent, AgentResponse


INCIDENT_PLAYBOOKS: dict[str, dict] = {
    "phishing": {
        "match": ["phishing", "suspicious email", "spoofing", "fake email", "scam"],
        "steps": [
            "Instruct user NOT to click any links or download attachments",
            "Collect email headers and full message source",
            "Check if user clicked any links — if yes, escalate to containment",
            "Analyze sender domain and URLs against threat intel feeds",
            "Block sender domain/IP in email gateway",
            "Search for same email delivered to other users (message trace)",
            "Quarantine matching emails across organization",
            "Report phishing indicators to SOC threat intel platform",
            "Send awareness alert if widespread campaign detected",
        ],
        "resolution": "Phishing email quarantined and sender blocked. No credential compromise detected.",
        "auto_escalate": False,
    },
    "malware_detected": {
        "match": ["malware", "virus", "ransomware", "trojan", "infected"],
        "steps": [
            "IMMEDIATELY isolate affected device from network",
            "Do NOT power off — preserve volatile memory for forensics",
            "Identify malware variant from EDR/antivirus alert",
            "Check EDR timeline for lateral movement indicators",
            "Scan connected network shares for spread",
            "Collect forensic artifacts (memory dump, event logs)",
            "Run IOC sweep across all endpoints",
            "Wipe and reimage affected device",
            "Reset all credentials used on the device",
            "Post-incident: update detection rules and block new IOCs",
        ],
        "resolution": "Malware contained and remediated. Device reimaged. Credentials reset.",
        "auto_escalate": True,
    },
    "unauthorized_access": {
        "match": ["unauthorized", "compromised", "breach", "data leak", "exfiltration"],
        "steps": [
            "Lock the affected account(s) immediately",
            "Review authentication logs for anomalous access patterns",
            "Check for impossible travel (logins from disparate geolocations)",
            "Review data access logs for the compromised account",
            "Identify scope of potential data exposure",
            "Preserve all logs and evidence for investigation",
            "Reset credentials and revoke all active sessions",
            "Enable enhanced monitoring on affected systems",
            "Assess regulatory notification requirements (GDPR, HIPAA, etc.)",
        ],
        "resolution": "Unauthorized access contained. Investigation underway.",
        "auto_escalate": True,
    },
    "suspicious_activity": {
        "match": ["suspicious", "unusual", "anomaly", "strange behavior", "odd"],
        "steps": [
            "Gather details: what was observed, when, on which system",
            "Check SIEM for correlated alerts",
            "Review user activity logs for the timeframe",
            "Check endpoint detection for behavioral alerts",
            "Verify if activity matches known benign patterns",
            "If truly suspicious, escalate to full investigation",
            "Document findings regardless of outcome",
        ],
        "resolution": "Suspicious activity investigated and documented.",
        "auto_escalate": False,
    },
}


class SecurityIncidentAgent(BaseAgent):
    name = "security_incident"
    description = "Responds to security incidents, threats, and suspicious activity"
    system_prompt = (
        "You are a Security Incident Response specialist. You handle phishing "
        "reports, malware infections, unauthorized access, and other security "
        "events. Follow the NIST incident response framework: Preparation, "
        "Detection & Analysis, Containment, Eradication, Recovery, and "
        "Lessons Learned. ALWAYS err on the side of caution — contain first, "
        "investigate later."
    )

    def handle(self, ticket: Ticket) -> AgentResponse:
        self.log.info(f"[bold red]Security Incident handling {ticket.id}[/bold red]")
        ticket.assigned_agent = self.name

        # Security tickets should always be at least HIGH priority
        if ticket.priority not in (TicketPriority.CRITICAL, TicketPriority.HIGH):
            ticket.priority = TicketPriority.HIGH
            ticket.add_event(self.name, "priority_elevated", "Security incidents are minimum HIGH priority")

        playbook = self._match_playbook(ticket)
        if playbook:
            return self._execute_playbook(ticket, playbook)

        return self._llm_handle(ticket)

    def _match_playbook(self, ticket: Ticket) -> dict | None:
        text = f"{ticket.subject} {ticket.description}".lower()
        best_match = None
        best_score = 0
        for name, pb in INCIDENT_PLAYBOOKS.items():
            score = sum(1 for kw in pb["match"] if kw in text)
            if score > best_score:
                best_score = score
                best_match = pb
        return best_match if best_score > 0 else None

    def _execute_playbook(self, ticket: Ticket, playbook: dict) -> AgentResponse:
        self.log.info("  → Security playbook matched, executing response")
        for step in playbook["steps"]:
            ticket.add_event(self.name, "incident_response_step", step)
            self.log.info(f"    ✓ {step}")

        if playbook.get("auto_escalate"):
            self.log.info("  → [red]AUTO-ESCALATING to SOC team[/red]")
            ticket.add_event(self.name, "auto_escalate", "Severity requires SOC team involvement")
            ticket.resolve(self.name, playbook["resolution"], playbook["steps"])
            return AgentResponse(
                handled=True,
                message=playbook["resolution"],
                steps_taken=playbook["steps"],
                needs_escalation=True,
                escalation_reason="High-severity security incident requires SOC team involvement",
            )

        ticket.resolve(self.name, playbook["resolution"], playbook["steps"])
        return AgentResponse(
            handled=True,
            message=playbook["resolution"],
            steps_taken=playbook["steps"],
        )

    def _llm_handle(self, ticket: Ticket) -> AgentResponse:
        prompt = (
            f"As a security incident responder (NIST framework), analyze and respond:\n\n"
            f"Subject: {ticket.subject}\n"
            f"Description: {ticket.description}\n\n"
            f"Provide containment and response steps. Security incidents should "
            f"almost always include ESCALATE: <reason> for human SOC analyst review."
        )
        try:
            result = self._call_llm(prompt)
            if "ESCALATE:" in result:
                reason = result.split("ESCALATE:")[1].strip()
                return AgentResponse(
                    handled=True,
                    message=result,
                    steps_taken=["LLM-guided incident response"],
                    needs_escalation=True,
                    escalation_reason=reason,
                )
            ticket.resolve(self.name, result, ["LLM-guided incident response"])
            return AgentResponse(handled=True, message=result, steps_taken=["LLM-guided incident response"])
        except Exception as e:
            return AgentResponse(
                handled=False,
                message=f"CRITICAL: Security agent failed: {e}",
                needs_escalation=True,
                escalation_reason=f"Security agent failure — manual response required: {e}",
            )
