from src.database import SessionLocal, SystemicCluster, Ticket
import logging

logger = logging.getLogger(__name__)

class DecisionEngine:
    def __init__(self):
        self.trigger_threshold = 3  # Trigger LLM if a cluster hits 3 tickets

    def analyze_cluster(self, cluster_id: int):
        """Monitors cluster size and triggers GenAI reporting if needed."""
        db = SessionLocal()
        cluster = db.query(SystemicCluster).filter(SystemicCluster.id == cluster_id).first()
        ticket_count = len(cluster.tickets)
        
        logger.info(f"Cluster #{cluster_id} now has {ticket_count} tickets.")
        
        if ticket_count >= self.trigger_threshold and cluster.status == "Open":
            logger.info(f"🚨 ALERT: Cluster #{cluster_id} breached threshold! Triggering LLM Synthesis...")
            
            # Gather all texts to send to the LLM
            texts = [t.sanitized_text for t in cluster.tickets]
            
            # Mocking a call to GPT-4 / Llama-3
            generated_summary = self._mock_llm_call(texts)
            
            # Update the database with the AI report and escalate status
            cluster.llm_summary = generated_summary
            cluster.status = "Escalated_to_Engineering"
            db.commit()
            
            logger.info(f"✅ LLM Report Generated:\n{generated_summary}\n")
            
        db.close()

    def _mock_llm_call(self, texts: list) -> str:
        """Simulates passing the array of complaints to an LLM for root-cause analysis."""
        return (
            "AUTOMATED ROOT CAUSE REPORT: \n"
            "Multiple users are experiencing localized UPI transaction failures where "
            "funds are debited but merchant settlement fails. Immediate backend reconciliation "
            "and server health checks required for the payment gateway."
        )