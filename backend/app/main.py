from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from app.database.connection import init_db
from app.api.routes import router

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Initialize DB tables and seed records
    init_db()
    from app.database.connection import SessionLocal
    from app.api.routes import ensure_seed_user
    db = SessionLocal()
    try:
        ensure_seed_user(db)
    finally:
        db.close()
    yield
    # Shutdown logic if any

app = FastAPI(
    title="AI Resume Builder & Job Application Tracker",
    description="High-precision ATS resume builder, local Ollama engine, and application tracking system.",
    version="2.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_origin_regex=r"^http://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)

@app.get("/health")
def health_check():
    return {"status": "ok", "app": "AI Resume Builder & Tracker"}
