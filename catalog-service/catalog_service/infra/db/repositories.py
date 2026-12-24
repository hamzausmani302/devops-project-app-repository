from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from catalog_service.core.model.orders.order import Order
from catalog_service.core.model.product.product import Product
from catalog_service.infra.db.models import OrderRecord, ProductRecord


def _to_product(record: ProductRecord) -> Product:
    # Prices are sent as plain strings: "8" and "8.5", not "8.00" and "8.50".
    return Product(
        id=record.id,
        name=record.name,
        price=f"{record.price.normalize():f}",
        currency=record.currency,
    )


class ProductRepository:
    def __init__(self, db: Session):
        self.db = db

    def list_all(self) -> List[Product]:
        records = self.db.scalars(select(ProductRecord).order_by(ProductRecord.id))
        return [_to_product(record) for record in records]

    def get(self, product_id: str) -> Optional[Product]:
        record = self.db.get(ProductRecord, product_id)
        return _to_product(record) if record else None


class OrderRepository:
    def __init__(self, db: Session):
        self.db = db

    def add(self, order: Order) -> None:
        self.db.add(
            OrderRecord(
                id=order.id,
                product_id=order.product_id,
                user_id=order.user_id,
                quantity=order.quantity,
                order_metadata=order.metadata,
            )
        )
