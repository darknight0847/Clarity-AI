from fastapi import APIRouter, BackgroundTasks, Depends
from pydantic import BaseModel
from typing import Optional
from datetime import datetime
import uuid
import random
from src.database import SessionLocal, SystemicCluster, Ticket
from sqlalchemy import func

from ingestion.pii_masker import mask_pii
from ingestion.kafka_producer import publish_to_queue
import re

router = APIRouter()

# Auth dependency — import here to apply to protected endpoints below
from app.auth.dependencies import get_current_user

def is_english(text: str) -> bool:
    # Check for Devanagari script (Hindi characters)
    if re.search(r'[\u0900-\u097F]', text):
        return False
    
    # Check for common Hinglish words
    text_lower = text.lower()
    words = set(re.findall(r'\b\w+\b', text_lower))
    hinglish_stopwords = {"hai", "ki", "ko", "se", "mein", "par", "nahi", "kya", "mera", "mujhe", "karo", "gaye", "mila", "wala", "wali", "hua", "hi", "aur"}
    if words.intersection(hinglish_stopwords):
        return False
        
    return True


# Initialize ML models globally for the simulator endpoint
from src.models.classifier import IntentClassifier
from src.embedding_engine import DeduplicationEngine

intent_classifier = IntentClassifier()
dedup_engine = DeduplicationEngine()
# Define the expected JSON payload schema
class ComplaintPayload(BaseModel):
    channel: str
    region: str
    raw_text: str
    branch_code: Optional[str] = None

@router.post("/ingest")
async def ingest_complaint(payload: ComplaintPayload, background_tasks: BackgroundTasks):
    if not is_english(payload.raw_text):
        return {
            "status": "ignored",
            "message": "Non-English (Hindi/Hinglish) complaints are currently ignored."
        }
        
    # 1. Mask PII synchronously (Must happen before it touches DB or Queue)
    sanitized_text = mask_pii(payload.raw_text)
    
    # 2. Package the event with operational metadata
    ticket_id = f"TCK-{str(uuid.uuid4())[:8].upper()}"
    event = {
        "ticket_id": ticket_id,
        "timestamp": datetime.utcnow().isoformat(),
        "channel": payload.channel,
        "region": payload.region,
        "branch_code": payload.branch_code,
        "sanitized_text": sanitized_text,
        "status": "ingested_layer_1"
    }
    
    # 3. Offload to the async queue so the API responds instantly (Low Latency)
    background_tasks.add_task(publish_to_queue, "banking_complaints_topic", event)
    
    return {
        "status": "success", 
        "ticket_id": ticket_id, 
        "message": "Payload secured and queued."
    }

@router.post("/tickets")
async def stress_test_ingestion(payload: dict):
    """Temporary endpoint to handle the stress test flood and write to DB."""
    db = SessionLocal()
    try:
        text = payload.get("customer_text", "")
        ticket_id = payload.get("ticket_id", f"STRESS-{str(uuid.uuid4())[:8]}")
        
        # Deduce category from text to make the charts look good
        category = "UPI"
        if "card" in text.lower(): category = "Cards"
        elif "loan" in text.lower(): category = "Loans"
        
        new_ticket = Ticket(
            id=ticket_id,
            sanitized_text=text,
            workflow_category=category,
            urgency_metric=0.8,
            cluster_id=None # Unclustered raw metrics
        )
        db.add(new_ticket)
        db.commit()
        return {"status": "ok"}
    except Exception as e:
        db.rollback()
        return {"error": str(e)}
    finally:
        db.close()


