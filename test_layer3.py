from src.embedding_engine import DeduplicationEngine
import json

engine = DeduplicationEngine()

tickets = [
    {
        "id": "TCK-001", 
        "text": "My UPI transaction failed and money was deducted. Please help."
    },
    {
        "id": "TCK-002", 
        "text": "I need to order a new cheque book for my savings account."
    },
    {
        "id": "TCK-003", 
        "text": "UPI payment of Rs 500 failed at the merchant, but amount debited from account."
    }
]

print("\n--- Starting Vector Deduplication Test ---")
for t in tickets:
    print(f"\nProcessing {t['id']}: '{t['text']}'")
    # Pass threshold=0.68 to catch conversational variants
    result = engine.check_duplicate(t['id'], t['text'], threshold=0.68)
    print(json.dumps(result, indent=2))