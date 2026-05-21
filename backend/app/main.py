from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.database import engine, Base
from app.routers import vehicles, obd, dashboard, ai_analysis
import app.models.models  # ensure models are registered

app = FastAPI(title="OBD Insurance Tracker API", version="1.0.0")

# ─── CORS (allow Angular dev server) ───────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Create tables ─────────────────────────────────────────
Base.metadata.create_all(bind=engine)

# ─── Routers ───────────────────────────────────────────────
PREFIX = "/api/v1"
app.include_router(vehicles.router, prefix=PREFIX)
app.include_router(obd.router,      prefix=PREFIX)
app.include_router(dashboard.router, prefix=PREFIX)
app.include_router(ai_analysis.router, prefix=PREFIX)


@app.get("/")
def root():
    return {"message": "OBD Insurance Tracker API", "docs": "/docs"}