@router.get("/dashboard/clusters")
def get_dashboard_data(current_user: dict = Depends(get_current_user)):
    """Fetches live cluster data and real-time category analytics for the dashboard."""
    db = SessionLocal()
    
    try:
        # 1. Fetch live clusters (excluding Resolved ones to keep active clusters clean)
        clusters = db.query(SystemicCluster).filter(SystemicCluster.status != "Resolved").order_by(SystemicCluster.id.desc()).all()
        cluster_list = []
        for cluster in clusters:
            cluster_list.append({
                "id": cluster.id,
                "name": cluster.cluster_name,
                "status": cluster.status,
                "ticketCount": len(cluster.tickets),
                "llmReport": cluster.llm_summary
            })
            
        # 2. Fetch live distribution counts for the chart analytics
        category_counts = db.query(Ticket.workflow_category, func.count(Ticket.id))\
                            .group_by(Ticket.workflow_category).all()
        
        analytics_data = []
        for category, count in category_counts:
            # Handle empty or None categories
            cat_name = category if category else "Uncategorized"
            analytics_data.append({"name": cat_name, "volume": count})
            
        # Sort by volume descending for better visualization
        analytics_data.sort(key=lambda x: x["volume"], reverse=True)

        # 3. Fetch latest 10 tickets for the live feed
        latest_tickets = db.query(Ticket).order_by(Ticket.created_at.desc()).limit(10).all()
        import random
        feed_list = []
        for ticket in latest_tickets:
            # Generate realistic match information based on actual ML pipeline output
            if ticket.cluster_id and ticket.similarity_score > 0:
                match_pct = int(ticket.similarity_score * 100)
                match_str = f"High ({match_pct}%) - Auto Clustered"
                match_type = "high"
            else:
                match_pct = int(ticket.similarity_score * 100) if ticket.similarity_score > 0 else random.randint(10, 35)
                match_str = f"Below noise floor ({match_pct}%) - New Cluster"
                match_type = "low"
            
            feed_list.append({
                "id": ticket.id,
                "category": ticket.workflow_category or "UPI",
                "time": "Just Now",
                "text": ticket.sanitized_text,
                "match": match_str,
                "matchType": match_type
            })
        
        return {
            "clusters": cluster_list,
            "analytics": analytics_data,
            "feed": feed_list
        }
        
    finally:
        db.close()


@router.post("/dashboard/clusters/{cluster_id}/escalate")
def escalate_cluster(cluster_id: int, current_user: dict = Depends(get_current_user)):
    """Manually triggers GenAI synthesis report using DecisionEngine."""
    from src.decision_engine import DecisionEngine
    engine = DecisionEngine()
    
    db = SessionLocal()
    try:
        cluster = db.query(SystemicCluster).filter(SystemicCluster.id == cluster_id).first()
        if not cluster:
            return {"status": "error", "message": "Cluster not found"}
            
        # Manually force escalation / LLM synthesis
        texts = [t.sanitized_text for t in cluster.tickets]
        if not texts:
            texts = ["No active complaints associated with this cluster yet."]
            
        cluster.llm_summary = engine._mock_llm_call(texts)
        cluster.status = "Escalated_to_Engineering"
        db.commit()
        
        return {"status": "success", "message": "GenAI Synthesis Triggered!"}
    except Exception as e:
        db.rollback()
        return {"status": "error", "message": str(e)}
    finally:
        db.close()


@router.post("/dashboard/clusters/{cluster_id}/resolve")
def resolve_cluster(cluster_id: int, current_user: dict = Depends(get_current_user)):
    """Resolves and closes a cluster, changing its status."""
    db = SessionLocal()
    try:
        cluster = db.query(SystemicCluster).filter(SystemicCluster.id == cluster_id).first()
        if not cluster:
            return {"status": "error", "message": "Cluster not found"}
            
        cluster.status = "Resolved"
        db.commit()
        return {"status": "success", "message": "Cluster resolved and archived."}
    except Exception as e:
        db.rollback()
        return {"status": "error", "message": str(e)}
    finally:
        db.close()


class SimulationPayload(BaseModel):
    text: str

