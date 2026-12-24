"""
Dummy inference: turns a user's order history into a small profile. Replace
build_insight() to plug in a real model.
"""
from collections import Counter
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List

from models import InferenceJob


def _price(job: InferenceJob) -> Decimal:
    """Unit price of an order, or 0 if it is missing or not a number"""
    try:
        price = Decimal(str(job.order_metadata.get("price")))
    except InvalidOperation:
        return Decimal(0)
    return price if price.is_finite() else Decimal(0)


def _segment(total_orders: int) -> str:
    if total_orders >= 10:
        return "vip"
    if total_orders >= 3:
        return "regular"
    return "new"


def build_insight(jobs: List[InferenceJob]) -> Dict[str, Any]:
    """Expects at least one order"""
    quantities = Counter()
    for job in jobs:
        quantities[job.product_id] += job.quantity
    # The lowest product id wins a tie, so the result does not depend on order.
    favorite = min(quantities, key=lambda product: (-quantities[product], product))

    total_orders = len(jobs)
    total_spent = sum((_price(job) * job.quantity for job in jobs), Decimal(0))
    segment = _segment(total_orders)
    return {
        "total_orders": total_orders,
        "total_quantity": sum(quantities.values()),
        "total_spent": total_spent,
        "favorite_product_id": favorite,
        "segment": segment,
        "summary": (
            f"{segment} customer with {total_orders} order(s), "
            f"mostly buys product {favorite}"
        ),
    }
