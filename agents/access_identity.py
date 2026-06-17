from __future__ import annotations

from models.ticket import Ticket
from .base import BaseAgent, AgentResponse


RUNBOOKS: dict[str, dict] = {
    "password_reset": {
        "match": ["password", "reset", "forgot password", "expired password"],
        "steps": [
            "Verify user identity via security questions or manager confirmation",
            "Check Active Directory for account status (locked, disabled, expired)",
            "Reset password in AD and set 'must change at next login'",
            "Clear any account lockout flags",
            "Send temporary password via secure channel",
            "Confirm user can log in successfully",
        ],
        "resolution": "Password has been reset. User must change password at next login.",
    },
    "account_lockout": {
        "match": ["locked out", "account locked", "too many attempts"],
        "steps": [
            "Verify user identity",
            "Check AD for lockout source (bad password count, lockout time)",
            "Review security logs for brute-force indicators",
            "Unlock account in Active Directory",
            "Check if MFA device needs re-enrollment",
            "Monitor for repeated lockouts",
        ],
        "resolution": "Account unlocked. If lockouts recur, investigate potential credential compromise.",
    },
    "new_hire_onboarding": {
        "match": ["new hire", "onboarding", "new employee", "new user"],
        "steps": [
            "Receive approved onboarding request from HR",
            "Create AD account with appropriate OU placement",
            "Assign security groups based on role and department",
            "Provision email (Exchange/M365) and calendar",
            "Set up MFA enrollment",
            "Configure SSO for SaaS applications (Okta/Azure AD)",
            "Create accounts in department-specific tools",
            "Send welcome email with credentials and setup guide",
        ],
        "resolution": "New hire account provisioned with all required access.",
    },
    "permission_change": {
        "match": ["permission", "access request", "role change", "group", "share"],
        "steps": [
            "Verify request is approved by data owner or manager",
            "Identify the resource (file share, application, database)",
            "Check current group memberships",
            "Add user to appropriate security/distribution groups",
            "Verify access is working as expected",
            "Document change in access management log",
        ],
        "resolution": "Access permissions updated per approved request.",
    },
    "offboarding": {
        "match": ["offboarding", "termination", "departing", "last day", "disable account"],
        "steps": [
            "Receive confirmed termination notice from HR",
            "Disable AD account (do not delete for retention policy)",
            "Revoke all SSO/SaaS application access",
            "Convert mailbox to shared or set auto-reply",
            "Transfer OneDrive/file ownership to manager",
            "Revoke VPN and remote access credentials",
            "Remove from distribution lists and Teams channels",
            "Document all actions in offboarding checklist",
        ],
        "resolution": "User access fully revoked per offboarding procedure.",
    },
    "mfa_issue": {
        "match": ["mfa", "2fa", "authenticator", "two factor", "verification code"],
        "steps": [
            "Verify user identity via alternate method",
            "Check MFA registration status in identity provider",
            "If device lost: revoke old MFA, issue temporary bypass code",
            "Guide user through re-enrollment of MFA device",
            "Verify MFA is working with test login",
            "Update MFA recovery options",
        ],
        "resolution": "MFA re-enrolled and verified working.",
    },
}


class AccessIdentityAgent(BaseAgent):
    name = "access_identity"
    description = "Handles identity, access management, and account lifecycle"
    system_prompt = (
        "You are an IT Identity & Access Management specialist. You handle "
        "password resets, account provisioning, permission changes, MFA issues, "
        "and user lifecycle (onboarding/offboarding). Follow the principle of "
        "least privilege and always verify authorization before granting access."
    )

    def handle(self, ticket: Ticket) -> AgentResponse:
        self.log.info(f"[bold green]Access & Identity handling {ticket.id}[/bold green]")
        ticket.assigned_agent = self.name

        runbook = self._match_runbook(ticket)
        if runbook:
            return self._execute_runbook(ticket, runbook)

        return self._llm_handle(ticket)

    def _match_runbook(self, ticket: Ticket) -> dict | None:
        text = f"{ticket.subject} {ticket.description}".lower()
        best_match = None
        best_score = 0
        for name, rb in RUNBOOKS.items():
            score = sum(1 for kw in rb["match"] if kw in text)
            if score > best_score:
                best_score = score
                best_match = rb
        return best_match if best_score > 0 else None

    def _execute_runbook(self, ticket: Ticket, runbook: dict) -> AgentResponse:
        self.log.info("  → Matched runbook, executing steps")
        for step in runbook["steps"]:
            ticket.add_event(self.name, "runbook_step", step)
            self.log.info(f"    ✓ {step}")

        ticket.resolve(self.name, runbook["resolution"], runbook["steps"])
        return AgentResponse(
            handled=True,
            message=runbook["resolution"],
            steps_taken=runbook["steps"],
        )

    def _llm_handle(self, ticket: Ticket) -> AgentResponse:
        prompt = (
            f"As an IAM specialist, provide step-by-step resolution for:\n\n"
            f"Subject: {ticket.subject}\n"
            f"Description: {ticket.description}\n\n"
            f"Provide: 1) Steps to resolve 2) Final resolution summary\n"
            f"If this requires human intervention (e.g., physical badge access, "
            f"manager approval not yet received), say ESCALATE: <reason>"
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
            ticket.resolve(self.name, result, ["LLM-guided resolution"])
            return AgentResponse(handled=True, message=result, steps_taken=["LLM-guided resolution"])
        except Exception as e:
            return AgentResponse(
                handled=False,
                message=f"Failed to process: {e}",
                needs_escalation=True,
                escalation_reason=f"Agent error: {e}",
            )
