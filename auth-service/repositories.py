from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from models import User, UserSession
from security import hash_token


class UserRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, user_id: str) -> Optional[User]:
        return self.db.get(User, user_id)

    def get_by_email(self, email: str) -> Optional[User]:
        return self.db.scalar(select(User).where(User.email == email))

    def add_if_missing(self, **fields) -> None:
        self.db.execute(insert(User).values(**fields).on_conflict_do_nothing())


class SessionRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(self, user_id: str, token: str, lifetime: timedelta) -> None:
        now = datetime.now(timezone.utc)
        # Clear out this user's old sessions so the table does not grow forever.
        self.db.execute(
            delete(UserSession).where(
                UserSession.user_id == user_id, UserSession.expires_at <= now
            )
        )
        self.db.add(
            UserSession(
                token_hash=hash_token(token),
                user_id=user_id,
                expires_at=now + lifetime,
            )
        )

    def get_user(self, token: str) -> Optional[User]:
        """Return the owner of an unexpired session."""
        return self.db.scalar(
            select(User)
            .join(UserSession, UserSession.user_id == User.id)
            .where(
                UserSession.token_hash == hash_token(token),
                UserSession.expires_at > datetime.now(timezone.utc),
            )
        )

    def delete(self, token: str) -> None:
        self.db.execute(
            delete(UserSession).where(UserSession.token_hash == hash_token(token))
        )
