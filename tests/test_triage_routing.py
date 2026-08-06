"""Offline routing tests for the triage dispatcher.

These run without an Anthropic API key: every case is expected to resolve
through keyword classification alone, never the LLM fallback.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from agents.triage import TriageAgent
from models.ticket import Ticket, TicketCategory

CASES = [
    (
        "Can't login to my account",
        "I've been locked out of my account after too many password attempts.",
        TicketCategory.ACCESS_IDENTITY,
    ),
    (
        "Outlook keeps crashing",
        "Every time I open Outlook it freezes for 30 seconds then crashes.",
        TicketCategory.SOFTWARE_SUPPORT,
    ),
    (
        "No internet in Building B",
        "The entire second floor has no internet connectivity. WiFi shows connected but no traffic passes.",
        TicketCategory.NETWORK_OPS,
    ),
    (
        "Need new laptop for new hire",
        "We have a new senior developer starting next Monday. Need a MacBook Pro with 32GB RAM.",
        TicketCategory.HARDWARE_ASSETS,
    ),
    (
        "Received suspicious email with attachment",
        "Got an email from what looks like our CEO asking me to review an 'urgent invoice' PDF. "
        "The sender email domain looks slightly different from our company domain.",
        TicketCategory.SECURITY_INCIDENT,
    ),
    (
        "Broken laptop screen",
        "My laptop screen is cracked and damaged after a drop. Need a replacement.",
        TicketCategory.HARDWARE_ASSETS,
    ),
]


def main() -> int:
    triage = TriageAgent()
    failures = 0
    for subject, description, expected in CASES:
        ticket = Ticket(subject=subject, description=description)
        got = triage._classify_category(ticket)
        status = "PASS" if got == expected else "FAIL"
        if got != expected:
            failures += 1
        print(f"[{status}] {subject!r}: expected {expected.value}, got {got.value}")
    if failures:
        print(f"\n{failures}/{len(CASES)} routing cases failed")
        return 1
    print(f"\nAll {len(CASES)} routing cases passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
