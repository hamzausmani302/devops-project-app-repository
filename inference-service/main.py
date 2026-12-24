from rabbitmq_message_adapter import RabbitMQPublisher
import json
import time
from config import settings
from database import SessionLocal
from insights import build_insight
from repositories import InferenceJobRepository, UserInsightRepository

from opentelemetry import trace
from opentelemetry.propagate import extract
from opentelemetry.trace import SpanKind

from telemetry import configure_opentelemetry, trace_function, trace_span

configure_opentelemetry(settings)

print(settings.rabbitmq_host, settings.rabbitmq_port, settings.rabbitmq_topic)


@trace_function("Inference consume Function")
def consume(channel, method, properties, body):
    payload = json.loads(body.decode())
    headers = properties.headers or {}
    parent_context = extract(headers)
    print(f"Processing order {payload['id']} for user {payload['user_id']} | headers = {headers}")
    # print(method,properties, channel )
    with trace_span("process_order", { 
    }, SpanKind.CONSUMER, parent_context):
        with SessionLocal.begin() as db:
            should_process = InferenceJobRepository(db).start(payload)

        if not should_process:
            print(f"Order {payload['id']} is already completed, skipping")
            channel.basic_ack(delivery_tag=method.delivery_tag)
            return

        status, error = "completed", None
        try:
            run_inference(payload)
        except Exception as exc:
            status, error = "failed", str(exc)

        with SessionLocal.begin() as db:
            if status == "completed":
                complete_order(db, payload)
            else:
                InferenceJobRepository(db).finish(payload["id"], status, error)

        # Acknowledge only once the result is saved. If the database is down the
        # service exits instead, and RabbitMQ delivers the message again.
        channel.basic_ack(delivery_tag=method.delivery_tag)
        print(f"Order {payload['id']} {status}" + (f": {error}" if error else ""))


def complete_order(db, payload):
    """Complete the order and refresh the user's insight from all their orders"""
    user_id = payload["user_id"]
    jobs = InferenceJobRepository(db)
    insights = UserInsightRepository(db)

    insights.lock(user_id)
    jobs.finish(payload["id"], "completed")
    insight = build_insight(jobs.completed_for_user(user_id))
    insights.save(user_id, insight)
    print(f"Insight for user {user_id}: {insight['summary']}")


def run_inference(payload):
    """Simulated generation work"""
    time.sleep(20)
    print(f"Processing product id= {payload['product_id']}")
    time.sleep(10)


if __name__ == "__main__":
    consumer = RabbitMQPublisher(topic=settings.rabbitmq_topic, 
                                 host=settings.rabbitmq_host, 
                                 port=settings.rabbitmq_port)
    consumer.consume(consume)
