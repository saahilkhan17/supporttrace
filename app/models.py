import uuid
from datetime import UTC, datetime

from sqlalchemy import JSON, Boolean, Column, DateTime, Float, Integer, String, Text

from .db import Base


def uid():
    return str(uuid.uuid4())


def now():
    return datetime.now(UTC)

class Case(Base):
    __tablename__ = "cases"
    id = Column(String, primary_key=True, default=uid)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=False)
    severity = Column(String, default="Medium")
    category = Column(String, default="General")
    status = Column(String, default="Open")
    scenario_id = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), default=now)

class Investigation(Base):
    __tablename__ = "investigations"
    id = Column(String, primary_key=True, default=uid)
    case_id = Column(String, nullable=False, index=True)
    # Status values: running, awaiting_review, approved, rejected, needs_more, escalated, verified, verification_failed
    status = Column(String, default="running")
    classification = Column(String, default="")
    hypotheses = Column(JSON, default=list)
    steps = Column(JSON, default=list)
    diagnosis = Column(JSON, default=dict)
    recommendation = Column(JSON, default=dict)
    confidence = Column(Float, default=0.0)
    reviews = Column(JSON, default=list)
    created_at = Column(DateTime(timezone=True), default=now)
    updated_at = Column(DateTime(timezone=True), default=now, onupdate=now)

class Evidence(Base):
    __tablename__ = "evidence"
    id = Column(String, primary_key=True, default=uid)
    investigation_id = Column(String, nullable=False, index=True)
    case_id = Column(String, nullable=True)
    type = Column(String, nullable=False)  # log, api, sql, documentation
    source = Column(String, nullable=False)
    request_id = Column(String, nullable=True)
    content = Column(Text, default="")
    hypothesis_id = Column(String, nullable=True)
    stance = Column(String, default="neutral")  # supports, contradicts, neutral
    created_at = Column(DateTime(timezone=True), default=now)

class KnowledgeArticle(Base):
    __tablename__ = "knowledge_articles"
    id = Column(String, primary_key=True, default=uid)
    title = Column(String, nullable=False)
    symptoms = Column(Text, default="")
    root_cause = Column(Text, default="")
    diagnostic_steps = Column(Text, default="")
    verified_resolution = Column(Text, default="")
    evidence_ids = Column(JSON, default=list)
    tags = Column(JSON, default=list)
    source_case_id = Column(String, nullable=True)
    verification_status = Column(String, default="verified")
    created_at = Column(DateTime(timezone=True), default=now)

class EvalRun(Base):
    __tablename__ = "eval_runs"
    id = Column(String, primary_key=True, default=uid)
    scenario_id = Column(String, nullable=False)
    root_cause_correct = Column(Boolean, default=False)
    evidence_grounded = Column(Boolean, default=False)
    tool_selection_ok = Column(Boolean, default=False)
    verification_ok = Column(Boolean, default=False)
    passed = Column(Boolean, default=False)
    duration_ms = Column(Integer, default=0)
    details = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), default=now)

# Tables representing data inside the simulated SaaS application (queried by the SQL tool)
class AppUser(Base):
    __tablename__ = "app_users"
    id = Column(Integer, primary_key=True)
    email = Column(String, unique=True)
    name = Column(String)
    role = Column(String, default="customer")

class AppOrder(Base):
    __tablename__ = "app_orders"
    id = Column(Integer, primary_key=True)
    user_email = Column(String)
    status = Column(String)
    total_cents = Column(Integer)
