"""
Insert the demo users. Runs after the migrations and does nothing unless
SEED_DEMO_USERS=true. The passwords are public, so never enable it anywhere real.
"""
from config import settings
from database import SessionLocal
from repositories import UserRepository
from security import hash_password

DEMO_USERS = [
    ("user_001", "john@example.com", "password123", "John Doe", "user"),
    ("user_002", "jane@example.com", "password456", "Jane Smith", "admin"),
    ("user_003", "admin@example.com", "admin123", "Admin User", "admin"),
]


def seed_demo_users() -> None:
    with SessionLocal.begin() as db:
        users = UserRepository(db)
        for user_id, email, password, name, role in DEMO_USERS:
            users.add_if_missing(
                id=user_id,
                email=email,
                password_hash=hash_password(password),
                name=name,
                role=role,
            )


if __name__ == "__main__":
    if settings.seed_demo_users:
        seed_demo_users()
        print("Demo users are present")
    else:
        print("SEED_DEMO_USERS is not enabled, skipping")
