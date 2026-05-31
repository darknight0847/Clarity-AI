import json
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class MockKafkaProducer:
    def produce(self, topic: str, value: str):
        # In production, this pushes to a real Kafka broker via confluent_kafka
        logger.info(f"\n>>> [KAFKA MOCK - Topic: {topic}] Event Published: \n{value}\n")

producer = MockKafkaProducer()

def publish_to_queue(topic: str, payload: dict):
    """Asynchronously publishes the sanitized dictionary to the message broker."""
    producer.produce(topic, value=json.dumps(payload, indent=2))