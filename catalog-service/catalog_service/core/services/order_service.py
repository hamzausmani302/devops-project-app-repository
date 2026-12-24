from sqlalchemy.orm import Session

from catalog_service.core.model.orders.order import Order
from catalog_service.infra.db.repositories import OrderRepository


class OrderService():
    def __init__(self, db: Session):
        self.db = db

    def Add(self, order: Order) -> None:
        OrderRepository(self.db).add(order)
        # Send the INSERT now, so a database error shows up before publishing.
        self.db.flush()
