"""
The tests need a real PostgreSQL server. They always use the database named by
TEST_DB_NAME (default "auth_test"), never the one the service itself uses.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path.insert(0, ROOT)

os.environ["DB_NAME"] = os.environ.get("TEST_DB_NAME", "auth_test")
os.environ.setdefault("DB_USER", "postgres")
os.environ.setdefault("DB_PASSWORD", "postgres")

import pytest
from alembic import command
from alembic.config import Config


from sqlalchemy import delete

from database import SessionLocal
from models import User
from seed import seed_demo_users


@pytest.fixture(scope="session", autouse=True)
def migrated_database():
    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture(autouse=True)
def demo_users(migrated_database):
    with SessionLocal.begin() as db:
        db.execute(delete(User))
    seed_demo_users()
