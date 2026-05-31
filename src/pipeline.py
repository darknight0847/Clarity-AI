import json
import logging
from src.models.sentiment import SentimentAnalyzer
from src.models.classifier import IntentClassifier

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class AIPipelineWorker:
    def __init__(self):
        # Initialize models once to prevent memory overhead per-message
        self.sentiment_engine = SentimentAnalyzer()
        self.intent_engine = IntentClassifier()

    def process_event(self, event_json: str):
        """
        Consumes a sanitized event from the message queue and runs AI enrichment.
        """
        logger.info("\n--- [WORKER] Processing New Event ---")
        event = json.loads(event_json)
        clean_text = event.get('sanitized_text', '')
        
        # 1. Extract Intelligence
        logger.info("Running AI Classification...")
        sentiment_data = self.sentiment_engine.get_urgency(clean_text)
        intent_data = self.intent_engine.classify(clean_text)
        
        # 2. Enrich the payload
        enriched_event = {
            **event,
            "intelligence": {
                "urgency": sentiment_data,
                "workflow": intent_data
            },
            "status": "enriched_layer_2"
        }
        
        logger.info(f"[WORKER] Result -> Category: {intent_data['workflow_category']} | Urgency: {sentiment_data['sentiment']}")
        logger.info(f"[WORKER] Final Enriched Payload:\n{json.dumps(enriched_event, indent=2)}\n")
        
        # (In Step 4, we will pass this enriched_event to Layer 3 for Vector Deduplication)

# For local testing
if __name__ == "__main__":
    worker = AIPipelineWorker()
    
    # Simulating a payload grabbed from the Kafka queue
    mock_payload = json.dumps({
        "ticket_id": "TCK-ABC12345",
        "sanitized_text": "UPI transaction of INR 5000 failed but money deducted. Please refund ASAP.",
        "channel": "Twitter",
        "region": "Vadodara"
    })
    
    worker.process_event(mock_payload)