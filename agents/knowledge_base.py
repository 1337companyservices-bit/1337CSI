from __future__ import annotations

import json
from pathlib import Path

from models.ticket import Ticket, TicketStatus
from .base import BaseAgent, AgentResponse


KB_PATH = Path(__file__).parent.parent / "data" / "knowledge_base.json"


class KnowledgeBaseAgent(BaseAgent):
    name = "knowledge_base"
    description = "Logs resolutions, searches past solutions, and maintains IT knowledge"
    system_prompt = (
        "You are the IT Knowledge Base curator. You store resolved ticket data "
        "as searchable articles, find past solutions for similar issues, and "
        "maintain documentation quality."
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._kb = self._load_kb()

    def _load_kb(self) -> list[dict]:
        if KB_PATH.exists():
            with open(KB_PATH) as f:
                return json.load(f)
        return []

    def _save_kb(self) -> None:
        KB_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(KB_PATH, "w") as f:
            json.dump(self._kb, f, indent=2, default=str)

    def handle(self, ticket: Ticket) -> AgentResponse:
        self.log.info(f"[bold white]Knowledge Base processing {ticket.id}[/bold white]")

        if ticket.status in (TicketStatus.RESOLVED, TicketStatus.ESCALATED):
            return self._store_resolution(ticket)

        return self._search_kb(ticket)

    def _store_resolution(self, ticket: Ticket) -> AgentResponse:
        article = {
            "ticket_id": ticket.id,
            "category": ticket.category.value,
            "subject": ticket.subject,
            "description": ticket.description,
            "resolution": ticket.resolution.model_dump() if ticket.resolution else None,
            "priority": ticket.priority.value,
            "status": ticket.status.value,
            "history": ticket.history,
            "created_at": ticket.created_at.isoformat(),
            "resolved_at": ticket.updated_at.isoformat(),
        }

        self._kb.append(article)
        self._save_kb()

        self.log.info(f"  → Stored resolution as KB article (total: {len(self._kb)} articles)")

        return AgentResponse(
            handled=True,
            message=f"Resolution logged to knowledge base. Total articles: {len(self._kb)}",
            steps_taken=["Extracted resolution data", "Saved to knowledge base"],
        )

    def _search_kb(self, ticket: Ticket) -> AgentResponse:
        query = f"{ticket.subject} {ticket.description}".lower()
        matches = []

        for article in self._kb:
            score = 0
            article_text = f"{article.get('subject', '')} {article.get('description', '')}".lower()
            query_words = query.split()
            for word in query_words:
                if len(word) > 3 and word in article_text:
                    score += 1
            if score > 0:
                matches.append((score, article))

        matches.sort(key=lambda x: x[0], reverse=True)
        top = matches[:3]

        if not top:
            return AgentResponse(
                handled=False,
                message="No matching knowledge base articles found.",
                steps_taken=["Searched knowledge base", "No matches found"],
            )

        results = []
        for score, article in top:
            results.append(
                f"[{article['ticket_id']}] {article['subject']} "
                f"(category: {article['category']}, match score: {score})"
            )

        return AgentResponse(
            handled=True,
            message=f"Found {len(top)} related KB articles:\n" + "\n".join(results),
            steps_taken=["Searched knowledge base", f"Found {len(top)} matches"],
        )

    def get_stats(self) -> dict:
        categories: dict[str, int] = {}
        for article in self._kb:
            cat = article.get("category", "unknown")
            categories[cat] = categories.get(cat, 0) + 1
        return {
            "total_articles": len(self._kb),
            "by_category": categories,
        }
