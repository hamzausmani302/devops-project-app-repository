from typing import Any, Dict, List, Optional

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from models import InferenceJob, UserInsight


class InferenceJobRepository:
    def __init__(self, db: Session):
        self.db = db

    def start(self, order: Dict[str, Any]) -> bool:
        """
        Record that an order is being processed.

        RabbitMQ can deliver a message more than once. A repeated order updates
        its existing row; False means it is already completed and must be skipped.
        """
        statement = (
            insert(InferenceJob)
            .values(
                order_id=order["id"],
                product_id=order["product_id"],
                user_id=order["user_id"],
                quantity=order.get("quantity", 1),
                order_metadata=order.get("metadata", {}),
                status="processing",
            )
            .on_conflict_do_update(
                index_elements=[InferenceJob.order_id],
                set_={
                    "status": "processing",
                    "attempts": InferenceJob.attempts + 1,
                    "error": None,
                    "started_at": func.now(),
                    "finished_at": None,
                },
                where=InferenceJob.status != "completed",
            )
            .returning(InferenceJob.order_id)
        )
        return self.db.scalar(statement) is not None

    def finish(self, order_id: str, status: str, error: Optional[str] = None) -> None:
        self.db.execute(
            update(InferenceJob)
            .where(InferenceJob.order_id == order_id)
            .values(status=status, error=error, finished_at=func.now())
        )

    def completed_for_user(self, user_id: str) -> List[InferenceJob]:
        return list(
            self.db.scalars(
                select(InferenceJob).where(
                    InferenceJob.user_id == user_id,
                    InferenceJob.status == "completed",
                )
            )
        )


class UserInsightRepository:
    def __init__(self, db: Session):
        self.db = db

    def lock(self, user_id: str) -> None:
        """
        Make other consumers wait until this transaction ends before they update
        the same user, so that no order is missed in the totals.
        """
        self.db.execute(select(func.pg_advisory_xact_lock(func.hashtext(user_id))))

    def save(self, user_id: str, insight: Dict[str, Any]) -> None:
        values = {**insight, "updated_at": func.now()}
        self.db.execute(
            insert(UserInsight)
            .values(user_id=user_id, **values)
            .on_conflict_do_update(index_elements=[UserInsight.user_id], set_=values)
        )
