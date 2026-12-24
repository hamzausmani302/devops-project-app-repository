from typing import List, Optional

from catalog_service.core.model.product.product import Product
from catalog_service.infra.db.database import SessionLocal
from catalog_service.infra.db.repositories import ProductRepository


class ProductService():
    def get_all(self) -> List[Product]:
        with SessionLocal() as db:
            return ProductRepository(db).list_all()

    def get(self, product_id: str) -> Optional[Product]:
        with SessionLocal() as db:
            return ProductRepository(db).get(product_id)
