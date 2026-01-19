from pydantic import BaseModel, Field
from typing import Dict, List, Optional, Any
from datetime import datetime
from decimal import Decimal
import enum

# Define Enums here or use string
class BatchStatus(str, enum.Enum):
    UPLOADED = "UPLOADED"
    VALIDATING = "VALIDATING"
    VALIDATED = "VALIDATED"
    COMMITTING = "COMMITTING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"

class LoanFlag(str, enum.Enum):
    IN = "IN"
    OUT = "OUT"
    
# --- Module 1 ---

class BankTemplateBase(BaseModel):
    name: str
    template_json: Optional[Dict[str, Any]] = None

class BankTemplateCreate(BankTemplateBase):
    pass

class BankTemplate(BankTemplateBase):
    id: int
    created_at: datetime
    
    class Config:
        from_attributes = True
        # Allow extra fields if mapping_rules is used as alias
        populate_by_name = True

class ImportBatchBase(BaseModel):
    filename: str

class ImportBatch(ImportBatchBase):
    id: int
    status: str # Changed to str to match models
    total_rows: int
    success_rows: int
    fail_rows: int
    created_at: datetime
    
    class Config:
        from_attributes = True

class ImportLogBase(BaseModel):
    row_index: int
    status: str
    message: Optional[str] = None
    raw_data: Optional[Dict] = None

class ImportLog(ImportLogBase):
    id: int
    batch_id: int
    
    class Config:
        from_attributes = True

class TransactionBase(BaseModel):
    account_no: str
    account_name: Optional[str] = None
    trans_time: datetime
    amount: float
    balance: Optional[float] = None
    loan_flag: Optional[str] = None
    opponent_account_no: Optional[str] = None
    opponent_name: Optional[str] = None
    summary: Optional[str] = None
    tx_hash: str

class Transaction(TransactionBase):
    id: int
    batch_id: int
    created_at: datetime
    
    class Config:
        from_attributes = True

class TransactionPagination(BaseModel):
    items: List[Transaction]
    total: int
    page: int
    page_size: int
    total_pages: int

class ValidationPreview(BaseModel):
    batch_id: int
    valid_rows: List[Dict] 
    error_logs: List[ImportLogBase]
    duplicate_logs: List[ImportLogBase]
    total_count: int
    valid_count: int
    error_count: int
    duplicate_count: int

class CommitResult(BaseModel):
    batch_id: int
    status: str
    message: str

# --- Module 3: QA & Reports ---

class QASessionCreate(BaseModel):
    task_id: Optional[int] = None
    account_no: Optional[str] = None
    title: str = "New Chat"

class QAMessageBase(BaseModel):
    role: str
    content: str
    meta_info: Optional[Dict] = None

class QAMessage(QAMessageBase):
    id: int
    created_at: datetime
    class Config:
        from_attributes = True

class QASession(BaseModel):
    id: int
    title: Optional[str]
    created_at: datetime
    messages: List[QAMessage] = []
    class Config:
        from_attributes = True

class QARequest(BaseModel):
    session_id: int
    query: str

class ReportCreate(BaseModel):
    task_id: int
    account_no: Optional[str] = None
    title: str

class Report(BaseModel):
    id: int
    title: str
    content_json: Dict
    file_path: Optional[str]
    created_at: datetime
    class Config:
        from_attributes = True
