from models.ticket import TicketPriority

SLA_RESPONSE_TIMES: dict[TicketPriority, int] = {
    TicketPriority.CRITICAL: 15,
    TicketPriority.HIGH: 60,
    TicketPriority.MEDIUM: 240,
    TicketPriority.LOW: 480,
}

ESCALATION_CONTACTS: dict[str, dict[str, str]] = {
    "access_identity": {
        "team": "IAM Engineering",
        "channel": "#iam-escalations",
        "oncall": "iam-oncall@company.com",
    },
    "software_support": {
        "team": "Desktop Engineering",
        "channel": "#desktop-eng",
        "oncall": "desktop-oncall@company.com",
    },
    "network_ops": {
        "team": "Network Engineering",
        "channel": "#network-escalations",
        "oncall": "netops-oncall@company.com",
    },
    "hardware_assets": {
        "team": "IT Procurement",
        "channel": "#hardware-requests",
        "oncall": "procurement@company.com",
    },
    "security_incident": {
        "team": "Security Operations Center",
        "channel": "#security-incidents",
        "oncall": "soc-oncall@company.com",
    },
}
