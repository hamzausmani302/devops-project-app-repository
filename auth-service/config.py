# settings.py
from pathlib import Path

from dotenv import load_dotenv
from pydantic_settings import BaseSettings
from sqlalchemy import URL
from pydantic import Field, SecretStr, computed_field

# Variables that are already set win over the ones in .env.
load_dotenv(Path(__file__).with_name(".env"))

class AppConfig(BaseSettings):
    app_name: str = Field(default="auth-service")
    debug: bool = False
    port: int = 8081
    db_host: str = "localhost"
    db_port: int = 5432
    db_name: str
    db_user: str
    db_password: SecretStr
    token_expiry_hours: int = Field(default=1, ge=1)
    seed_demo_users: bool = False

    @property
    def database_url(self) -> URL:
        return URL.create(
            "postgresql+psycopg",
            username=self.db_user,
            password=self.db_password.get_secret_value(),
            host=self.db_host,
            port=self.db_port,
            database=self.db_name,
        )

    @computed_field
    @property  
    def version(self) -> str:
        return open(".ver", "r").read()

settings = AppConfig()
