# settings.py
from pathlib import Path

from dotenv import load_dotenv
from pydantic_settings import BaseSettings
from sqlalchemy import URL
from pydantic import Field, SecretStr, computed_field

# Variables that are already set win over the ones in .env.
load_dotenv(Path(__file__).with_name(".env"))

class AppConfig(BaseSettings):
    app_name: str = Field(default="catalog-service")
    debug: bool = False
    port: int = 8000
    rabbitmq_host: str = "localhost"
    rabbitmq_port: int = 5672
    rabbitmq_topic: str = "orders"
    auth_service_url: str = "http://auth-service:8081"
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
    


from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import (
    BatchSpanProcessor
)
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import (
    OTLPSpanExporter,
    
)
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, ConsoleSpanExporter



def configure_opentelemetry(config):

    resource = Resource.create({
        "service.name": config.app_name,
        "service.version": config.version,
    })

    provider = TracerProvider(
        resource=resource
    )

    # exporter = OTLPSpanExporter(
    #     endpoint="localhost:4317",
    #     insecure=True,
    # )
    exporter = ConsoleSpanExporter()
    provider.add_span_processor(
        BatchSpanProcessor(exporter)                                                    
    )

    trace.set_tracer_provider(provider)

    return provider

settings = AppConfig()
