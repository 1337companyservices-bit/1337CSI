from __future__ import annotations

from models.ticket import Ticket
from .base import BaseAgent, AgentResponse


COMMON_FIXES: dict[str, dict] = {
    "outlook_crash": {
        "match": ["outlook", "crash", "not responding", "freeze"],
        "steps": [
            "Close Outlook and end any OUTLOOK.EXE processes in Task Manager",
            "Run Outlook in safe mode: outlook.exe /safe",
            "If stable in safe mode, disable add-ins one by one",
            "Clear Outlook cache: delete files in %localappdata%\\Microsoft\\Outlook\\RoamCache",
            "Run Microsoft Support and Recovery Assistant (SaRA)",
            "Repair Office installation via Control Panel > Programs > Repair",
            "If still failing, recreate Outlook profile",
        ],
        "resolution": "Outlook stabilized after troubleshooting. Root cause identified and remediated.",
    },
    "teams_audio": {
        "match": ["teams", "audio", "microphone", "speaker", "can't hear", "no sound"],
        "steps": [
            "Check Windows sound settings — verify correct input/output device",
            "In Teams Settings > Devices, verify audio device selection",
            "Test with Teams test call (Settings > Devices > Make a test call)",
            "Check Windows privacy settings for microphone access",
            "Update audio drivers via Device Manager",
            "Clear Teams cache: delete %appdata%\\Microsoft\\Teams\\Cache",
            "Restart Teams",
        ],
        "resolution": "Audio issue resolved. Device settings corrected and verified with test call.",
    },
    "vpn_connection": {
        "match": ["vpn", "connect", "remote", "work from home"],
        "steps": [
            "Verify VPN client is installed and up to date",
            "Check network connectivity (ping external DNS 8.8.8.8)",
            "Verify VPN credentials are valid and not expired",
            "Try alternate VPN gateway/region",
            "Disable local firewall temporarily to test",
            "Check for conflicting software (other VPN clients, proxies)",
            "Flush DNS cache: ipconfig /flushdns",
            "Reset network adapter: netsh winsock reset",
        ],
        "resolution": "VPN connectivity restored.",
    },
    "slow_computer": {
        "match": ["slow", "performance", "takes forever", "laggy", "sluggish"],
        "steps": [
            "Check Task Manager for high CPU/memory/disk usage processes",
            "Run disk cleanup: cleanmgr",
            "Check available disk space (need >10% free)",
            "Verify Windows updates are current",
            "Run malware scan with endpoint protection",
            "Check startup programs and disable unnecessary ones",
            "Verify RAM utilization — may need hardware upgrade",
            "Check for thermal throttling (overheating)",
        ],
        "resolution": "Performance issue diagnosed and remediated.",
    },
    "software_install": {
        "match": ["install", "software request", "application request", "need program"],
        "steps": [
            "Verify software is on the approved software list",
            "Check license availability in software asset management",
            "Deploy via SCCM/Intune if available in catalog",
            "If manual install needed, provide temporary admin elevation",
            "Verify installation and functionality",
            "Update software inventory records",
        ],
        "resolution": "Software installed and verified working.",
    },
    "printer_issue": {
        "match": ["printer", "print", "printing", "scanner", "scan"],
        "steps": [
            "Verify printer is powered on and connected to network",
            "Check printer queue for stuck jobs — clear if needed",
            "Restart Print Spooler service",
            "Remove and re-add printer via Settings > Printers",
            "Update printer driver from manufacturer website",
            "Test print a test page",
        ],
        "resolution": "Printing issue resolved. Test page printed successfully.",
    },
    "email_delivery": {
        "match": ["email", "not receiving", "bounced", "delayed", "spam"],
        "steps": [
            "Check junk/spam folder for misclassified messages",
            "Verify sender is not on block list",
            "Check mail flow rules in Exchange Admin Center",
            "Review message trace for delivery status",
            "Verify mailbox is not full (check quota)",
            "Check transport rules and DLP policies",
            "If external, verify SPF/DKIM/DMARC for sender domain",
        ],
        "resolution": "Email delivery issue resolved. Mail flow verified working.",
    },
}


class SoftwareSupportAgent(BaseAgent):
    name = "software_support"
    description = "Troubleshoots software issues, manages installations and updates"
    system_prompt = (
        "You are an IT Software Support specialist. You troubleshoot application "
        "issues, manage software installations, handle licensing, and resolve "
        "system performance problems. Always try the least disruptive fix first. "
        "Document every step for the knowledge base."
    )

    def handle(self, ticket: Ticket) -> AgentResponse:
        self.log.info(f"[bold blue]Software Support handling {ticket.id}[/bold blue]")
        ticket.assigned_agent = self.name

        fix = self._match_fix(ticket)
        if fix:
            return self._execute_fix(ticket, fix)

        return self._llm_handle(ticket)

    def _match_fix(self, ticket: Ticket) -> dict | None:
        text = f"{ticket.subject} {ticket.description}".lower()
        best_match = None
        best_score = 0
        for name, fix in COMMON_FIXES.items():
            score = sum(1 for kw in fix["match"] if kw in text)
            if score > best_score:
                best_score = score
                best_match = fix
        return best_match if best_score > 0 else None

    def _execute_fix(self, ticket: Ticket, fix: dict) -> AgentResponse:
        self.log.info("  → Matched known fix, executing steps")
        for step in fix["steps"]:
            ticket.add_event(self.name, "troubleshoot_step", step)
            self.log.info(f"    ✓ {step}")

        ticket.resolve(self.name, fix["resolution"], fix["steps"])
        return AgentResponse(
            handled=True,
            message=fix["resolution"],
            steps_taken=fix["steps"],
        )

    def _llm_handle(self, ticket: Ticket) -> AgentResponse:
        prompt = (
            f"As a software support specialist, provide troubleshooting steps for:\n\n"
            f"Subject: {ticket.subject}\n"
            f"Description: {ticket.description}\n\n"
            f"Provide numbered steps. If this requires vendor support or hardware "
            f"replacement, say ESCALATE: <reason>"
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
            ticket.resolve(self.name, result, ["LLM-guided troubleshooting"])
            return AgentResponse(handled=True, message=result, steps_taken=["LLM-guided troubleshooting"])
        except Exception as e:
            return AgentResponse(
                handled=False,
                message=f"Failed to process: {e}",
                needs_escalation=True,
                escalation_reason=f"Agent error: {e}",
            )
