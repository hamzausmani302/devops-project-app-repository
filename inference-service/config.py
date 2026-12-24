# settings.py
from pathlib import Path

from dotenv import load_dotenv
from pydantic_settings import BaseSettings
from sqlalchemy import URL
from pydantic import Field, SecretStr, computed_field, BaseModel

# Variables that are already set win over the ones in .env.
load_dotenv(Path(__file__).with_name(".env"))

class TelemetryConfig(BaseModel):
        endpoint_url: str = "localhost:4317"

class AppConfig(BaseSettings):
    app_name: str = Field(default="inference-service")
    debug: bool = False
    rabbitmq_host: str
    rabbitmq_port: int = 5672
    rabbitmq_topic: str = "orders"
    telemetry: TelemetryConfig = TelemetryConfig()
    db_host: str = "localhost"
    db_port: int = 5432
    db_name: str
    db_user: str
    db_password: SecretStr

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
