from sqlalchemy.orm import Session

from app.db.models import Order


def seed_orders(db: Session):
    orders = [
        Order(id="12345", status="In transit", carrier="Blue Dart",
              update="The parcel left the Bengaluru hub and is on its way to the destination hub."),
        Order(id="67890", status="Delivered", carrier="Delhivery",
              update="The carrier marked the parcel as delivered."),
    ]
    for order in orders:
        if db.get(Order, order.id) is None:
            db.add(order)
    db.commit()
