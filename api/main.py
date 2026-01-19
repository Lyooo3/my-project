from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .routers import import_flow, analysis_task, qa, reports, audit, data_center
from .database import engine, Base

# Create tables if not exist (handled by alembic, but good for dev)
# Base.metadata.create_all(bind=engine)

app = FastAPI(title="流水研判智能平台 API", version="1.0.0")

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # Allow all for dev
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(import_flow.router)
app.include_router(data_center.router)
app.include_router(analysis_task.router)
app.include_router(qa.router)
app.include_router(reports.router)
app.include_router(audit.router)

@app.get("/")
def read_root():
    return {"message": "Welcome to Fund Analysis Platform API"}
