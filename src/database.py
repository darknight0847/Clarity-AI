from sqlalchemy import create_engine, Column, Integer, String, Float, ForeignKey, DateTime
from sqlalchemy.orm import declarative_base, relationship, sessionmaker
from datetime import datetime
import os

# Read DATABASE_URL from environment. 
# - In Docker: set to postgresql://user:pass@postgres:5432/clarity_ai via .env.docker
# - Locally (uvicorn dev): falls back to SQLite, preserving your existing workflow.
SQLALCHEMY_DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:///./clarity_ai_production.db"
)

# SQLite requires the check_same_thread arg; PostgreSQL does not (and will error if passed).
connect_args = {"check_same_thread": False} if SQLALCHEMY_DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class SystemicCluster(Base):
    """The Parent Issue (e.g., 'Vadodara ATM Outage')"""
    __tablename__ = "systemic_clusters"

    id = Column(Integer, primary_key=True, index=True)
    cluster_name = Column(String, default="Unassigned Issue")
    status = Column(String, default="Open")
    llm_summary = Column(String, default="Pending analysis...")
    created_at = Column(DateTime, default=datetime.utcnow)

    # One-to-Many relationship with individual tickets
    tickets = relationship("Ticket", back_populates="cluster")

class Ticket(Base):
    """The Individual Customer Complaint"""
    __tablename__ = "tickets"

    id = Column(String, primary_key=True, index=True)
    sanitized_text = Column(String)
    workflow_category = Column(String)
    urgency_metric = Column(Float)
    created_at = Column(DateTime, default=datetime.utcnow)
    similarity_score = Column(Float, default=0.0)
    
    # Foreign Key linking to the parent issue found by Layer 3 (FAISS)
    cluster_id = Column(Integer, ForeignKey("systemic_clusters.id"))
    
    cluster = relationship("SystemicCluster", back_populates="tickets")

# Create the tables in the database
Base.metadata.create_all(bind=engine)