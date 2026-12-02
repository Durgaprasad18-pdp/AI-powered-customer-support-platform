from uuid import uuid4

from sqlalchemy.orm import Session

from app.db.models import Ticket


CATEGORY_NAMES = {
    "damaged_item": "Damaged item",
    "product_quality": "Product quality",
    "refund_dispute": "Refund dispute",
    "order_issue": "Order issue",
    "policy_question": "Policy question",
    "general": "General support",
}

CATEGORY_REASONS = {
    "damaged_item": "A support agent must review damaged or incorrect items.",
    "product_quality": "A support agent needs to review the product quality complaint.",
    "refund_dispute": "A support agent must review the disputed refund.",
    "order_issue": "A support agent needs to verify this order issue.",
    "policy_question": "The store policy did not provide enough information to confirm an answer.",
    "general": "This request needs a support agent's review.",
}


def create_ticket(db: Session, session_id: str, category: str, summary: str, reason: str):
    ticket = Ticket(id=str(uuid4()), session_id=session_id, category=category,
                    summary=summary, reason=reason, status="open")
    db.add(ticket)
    return ticket
