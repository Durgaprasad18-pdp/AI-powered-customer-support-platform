import re

from sqlalchemy.orm import Session

from app.db.models import Order
from app.language import normalize_digits


ORDER_NUMBER = re.compile(r"(?<!\w)[0-9]{5}(?!\w)")
_ORDER_REFERENCE = re.compile(
    r"(?:(?:order(?:\s+number)?|(?:ऑर्डर|आर्डर)(?:\s+नंबर)?)\s+)?"
    r"#?([a-z0-9-]*[0-9][a-z0-9-]*)",
    re.I,
)


def order_reference(message: str) -> str | None:
    match = _ORDER_REFERENCE.fullmatch(normalize_digits(message).strip().rstrip(".!?।"))
    return match.group(1) if match else None


def get_order_status(db: Session, order_id: str):
    order = db.get(Order, order_id)
    if order is None:
        return {"found": False, "order_id": order_id}
    return {"found": True, "order_id": order.id, "status": order.status,
            "carrier": order.carrier, "update": order.update}
