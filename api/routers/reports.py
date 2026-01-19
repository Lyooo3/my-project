from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from .. import models, schemas, database
from ..agent import AnalysisAgent
import json
import os
from datetime import datetime

from typing import List

router = APIRouter(prefix="/api/reports", tags=["reports"])

@router.get("/", response_model=List[schemas.Report])
async def list_reports(skip: int = 0, limit: int = 20, db: Session = Depends(database.get_db)):
    return db.query(models.Report).order_by(models.Report.created_at.desc()).offset(skip).limit(limit).all()

@router.post("/generate", response_model=schemas.Report)
async def generate_report(req: schemas.ReportCreate, db: Session = Depends(database.get_db)):
    # 1. Create Report Entry
    report = models.Report(
        task_id=req.task_id,
        account_no=req.account_no,
        title=req.title,
        content_json={} 
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    
    # 2. Run Generation (Sync for now, can be async background)
    try:
        agent = AnalysisAgent()
        content = agent.generate_report_content(req.task_id, req.account_no)
        
        report.content_json = content
        
        # 3. Save to file (Markdown)
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        filename = f"report_{report.id}_{timestamp}.md"
        filepath = os.path.join("uploads", filename) # Ensure uploads dir exists
        
        os.makedirs("uploads", exist_ok=True)
        
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(f"# {report.title}\n\n")
            f.write(f"**Task ID:** {report.task_id}\n")
            if report.account_no:
                f.write(f"**Account:** {report.account_no}\n")
            f.write("\n---\n")
            
            f.write("## 1. Overview\n")
            f.write(f"{content.get('overview', '')}\n\n")
            
            f.write("## 2. Top Opponents\n")
            f.write(f"{content.get('top_opponents', '')}\n\n")
            
            f.write("## 3. Feature Hits\n")
            f.write(f"{content.get('features', '')}\n\n")
            
            f.write("## 4. Conclusion\n")
            f.write(f"{content.get('conclusion', '')}\n\n")
            
        report.file_path = filepath
        db.commit()
        
        # Log Audit
        db.add(models.AuditLog(
            action="REPORT_GENERATE",
            target_type="REPORT",
            target_id=str(report.id),
            details={"success": True}
        ))
        db.commit()
        db.refresh(report)
        return report
        
    except Exception as e:
        db.add(models.AuditLog(
            action="REPORT_GENERATE",
            target_type="REPORT",
            target_id=str(report.id),
            details={"success": False, "error": str(e)}
        ))
        db.commit()
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/{report_id}", response_model=schemas.Report)
async def get_report(report_id: int, db: Session = Depends(database.get_db)):
    report = db.query(models.Report).filter(models.Report.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    return report

@router.get("/{report_id}/download")
async def download_report(report_id: int, db: Session = Depends(database.get_db)):
    report = db.query(models.Report).filter(models.Report.id == report_id).first()
    if not report or not report.file_path or not os.path.exists(report.file_path):
        raise HTTPException(status_code=404, detail="Report file not found")
        
    return FileResponse(report.file_path, filename=os.path.basename(report.file_path))
