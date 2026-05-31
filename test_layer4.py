import logging
import uuid
from src.database import SessionLocal, SystemicCluster, Ticket
from src.decision_engine import DecisionEngine

# Turn on INFO logging to see the output in the console
logging.basicConfig(level=logging.INFO)

db = SessionLocal()
engine = DecisionEngine()

print("\n--- Simulating 3 matching tickets arriving over time ---")

cluster = SystemicCluster(cluster_name="UPI Payment Failure Spike")
db.add(cluster)
db.commit()

# We removed the hardcoded 'TCK-101' and will generate them dynamically
tickets_data = [
    "My UPI transaction failed and money was deducted. Please help.",
    "UPI payment of Rs 500 failed at the merchant, but amount debited.",
    "Tried scanning QR code, money cut but merchant didn't receive it."
]

for text in tickets_data:
    # Generate a random, guaranteed-unique ID every time the loop runs
    unique_id = f"TCK-{str(uuid.uuid4())[:8].upper()}"
    
    new_ticket = Ticket(
        id=unique_id, 
        sanitized_text=text,
        cluster_id=cluster.id,
        workflow_category="UPI",
        urgency_metric=0.9
    )
    db.add(new_ticket)
    db.commit()
    
    engine.analyze_cluster(cluster.id)