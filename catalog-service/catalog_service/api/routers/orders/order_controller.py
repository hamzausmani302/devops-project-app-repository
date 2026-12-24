from fastapi import APIRouter, Request, HTTPException, status
from pydantic import BaseModel, Field
from typing import Any, Dict
import secrets
from datetime import datetime
# from catalog_service.core.services.messaging_service import get_publisher
from catalog_service.core.services.order_service import OrderService
from catalog_service.core.services.product_service import ProductService
from catalog_service.core.model.orders.order import Order
from catalog_service.infra.db.database import SessionLocal
import logging
from catalog_service.api.deps import get_messaging_service 
from catalog_service.telemetry import trace_function, trace_span
from opentelemetry import trace
from opentelemetry.propagate import inject
from opentelemetry.trace import SpanKind
from pika.exceptions import AMQPError


order_router = APIRouter()


class OrderCreate(BaseModel):
    product: Dict[str, Any]
    quantity: int = Field(default=1, ge=1)


@order_router.post("/order", status_code=201)
@trace_function(name="Order Creation")
def create_order(request: Request, body: OrderCreate) -> Order:
    """Save the order in the database, then publish it for the inference service"""
    # Set by AuthMiddleware from the auth service's /verify response.
    user = getattr(request.state, "user", None)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not identify the user"
        )

    product = ProductService().get(str(body.product.get("id")))
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found"
        )

    order = Order(
        id=secrets.token_hex(8),
        product_id=product.id,
        metadata={"price": product.price},
        user_id=user["id"],
        quantity=body.quantity
    )
    headers = {}
    attrs = {
        "order_id": order.id,
        "product_id": order.product_id,
        "user_id": order.user_id
    }
    try:
        # Publishing inside the transaction means that a failure rolls the order
        # back, instead of leaving one the inference service never hears about.
        with SessionLocal.begin() as db:
            with trace_span("order.create.db", attrs, SpanKind.CLIENT) as span:
                OrderService(db).Add(order)

            with trace_span("order.publish.queue", attrs, SpanKind.PRODUCER) as span:
                inject(headers)
                get_messaging_service().publish(order.model_dump(), headers)
    except (AMQPError, OSError):  # OSError: the RabbitMQ hostname does not resolve
        logging.exception("Could not publish order %s", order.id)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Orders are temporarily unavailable, please try again"
        )
    return order

