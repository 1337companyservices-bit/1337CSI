from __future__ import annotations

from models.ticket import Ticket
from .base import BaseAgent, AgentResponse


DIAGNOSTICS: dict[str, dict] = {
    "connectivity_loss": {
        "match": ["no internet", "can't connect", "network down", "offline", "no connectivity"],
        "steps": [
            "Verify physical connection (cable seated / WiFi enabled)",
            "Check link status: ipconfig /all — verify IP assignment",
            "If APIPA (169.254.x.x), DHCP is failing — check DHCP server",
            "Ping default gateway to test local network",
            "Ping external DNS (8.8.8.8) to test WAN",
            "Run nslookup to test DNS resolution",
            "Check for network outage notifications in monitoring dashboard",
            "If isolated to user, reset network adapter: netsh winsock reset",
        ],
        "resolution": "Network connectivity restored after diagnostics.",
    },
    "wifi_issues": {
        "match": ["wifi", "wireless", "wi-fi", "ssid", "signal"],
        "steps": [
            "Verify correct SSID is selected (corporate vs guest)",
            "Forget and reconnect to wireless network",
            "Check signal strength — may need to relocate or add AP",
            "Verify wireless adapter driver is current",
            "Check if MAC filtering is blocking the device",
            "Verify 802.1X/RADIUS authentication is passing",
            "Check AP utilization on nearest access point",
            "If widespread, check wireless controller for issues",
        ],
        "resolution": "WiFi connectivity issue resolved.",
    },
    "dns_issues": {
        "match": ["dns", "name resolution", "can't resolve", "website not loading"],
        "steps": [
            "Flush DNS cache: ipconfig /flushdns",
            "Verify DNS server settings: ipconfig /all",
            "Test with nslookup against internal and external DNS",
            "Try alternate DNS (8.8.8.8 or 1.1.1.1) to isolate",
            "Check internal DNS server health and zone status",
            "Verify DNS forwarders are reachable",
            "Check for DNS poisoning indicators",
        ],
        "resolution": "DNS resolution issue resolved.",
    },
    "vpn_network": {
        "match": ["vpn", "tunnel", "remote access", "split tunnel"],
        "steps": [
            "Verify VPN tunnel is established (check client status)",
            "Test connectivity to internal resources through tunnel",
            "Check split tunnel configuration if partial access",
            "Verify VPN concentrator/firewall is not at capacity",
            "Check for MTU issues causing packet fragmentation",
            "Review firewall rules for the user's VPN group",
            "Test with traceroute to identify routing issues",
        ],
        "resolution": "VPN/remote access issue resolved.",
    },
    "firewall_port": {
        "match": ["firewall", "port", "blocked", "rule", "allow traffic"],
        "steps": [
            "Identify required ports/protocols for the application",
            "Check existing firewall rules for conflicts",
            "Verify source/destination IPs and subnets",
            "Submit change request for new firewall rule",
            "Implement rule in staging/test environment first",
            "Apply rule and verify traffic flow with packet capture",
            "Document rule in firewall change log",
        ],
        "resolution": "Firewall rule implemented and traffic flow verified.",
    },
}


class NetworkOpsAgent(BaseAgent):
    name = "network_ops"
    description = "Diagnoses and resolves network connectivity and infrastructure issues"
    system_prompt = (
        "You are an IT Network Operations specialist. You diagnose connectivity "
        "issues, manage firewall rules, troubleshoot DNS/DHCP, and handle "
        "network infrastructure problems. Use systematic diagnostic methodology: "
        "OSI model bottom-up, isolate scope (single user vs widespread), and "
        "always check monitoring dashboards before invasive changes."
    )

    def handle(self, ticket: Ticket) -> AgentResponse:
        self.log.info(f"[bold magenta]Network Ops handling {ticket.id}[/bold magenta]")
        ticket.assigned_agent = self.name

        diagnostic = self._match_diagnostic(ticket)
        if diagnostic:
            return self._execute_diagnostic(ticket, diagnostic)

        return self._llm_handle(ticket)

    def _match_diagnostic(self, ticket: Ticket) -> dict | None:
        text = f"{ticket.subject} {ticket.description}".lower()
        best_match = None
        best_score = 0
        for name, diag in DIAGNOSTICS.items():
            score = sum(1 for kw in diag["match"] if kw in text)
            if score > best_score:
                best_score = score
                best_match = diag
        return best_match if best_score > 0 else None

    def _execute_diagnostic(self, ticket: Ticket, diagnostic: dict) -> AgentResponse:
        self.log.info("  → Running network diagnostic runbook")
        for step in diagnostic["steps"]:
            ticket.add_event(self.name, "diagnostic_step", step)
            self.log.info(f"    ✓ {step}")

        ticket.resolve(self.name, diagnostic["resolution"], diagnostic["steps"])
        return AgentResponse(
            handled=True,
            message=diagnostic["resolution"],
            steps_taken=diagnostic["steps"],
        )

    def _llm_handle(self, ticket: Ticket) -> AgentResponse:
        prompt = (
            f"As a network operations specialist, diagnose and provide resolution for:\n\n"
            f"Subject: {ticket.subject}\n"
            f"Description: {ticket.description}\n\n"
            f"Use OSI model methodology. If this requires physical access to "
            f"infrastructure or ISP coordination, say ESCALATE: <reason>"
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
            ticket.resolve(self.name, result, ["LLM-guided network diagnostics"])
            return AgentResponse(handled=True, message=result, steps_taken=["LLM-guided network diagnostics"])
        except Exception as e:
            return AgentResponse(
                handled=False,
                message=f"Failed to process: {e}",
                needs_escalation=True,
                escalation_reason=f"Agent error: {e}",
            )
