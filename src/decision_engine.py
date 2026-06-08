from src.database import SessionLocal, SystemicCluster, Ticket
import logging

logger = logging.getLogger(__name__)

class DecisionEngine:
    def __init__(self):
        self.trigger_threshold = 3  # Trigger LLM automatically if a cluster hits 3 tickets

    def analyze_cluster(self, cluster_id: int):
        """Monitors cluster size and flags for GenAI reporting if needed."""
        db = SessionLocal()
        cluster = db.query(SystemicCluster).filter(SystemicCluster.id == cluster_id).first()
        ticket_count = len(cluster.tickets)
        
        logger.info(f"Cluster #{cluster_id} now has {ticket_count} tickets.")
        
        if ticket_count >= self.trigger_threshold and cluster.status == "Open":
            logger.info(f"🚨 ALERT: Cluster #{cluster_id} reached threshold! Awaiting user authorization for LLM Synthesis...")
            
            # Update the database status to wait for user approval instead of auto-triggering
            cluster.status = "Pending_Authorization"
            cluster.llm_summary = "Threshold reached. Awaiting manual user authorization to trigger GenAI..."
            db.commit()
            
        db.close()

    def _mock_llm_call(self, texts: list) -> str:
        """Calls the Gemini API if a key is provided, otherwise falls back to a dynamic mock."""
        import os
        from dotenv import load_dotenv
        
        # Load environment variables from .env file
        load_dotenv()
        api_key = os.getenv("GEMINI_API_KEY")
        
        if api_key:
            try:
                from google import genai
                client = genai.Client(api_key=api_key)
                
                prompt = (
                    "You are a Site Reliability Engineer (SRE). Analyze the following cluster of "
                    "customer complaints and write a concise, professional 2-3 sentence Root Cause "
                    "Analysis report identifying the systemic issue. Start your response with "
                    "'AUTOMATED ROOT CAUSE REPORT:'\n\nComplaints:\n"
                ) + "\n".join([f"- {t}" for t in texts])
                
                logger.info("Calling Gemini API for synthesis...")
                response = client.models.generate_content(
                    model='gemini-2.5-flash',
                    contents=prompt,
                )
                return response.text.strip()
            except Exception as e:
                logger.error(f"Gemini API failed: {e}. Falling back to mock synthesis.")
                
        # --- Fallback Dynamic Mock if no API key is found ---
        combined_text = " ".join(texts).lower()
        
        if any(k in combined_text for k in ["kyc", "document", "verification", "onboard", "identity"]):
            return (
                "AUTOMATED ROOT CAUSE REPORT: \n"
                "Multiple users are experiencing delays and errors in the KYC and document verification process. "
                "Identity verification workflows are stalling or dropping connections. Immediate investigation into the "
                "document processing pipeline and third-party verification APIs is required."
            )
        elif any(k in combined_text for k in ["otp", "login", "password", "auth", "block", "locked"]):
            return (
                "AUTOMATED ROOT CAUSE REPORT: \n"
                "Multiple users are reporting failures with the authentication and OTP delivery systems. "
                "Users are unable to log in, and SMS gateway delays are suspected. Please check the authentication "
                "services and SMS provider health."
            )
        elif any(k in combined_text for k in ["card", "double", "twice", "charge", "duplicate"]):
            return (
                "AUTOMATED ROOT CAUSE REPORT: \n"
                "Multiple users are reporting duplicate credit card transactions. "
                "Cardholders are being charged twice for a single transaction. "
                "Immediate rollback and check on the payment gateway idempotency is required."
            )
        elif any(k in combined_text for k in ["loan", "mortgage", "emi", "bounced"]):
            return (
                "AUTOMATED ROOT CAUSE REPORT: \n"
                "Multiple users are reporting failures with EMI auto-debits and loan payment processing. "
                "Investigate the automated clearing house (ACH) batch processes and loan management system integrations."
            )
        else:
            return (
                "AUTOMATED ROOT CAUSE REPORT: \n"
                "Multiple users are experiencing localized UPI transaction failures where "
                "funds are debited but merchant settlement fails. Immediate backend reconciliation "
                "and server health checks required for the payment gateway."
            )