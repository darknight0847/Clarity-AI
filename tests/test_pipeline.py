import os
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Set up environment override for testing database before importing db modules
TEST_DB_URL = "sqlite:///./clarity_ai_test.db"
os.environ["DATABASE_URL"] = TEST_DB_URL
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"

from src.database import Base, SystemicCluster, Ticket
from ingestion.pii_masker import mask_pii
from app.api.v1.endpoints import is_english
from src.models.sentiment import SentimentAnalyzer
from src.models.classifier import IntentClassifier
from src.embedding_engine import DeduplicationEngine
from src.decision_engine import DecisionEngine

# Setup database fixtures for clean test isolation
@pytest.fixture(scope="module")
def test_db():
    engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        if os.path.exists("./clarity_ai_test.db"):
            try:
                os.remove("./clarity_ai_test.db")
            except PermissionError:
                pass

# --- LAYER 1 TESTS: Secure Ingestion & PII Redaction ---

def test_pii_masking_aadhaar():
    raw_text = "My Aadhaar number is 5432 9876 1234 and my brother's is 987654321012."
    masked = mask_pii(raw_text)
    assert "[AADHAAR_REDACTED]" in masked
    assert "5432 9876 1234" not in masked
    assert "987654321012" not in masked

def test_pii_masking_pan():
    raw_text = "Please check my PAN number ABCDE1234F or abcde5678g."
    masked = mask_pii(raw_text)
    assert "[PAN_REDACTED]" in masked
    assert "ABCDE1234F" not in masked
    assert "abcde5678g" not in masked

def test_pii_masking_phone_and_account():
    raw_text = "Call me at 9876543210 or check my card ending 1234567890123456."
    masked = mask_pii(raw_text)
    assert "[PHONE_REDACTED]" in masked
    assert "[ACCOUNT_REDACTED]" in masked
    assert "9876543210" not in masked
    assert "1234567890123456" not in masked

def test_pii_masking_names():
    raw_text = "I spoke to Dev Patel yesterday about my card block."
    masked = mask_pii(raw_text)
    assert "[NAME_REDACTED]" in masked
    assert "Dev Patel" not in masked

def test_language_filtering():
    english_text = "I did not receive my credit card statement this month."
    hinglish_text = "Mera card block ho gaya hai, please help karo."
    hindi_text = "मेरा खाता ब्लॉक हो गया है।"
    
    assert is_english(english_text) is True
    assert is_english(hinglish_text) is False
    assert is_english(hindi_text) is False

# --- LAYER 2 TESTS: AI Intelligence Pipeline ---

@pytest.fixture(scope="module")
def sentiment_analyzer():
    return SentimentAnalyzer()

@pytest.fixture(scope="module")
def intent_classifier():
    return IntentClassifier()

def test_sentiment_urgency_negative(sentiment_analyzer):
    result = sentiment_analyzer.get_urgency("This is a disaster, my money has been stolen and I am extremely angry!")
    assert result["sentiment"] == "Negative"
    assert result["urgency_metric"] == 1.0

def test_sentiment_urgency_neutral(sentiment_analyzer):
    result = sentiment_analyzer.get_urgency("I would like to query my account balance status.")
    assert result["sentiment"] == "Neutral"
    assert result["urgency_metric"] == 0.5

def test_intent_classification(intent_classifier):
    upi_result = intent_classifier.classify("UPI transaction failed, money debited but not received by merchant.")
    card_result = intent_classifier.classify("My credit card was charged twice for a single transaction.")
    kyc_result = intent_classifier.classify("I submitted my Aadhaar card but my KYC document verification is still pending.")
    
    assert upi_result["workflow_category"] == "UPI and Digital Payments"
    assert card_result["workflow_category"] == "Credit Cards"
    assert kyc_result["workflow_category"] == "KYC and Onboarding"

# --- LAYER 3 TESTS: Vector Core (FAISS Deduplication) ---

@pytest.fixture(scope="module")
def dedup_engine():
    # Setup fresh, temporary FAISS index paths for test isolation
    old_index_path = "cache/faiss_index.bin"
    old_store_path = "cache/ticket_store.json"
    
    # Temporarily remove existing cache if it exists to start fresh
    for path in [old_index_path, old_store_path]:
        if os.path.exists(path):
            try:
                os.remove(path)
            except Exception:
                pass
                
    engine = DeduplicationEngine()
    yield engine
    
    # Clean up test FAISS cache
    for path in [old_index_path, old_store_path]:
        if os.path.exists(path):
            try:
                os.remove(path)
            except Exception:
                pass

def test_faiss_deduplication(dedup_engine):
    # Ingest a baseline ticket
    t1_id = "T1"
    t1_text = "UPI transaction failed at merchant, account debited but transfer status shows pending."
    res1 = dedup_engine.check_duplicate(t1_id, t1_text, category="UPI and Digital Payments")
    
    # Check similar issue (duplicate)
    t2_id = "T2"
    t2_text = "My UPI payment failed at the shop, amount deducted but payment pending."
    res2 = dedup_engine.check_duplicate(t2_id, t2_text, category="UPI and Digital Payments")
    
    assert res2["is_duplicate"] is True
    assert res2["matched_ticket_id"] == t1_id
    assert res2["similarity_score"] >= 0.42 # Clears category-matched threshold

def test_faiss_category_mismatch_penalty(dedup_engine):
    # Ingest a card ticket
    t3_id = "T3"
    t3_text = "I got charged twice on my credit card."
    res3 = dedup_engine.check_duplicate(t3_id, t3_text, category="Credit Cards")
    
    # Check similar phrasing but in different category (Loans)
    t4_id = "T4"
    t4_text = "I got charged twice on my loan account."
    res4 = dedup_engine.check_duplicate(t4_id, t4_text, category="Loans and Mortgages")
    
    # Should apply category mismatch penalty and not match as duplicate
    assert res4["is_duplicate"] is False

# --- LAYER 4 TESTS: Storage & Decision Engine ---

def test_decision_engine_escalation(test_db):
    # 1. Create a fresh systemic cluster
    cluster = SystemicCluster(
        cluster_name="UPI Auto-Debits Failure",
        status="Open",
        llm_summary="Pending analysis..."
    )
    test_db.add(cluster)
    test_db.commit()
    test_db.refresh(cluster)
    
    # 2. Add tickets to breach threshold (threshold = 3)
    t1 = Ticket(id="T_DB1", sanitized_text="UPI failed.", workflow_category="UPI", urgency_metric=0.8, cluster_id=cluster.id)
    t2 = Ticket(id="T_DB2", sanitized_text="UPI debited.", workflow_category="UPI", urgency_metric=0.8, cluster_id=cluster.id)
    test_db.add_all([t1, t2])
    test_db.commit()
    
    # Instantiate decision engine
    decision_engine = DecisionEngine()
    
    # Analyze with 2 tickets (below threshold of 3)
    decision_engine.analyze_cluster(cluster.id)
    test_db.refresh(cluster)
    assert cluster.status == "Open"
    
    # Add 3rd ticket to breach threshold
    t3 = Ticket(id="T_DB3", sanitized_text="UPI money stuck.", workflow_category="UPI", urgency_metric=0.8, cluster_id=cluster.id)
    test_db.add(t3)
    test_db.commit()
    
    # Analyze with 3 tickets (should trigger escalation authorization)
    decision_engine.analyze_cluster(cluster.id)
    test_db.refresh(cluster)
    assert cluster.status == "Pending_Authorization"
    assert "Awaiting manual user authorization" in cluster.llm_summary
