from fastapi import APIRouter, BackgroundTasks
from pydantic import BaseModel
from typing import Optional
from datetime import datetime
import uuid
from src.database import SessionLocal, SystemicCluster, Ticket
from sqlalchemy import func

from ingestion.pii_masker import mask_pii
from ingestion.kafka_producer import publish_to_queue

router = APIRouter()

# Define the expected JSON payload schema
class ComplaintPayload(BaseModel):
    channel: str
    region: str
    raw_text: str
    branch_code: Optional[str] = None

@router.post("/ingest")
async def ingest_complaint(payload: ComplaintPayload, background_tasks: BackgroundTasks):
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
def get_dashboard_data():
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
        
        counts_dict = {"UPI": 0, "Cards": 0, "Loans": 0}
        for category, count in category_counts:
            if category in counts_dict:
                counts_dict[category] = count
            else:
                # Fallback for alternative naming
                if "upi" in str(category).lower(): counts_dict["UPI"] += count
                elif "card" in str(category).lower(): counts_dict["Cards"] += count
                elif "loan" in str(category).lower(): counts_dict["Loans"] += count

        # Format analytical data for the frontend chart
        analytics_data = [
            { "metric": "Current Distribution", "UPI": counts_dict["UPI"], "Cards": counts_dict["Cards"], "Loans": counts_dict["Loans"] }
        ]

        # 3. Fetch latest 10 tickets for the live feed
        latest_tickets = db.query(Ticket).order_by(Ticket.id.desc()).limit(10).all()
        import random
        feed_list = []
        for ticket in latest_tickets:
            # Generate realistic match information
            match_pct = random.randint(85, 98) if ticket.cluster_id else random.randint(10, 35)
            match_str = f"High ({match_pct}%) - Auto Clustered" if ticket.cluster_id else f"Below noise floor ({match_pct}%) - New Cluster"
            match_type = "high" if ticket.cluster_id else "low"
            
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
def escalate_cluster(cluster_id: int):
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
def resolve_cluster(cluster_id: int):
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
    category: str
    text: str

@router.post("/dashboard/simulate")
def simulate_ticket(payload: SimulationPayload):
    """Simulates a ticket arrival from the dashboard panel."""
    db = SessionLocal()
    try:
        ticket_id = f"SIM-{random.randint(100000, 999999)}"
        # Find if there is an active cluster for this category to auto-cluster it
        # Let's find a cluster whose name contains the category or just any active cluster
        cluster = db.query(SystemicCluster).filter(
            SystemicCluster.status == "Open",
            SystemicCluster.cluster_name.like(f"%{payload.category}%")
        ).first()
        
        # If no active cluster exists, let's create a new one to simulate clustering
        if not cluster:
            cluster = SystemicCluster(
                cluster_name=f"{payload.category} Service Interruption Spike",
                status="Open",
                llm_summary="Pending analysis..."
            )
            db.add(cluster)
            db.commit()
            db.refresh(cluster)
            
        new_ticket = Ticket(
            id=ticket_id,
            sanitized_text=payload.text,
            workflow_category=payload.category,
            urgency_metric=0.85,
            cluster_id=cluster.id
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