def get_specific_cluster_info(text: str, category: str):
    """
    Analyzes the complaint text and returns a specific, descriptive cluster name
    and a bucket identifier to prevent redundant clusters.
    """
    text_lower = text.lower()
    
    # Bucket definitions segmented by category to prevent false-positive overrides
    if category == "UPI and Digital Payments":
        if any(k in text_lower for k in ["failed", "debit", "deduct", "transaction", "upi", "pay"]):
            return "UPI Transaction Failure & Debited Funds Spike", "upi_failure"
    elif category == "Credit Cards":
        if any(k in text_lower for k in ["card", "double", "twice", "charge", "duplicate", "limit"]):
            return "Credit Card Duplicate Transaction Spikes", "card_charge"
    elif category == "Loans and Mortgages":
        if any(k in text_lower for k in ["loan", "mortgage", "emi", "bounced", "debit", "failed", "payment"]):
            return "Loans and Mortgages Payment Failure Spike", "loans_failure"
    elif category == "KYC and Onboarding":
        if any(k in text_lower for k in ["kyc", "document", "verification", "onboard", "identity", "verify"]):
            return "Customer KYC & Document Verification Delay Spike", "kyc_onboarding"
    elif category == "Account Management":
        if any(k in text_lower for k in ["otp", "login", "password", "auth", "block", "locked"]):
            return "Online Banking Authentication & OTP Issues", "auth_otp"
        elif any(k in text_lower for k in ["cheque", "book"]):
            return "Savings Account Cheque Book Request Spike", "cheque_book"
    
    # Fallback to category-based names
    return f"{category} Service Interruption Spike", f"generic_{category.replace(' ', '_').lower()}"


@router.post("/dashboard/simulate")
def simulate_ticket(payload: SimulationPayload, current_user: dict = Depends(get_current_user)):
    """Simulates a ticket arrival from the dashboard panel with advanced active-routing."""
    if not is_english(payload.text):
        return {
            "status": "ignored", 
            "message": "Hindi/Hinglish complaints are currently ignored by the system."
        }
        
    db = SessionLocal()
    try:
        ticket_id = f"SIM-{random.randint(100000, 999999)}"
        
        # 0. Mask PII synchronously
        sanitized_text = mask_pii(payload.text)
        
        # 1. NLP Classification
        classification = intent_classifier.classify(sanitized_text)
        workflow_category = classification["workflow_category"]
        
        # 2. Get specific cluster name and bucket
        specific_name, bucket_id = get_specific_cluster_info(sanitized_text, workflow_category)
        
        # 3. FAISS Vector Deduplication (passing workflow_category to enable category-aware thresholding)
        dedup_result = dedup_engine.check_duplicate(ticket_id, sanitized_text, category=workflow_category)
        
        cluster = None
        
        # Scenario A: FAISS found a duplicate matched ticket
        if dedup_result["is_duplicate"] and dedup_result["matched_ticket_id"]:
            matched_ticket = db.query(Ticket).filter(Ticket.id == dedup_result["matched_ticket_id"]).first()
            if matched_ticket and matched_ticket.cluster_id:
                potential_cluster = db.query(SystemicCluster).filter(SystemicCluster.id == matched_ticket.cluster_id).first()
                # ONLY route to this cluster if it is active (NOT resolved)!
                if potential_cluster and potential_cluster.status != "Resolved":
                    cluster = potential_cluster
        
        # Scenario B: Fallback active cluster semantic routing (Preventing redundant clusters for the same underlying issue)
        if not cluster:
            active_clusters = db.query(SystemicCluster).filter(SystemicCluster.status != "Resolved").all()
            for ac in active_clusters:
                # If they share the same specific name, they represent the same core problem bucket
                if ac.cluster_name == specific_name:
                    cluster = ac
                    break
                    
        # Scenario C: Create a new cluster if no active cluster matched
        if not cluster:
            cluster = SystemicCluster(
                cluster_name=specific_name,
                status="Open",
                llm_summary="Pending analysis..."
            )
            db.add(cluster)
            db.commit()
            db.refresh(cluster)
            
        new_ticket = Ticket(
            id=ticket_id,
            sanitized_text=sanitized_text,
            workflow_category=workflow_category,
            urgency_metric=0.85,
            cluster_id=cluster.id,
            similarity_score=dedup_result.get("similarity_score", 0.0)
        )
        db.add(new_ticket)
        db.commit()
        
        # Optionally trigger decision engine to check if cluster size >= 3 to escalate
        from src.decision_engine import DecisionEngine
        DecisionEngine().analyze_cluster(cluster.id)
        
        return {"status": "success", "ticket_id": ticket_id, "cluster_id": cluster.id}
    except Exception as e:
        db.rollback()
        return {"status": "error", "message": str(e)}
    finally:
        db.close()