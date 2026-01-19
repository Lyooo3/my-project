from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from .. import crud, crud_task, models, schemas, database, engine
from typing import List, Dict, Any
import pandas as pd
from datetime import datetime
import json
import os
from fastapi.responses import FileResponse
import openpyxl

router = APIRouter(prefix="/api/tasks", tags=["tasks"])

def run_analysis_task(task_id: int, db_session_maker):
    # Separate session for background task
    db = db_session_maker()
    try:
        task = crud_task.get_task(db, task_id)
        if not task:
            return
        
        crud_task.update_task_status(db, task_id, models.TaskStatus.RUNNING)
        
        # Load Config
        config_version = db.query(models.TaskConfigVersion).filter(models.TaskConfigVersion.id == task.config_version_id).first()
        if not config_version:
            config = engine.get_default_config()
        else:
            config = config_version.config_json
            
        feature_engine = engine.FeatureEngine(config)
        
        # Load Data
        # Assume batch file is available or query from DB transactions
        # Querying DB transactions is better for "Standardized" data
        # But for performance on 2000 accounts, pandas read_sql might be okay or chunked.
        
        # Method A: Read from transactions table by batch_id
        # This ensures we use cleaned data.
        
        # Get unique accounts in batch
        # This query might be slow if millions rows. 2000 accounts * 1000 txs = 2M rows. 
        # Should be fine for MySQL.
        
        batch_id = task.source_batch_id
        
        # Fetch all transactions for this batch into DF?
        # Or iterate accounts?
        # Let's iterate accounts to avoid memory explosion if huge.
        
        # 1. Get list of accounts
        accounts_query = db.query(models.Transaction.account_no).filter(models.Transaction.batch_id == batch_id).distinct()
        accounts = [r[0] for r in accounts_query.all()]
        
        results = []
        
        for acc in accounts:
            # Get txs for account
            query = db.query(models.Transaction).filter(
                models.Transaction.batch_id == batch_id,
                models.Transaction.account_no == acc
            )
            # Use pandas read_sql is convenient but requires connection string or engine.
            # Using ORM objects to dict list:
            txs = query.all()
            if not txs:
                continue
                
            data = [{
                "id": t.id,
                "trans_time": t.trans_time,
                "amount": t.amount,
                "loan_flag": t.loan_flag,
                "balance": t.balance,
                "opponent_account_no": t.opponent_account_no,
                "summary": t.summary
            } for t in txs]
            
            df = pd.DataFrame(data)
            
            # Analyze
            analysis_result = feature_engine.analyze_account(acc, df)
            
            # Only save if hits found or active? Or save all?
            # User wants to filter. Saving all allows "show all" and filter in UI.
            # But maybe only save if score > 0 or tags not empty to save space?
            # Requirement: "Screen out conform to features". 
            # If no features hit, maybe skip?
            # But "Usage Status" like "Active" is a feature. If not active, it's inactive.
            # Let's save all for now so we can see who is NOT active too (if needed) 
            # OR only save those with at least 1 hit/tag.
            
            if analysis_result['total_score'] > 0 or analysis_result['feature_tags']:
                results.append({
                    "account_no": acc,
                    "analysis": analysis_result
                })
        
        # Save results
        crud_task.save_task_results(db, task_id, results)
        
        # Update status
        task.status = models.TaskStatus.COMPLETED
        task.completed_at = datetime.now()
        db.commit()
        
    except Exception as e:
        print(f"Task failed: {e}")
        crud_task.update_task_status(db, task_id, models.TaskStatus.FAILED)
    finally:
        db.close()

@router.post("/", response_model=Dict)
async def create_analysis_task(
    name: str, 
    batch_id: int, 
    background_tasks: BackgroundTasks,
    db: Session = Depends(database.get_db)
):
    # 1. Get active config
    config_v = crud_task.get_active_config_version(db)
    if not config_v:
        # Create default
        default_cfg = engine.get_default_config()
        config_v = crud_task.create_config_version(db, "v1.0-default", default_cfg)
    
    # 2. Create Task
    task = crud_task.create_task(db, name, batch_id, config_v.id)
    
    # 3. Run in background
    background_tasks.add_task(run_analysis_task, task.id, database.SessionLocal)
    
    return {"id": task.id, "message": "Task created and started."}

@router.get("/", response_model=List[Dict])
async def list_tasks(skip: int = 0, limit: int = 20, db: Session = Depends(database.get_db)):
    tasks = crud_task.get_tasks(db, skip, limit)
    # Simple mapping
    return [{
        "id": t.id,
        "name": t.name,
        "status": t.status,
        "created_at": t.created_at,
        "completed_at": t.completed_at,
        "batch_filename": t.source_batch.filename if t.source_batch else "Unknown"
    } for t in tasks]

@router.get("/{task_id}/results")
async def get_task_results(task_id: int, page: int = 1, page_size: int = 20, db: Session = Depends(database.get_db)):
    # Add filtering params later (tags, score min/max)
    skip = (page - 1) * page_size
    accounts = crud_task.get_task_accounts(db, task_id, skip, page_size)
    total = db.query(models.TaskAccount).filter(models.TaskAccount.task_id == task_id).count()
    
    return {
        "items": accounts,
        "total": total,
        "page": page,
        "page_size": page_size
    }

@router.get("/{task_id}/accounts/{account_no}")
async def get_account_detail(task_id: int, account_no: str, db: Session = Depends(database.get_db)):
    account = crud_task.get_task_account_detail(db, task_id, account_no)
    if not account:
        raise HTTPException(status_code=404, detail="Account not found in task results")
    return account

@router.get("/config/features")
async def get_available_features():
    # Return list of supported features for UI selection
    # Ideally scan Engine class or predefined list
    return engine.get_default_config() # Returns default structure

@router.get("/{task_id}/export")
async def export_results(task_id: int, db: Session = Depends(database.get_db)):
    # Export to Excel
    accounts = db.query(models.TaskAccount).filter(models.TaskAccount.task_id == task_id).all()
    
    data = []
    for acc in accounts:
        # Join tags
        tags = ", ".join(acc.feature_tags) if acc.feature_tags else ""
        data.append({
            "Account No": acc.account_no,
            "Total Score": acc.total_score,
            "Feature Tags": tags,
            "Summary": acc.hit_summary
        })
    
    df = pd.DataFrame(data)
    filename = f"task_{task_id}_export_{datetime.now().strftime('%Y%m%d%H%M%S')}.xlsx"
    filepath = os.path.join("uploads", filename)
    df.to_excel(filepath, index=False)
    
    return FileResponse(filepath, filename=filename)
