"""
The tests need a real PostgreSQL server. They always use the database named by
TEST_DB_NAME (default "inference_test"), never the one the service itself uses.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path.insert(0, ROOT)

os.environ["DB_NAME"] = os.environ.get("TEST_DB_NAME", "inference_test")
os.environ.setdefault("DB_USER", "postgres")
os.environ.setdefault("DB_PASSWORD", "postgres")
os.environ.setdefault("RABBITMQ_HOST", "localhost")

import pytest
from alembic import command
from alembic.config import Config


from sqlalchemy import delete

from database import SessionLocal
from models import InferenceJob, UserInsight


@pytest.fixture(scope="session", autouse=True)
def migrated_database():
    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture(autouse=True)
def empty_tables(migrated_database):
    with SessionLocal.begin() as db:
        db.execute(delete(InferenceJob))
        db.execute(delete(UserInsight))
