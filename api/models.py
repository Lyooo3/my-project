from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean, ForeignKey, Text, JSON, func, Enum as SQLEnum
from sqlalchemy.orm import relationship, declarative_base
import enum

Base = declarative_base()

# --- Module 1: Import & Standardization ---

class BankTemplate(Base):
    __tablename__ = "bank_templates"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, index=True)
    template_json = Column(JSON, nullable=False) # Mapping rules
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class ImportBatch(Base):
    __tablename__ = "import_batches"
    
    id = Column(Integer, primary_key=True, index=True)
    batch_name = Column(String(200), index=True) # or filename
    filename = Column(String(255), nullable=True)
    template_id = Column(Integer, ForeignKey("bank_templates.id"), nullable=True)
    status = Column(String(50), default="PENDING")
    total_rows = Column(Integer, default=0)
    success_rows = Column(Integer, default=0)
    fail_rows = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    transactions = relationship("Transaction", back_populates="batch", cascade="all, delete-orphan")
    logs = relationship("ImportLog", back_populates="batch", cascade="all, delete-orphan")
    analysis_tasks = relationship("AnalysisTask", back_populates="source_batch")

class ImportLog(Base):
    __tablename__ = "import_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    batch_id = Column(Integer, ForeignKey("import_batches.id"), nullable=False)
    
    row_index = Column(Integer, nullable=True)
    status = Column(String(50)) # ERROR, DUPLICATE
    message = Column(Text, nullable=True)
    raw_data = Column(JSON, nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    batch = relationship("ImportBatch", back_populates="logs")

class Transaction(Base):
    __tablename__ = "transactions"
    
    id = Column(Integer, primary_key=True, index=True)
    batch_id = Column(Integer, ForeignKey("import_batches.id"), nullable=False)
    
    account_no = Column(String(100), index=True)
    account_name = Column(String(100), nullable=True)
    trans_time = Column(DateTime, index=True)
    amount = Column(Float, nullable=False)
    loan_flag = Column(String(10)) # IN/OUT or 借/贷. Using loan_flag as seen in router
    balance = Column(Float, nullable=True)
    opponent_account_no = Column(String(100), index=True)
    opponent_name = Column(String(100), nullable=True)
    summary = Column(Text, nullable=True)
    tx_hash = Column(String(64), unique=True, index=True) # sha256
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    batch = relationship("ImportBatch", back_populates="transactions")

# --- Module 2: Analysis Tasks ---

class TaskStatus(str, enum.Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"

class TaskConfigVersion(Base):
    __tablename__ = "task_config_versions"
    
    id = Column(Integer, primary_key=True, index=True)
    version_name = Column(String(100), unique=True)
    config_json = Column(JSON, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class AnalysisTask(Base):
    __tablename__ = "analysis_tasks"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), index=True)
    source_batch_id = Column(Integer, ForeignKey("import_batches.id"), nullable=False)
    config_version_id = Column(Integer, ForeignKey("task_config_versions.id"), nullable=True)
    
    status = Column(SQLEnum(TaskStatus), default=TaskStatus.PENDING)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    completed_at = Column(DateTime(timezone=True), nullable=True)
    
    source_batch = relationship("ImportBatch", back_populates="analysis_tasks")
    accounts = relationship("TaskAccount", back_populates="task", cascade="all, delete-orphan")

class TaskAccount(Base):
    __tablename__ = "task_accounts"
    
    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(Integer, ForeignKey("analysis_tasks.id"), nullable=False)
    account_no = Column(String(100), index=True)
    
    total_score = Column(Float, default=0.0)
    feature_tags = Column(JSON, nullable=True) # List of strings
    hit_summary = Column(Text, nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    task = relationship("AnalysisTask", back_populates="accounts")
    hits = relationship("FeatureHit", back_populates="task_account", cascade="all, delete-orphan")

class FeatureHit(Base):
    __tablename__ = "feature_hits"
    
    id = Column(Integer, primary_key=True, index=True)
    task_account_id = Column(Integer, ForeignKey("task_accounts.id"), nullable=False)
    
    feature_code = Column(String(50))
    feature_name = Column(String(100))
    severity = Column(String(20)) # HIGH, MEDIUM, LOW
    hit_reason = Column(Text)
    evidence_tx_ids = Column(JSON, nullable=True) # List of transaction IDs
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    task_account = relationship("TaskAccount", back_populates="hits")

# --- Module 3: QA & Reports ---

class QASession(Base):
    __tablename__ = "qa_sessions"

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(Integer, ForeignKey("analysis_tasks.id"), nullable=True)
    account_no = Column(String(100), nullable=True) 
    
    title = Column(String(200), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    messages = relationship("QAMessage", back_populates="session", cascade="all, delete-orphan")

class QAMessage(Base):
    __tablename__ = "qa_messages"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("qa_sessions.id"), nullable=False)
    role = Column(String(20), nullable=False) # user, ai, system
    content = Column(Text, nullable=False)
    
    meta_info = Column(JSON, nullable=True) 
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    session = relationship("QASession", back_populates="messages")

class Report(Base):
    __tablename__ = "reports"

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(Integer, ForeignKey("analysis_tasks.id"), nullable=False)
    account_no = Column(String(100), nullable=True)
    
    title = Column(String(200), nullable=False)
    content_json = Column(JSON, nullable=False) 
    file_path = Column(String(255), nullable=True) 
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    action = Column(String(50), nullable=False) 
    target_type = Column(String(50), nullable=True) 
    target_id = Column(String(100), nullable=True)
    user_id = Column(String(50), default="admin") 
    details = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
