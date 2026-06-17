#!/usr/bin/env python3
"""IT Department Agent System — Entry Point

Processes IT support requests through a multi-agent pipeline:
Triage → Specialist → Escalation → Knowledge Base
"""

from __future__ import annotations

import argparse
import json
import sys

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from orchestrator import ITDepartmentOrchestrator

console = Console()


def interactive_mode(orchestrator: ITDepartmentOrchestrator) -> None:
    console.print(Panel(
        "[bold cyan]IT Department Agent System[/bold cyan]\n"
        "Type your IT request and press Enter.\n"
        "Type 'quit' to exit, 'stats' for KB statistics.",
        title="1337CSI",
    ))

    while True:
        console.print()
        subject = console.input("[bold green]Subject:[/bold green] ").strip()
        if subject.lower() in ("quit", "exit", "q"):
            break
        if subject.lower() == "stats":
            stats = orchestrator.knowledge_base.get_stats()
            console.print(json.dumps(stats, indent=2))
            continue
        if not subject:
            continue

        description = console.input("[bold green]Description:[/bold green] ").strip()
        requester = console.input("[bold green]Your name (optional):[/bold green] ").strip() or "user"

        result = orchestrator.process_request(subject, description, requester)
        _display_result(result)


def single_request(orchestrator: ITDepartmentOrchestrator, subject: str, description: str) -> None:
    result = orchestrator.process_request(subject, description)
    _display_result(result)
    print(json.dumps(result, indent=2, default=str))


def _display_result(result: dict) -> None:
    table = Table(title=f"Ticket {result['ticket_id']} — Result", show_lines=True)
    table.add_column("Field", style="cyan", width=20)
    table.add_column("Value", style="white")

    table.add_row("Status", result["status"].upper())
    table.add_row("Category", result["category"])
    table.add_row("Priority", result["priority"])
    table.add_row("Assigned To", result["assigned_agent"] or "N/A")
    table.add_row("Escalated", "Yes" if result["escalated"] else "No")

    if result["resolution"]:
        table.add_row("Resolution", result["resolution"].get("summary", "N/A")[:200])

    if result["steps_taken"]:
        steps = "\n".join(f"  {i+1}. {s}" for i, s in enumerate(result["steps_taken"]))
        table.add_row("Steps", steps)

    console.print()
    console.print(table)


def demo_mode(orchestrator: ITDepartmentOrchestrator) -> None:
    console.print(Panel("[bold]Running demo with sample IT requests...[/bold]", title="Demo Mode"))

    samples = [
        {
            "subject": "Can't login to my account",
            "description": "I've been locked out of my account after too many password attempts. I need to access my email urgently for a client meeting in 1 hour.",
        },
        {
            "subject": "Outlook keeps crashing",
            "description": "Every time I open Outlook it freezes for 30 seconds then crashes. Started happening after the latest Windows update.",
        },
        {
            "subject": "No internet in Building B",
            "description": "The entire second floor of Building B has no internet connectivity. About 30 people are affected. WiFi shows connected but no traffic passes.",
        },
        {
            "subject": "Need new laptop for new hire",
            "description": "We have a new senior developer starting next Monday. Need a MacBook Pro with 32GB RAM and standard dev tools setup.",
        },
        {
            "subject": "Received suspicious email with attachment",
            "description": "Got an email from what looks like our CEO asking me to review an 'urgent invoice' PDF. The sender email domain looks slightly different from our company domain.",
        },
    ]

    for sample in samples:
        result = orchestrator.process_request(sample["subject"], sample["description"], "demo_user")
        _display_result(result)
        console.print()


def main() -> None:
    parser = argparse.ArgumentParser(description="IT Department Agent System")
    parser.add_argument("--demo", action="store_true", help="Run demo with sample requests")
    parser.add_argument("--subject", "-s", help="Single request subject")
    parser.add_argument("--description", "-d", help="Single request description")
    args = parser.parse_args()

    orchestrator = ITDepartmentOrchestrator()

    if args.demo:
        demo_mode(orchestrator)
    elif args.subject:
        single_request(orchestrator, args.subject, args.description or args.subject)
    else:
        interactive_mode(orchestrator)


if __name__ == "__main__":
    main()
