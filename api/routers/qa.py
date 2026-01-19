from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from .. import models, schemas, database
from ..agent import AnalysisAgent
from typing import List

router = APIRouter(prefix="/api/qa", tags=["qa"])

# Instantiate Agent once or per request? 
# Agent initialization might be heavy (DB connection). 
# Better to instantiate once or lazy load.
# For now, we instantiate per request or globally. 
# Let's try global lazy load or just instantiate in endpoint (might be slow due to LLM client init).
# We'll stick to instantiation in endpoint for safety unless performance issue.

@router.post("/session", response_model=schemas.QASession)
async def create_session(session_in: schemas.QASessionCreate, db: Session = Depends(database.get_db)):
    db_session = models.QASession(
        task_id=session_in.task_id,
        account_no=session_in.account_no,
        title=session_in.title
    )
    db.add(db_session)
    db.commit()
    db.refresh(db_session)
    return db_session

@router.get("/session/{session_id}", response_model=schemas.QASession)
async def get_session(session_id: int, db: Session = Depends(database.get_db)):
    session = db.query(models.QASession).filter(models.QASession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return session

@router.post("/ask", response_model=schemas.QAMessage)
async def ask_question(request: schemas.QARequest, db: Session = Depends(database.get_db)):
    session = db.query(models.QASession).filter(models.QASession.id == request.session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    # 1. Save User Message
    user_msg = models.QAMessage(
        session_id=session.id,
        role="user",
        content=request.query
    )
    db.add(user_msg)
    db.commit()
    
    # 2. Call Agent
    try:
        agent = AnalysisAgent()
        # Context: Account No or Task?
        context = ""
        if session.account_no:
            context += f"Focus on account number: {session.account_no}. "
        if session.task_id:
            context += f"In analysis task ID: {session.task_id}. "
            
        result = agent.ask(request.query, context=context)
        
        # 3. Save AI Message
        ai_msg = models.QAMessage(
            session_id=session.id,
            role="ai",
            content=result["answer"],
            meta_info={"steps": result["steps"], "status": result["status"]}
        )
        db.add(ai_msg)
        
        # 4. Log Audit
        audit = models.AuditLog(
            action="QA_ASK",
            target_type="SESSION",
            target_id=str(session.id),
            details={"query": request.query, "success": True}
        )
        db.add(audit)
        
        db.commit()
        db.refresh(ai_msg)
        return ai_msg
        
    except Exception as e:
        # Log failure
        audit = models.AuditLog(
            action="QA_ASK",
            target_type="SESSION",
            target_id=str(session.id),
            details={"query": request.query, "success": False, "error": str(e)}
        )
        db.add(audit)
        db.commit()
        raise HTTPException(status_code=500, detail=str(e))
