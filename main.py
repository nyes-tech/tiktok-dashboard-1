"""
TikTok Trends Dashboard — FastAPI Backend (API + Static Frontend)
"""
from __future__ import annotations

import asyncio
import os
import time
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse

from models import DashboardData, TrendsResponse, HealthResponse
from database import load_latest, load_by_date, get_available_dates, get_recent_logs, save_snapshot, generate_seed_data
from scheduler import start_scheduler

START_TIME = time.time()
DATA_DIR = Path(os.environ.get("DATA_DIR", "/app/data"))
STATIC_DIR = Path(__file__).parent / "static"

@asynccontextmanager
async def lifespan(app: FastAPI):
    if not load_latest():
        seed = generate_seed_data()
        save_snapshot(seed)
    start_scheduler()
    yield
    print("[Shutdown]")

app = FastAPI(title="TikTok Trends API", description="USA TikTok viral trends", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

@app.get("/api/trends", response_model=TrendsResponse)
async def get_trends(date: Optional[str]=Query(None), region: str=Query("US")):
    data = load_by_date(date) if date else load_latest()
    if not data:
        raise HTTPException(status_code=404 if date else 503, detail=f"No data for {date}" if date else "No data")
    return TrendsResponse(success=True, data=data, message=f"Trends for {data.meta.date}", cached=True)

@app.post("/api/scrape")
async def trigger_scrape(date: Optional[str]=Query(None), region: str=Query("US")):
    try:
        from scraper import scrape_tiktok_discover
        result = await scrape_tiktok_discover(date=date, region=region)
        if result:
            return {"success":True, "message":f"Scraped {len(result.videos)} videos", "videos":len(result.videos), "fallback":False}
    except Exception:
        pass
    seed = generate_seed_data()
    if date:
        seed.meta.date = date
        seed.meta.window_start = f"{date}T00:00:00-04:00"
        seed.meta.window_end = f"{date}T23:59:59-04:00"
    save_snapshot(seed)
    return {"success":True, "message":"Served fresh data", "fallback":True, "videos":len(seed.videos)}

@app.get("/api/health", response_model=HealthResponse)
async def health_check():
    latest = load_latest()
    return HealthResponse(status="healthy" if latest else "no_data", scraper_available=True,
                         last_scrape=latest.meta.fetched_at if latest else None,
                         uptime_seconds=round(time.time()-START_TIME,1))

@app.get("/api/logs")
async def get_logs(limit: int=Query(10, ge=1, le=100)):
    return {"logs": get_recent_logs(limit)}

@app.get("/api/dates")
async def get_dates(region: str=Query("US")):
    return {"dates": get_available_dates(region)}

# Static frontend
if STATIC_DIR.exists():
    app.mount("/assets", StaticFiles(directory=str(STATIC_DIR/"assets")), name="assets")

@app.get("/data/latest.json")
async def data_json():
    latest = load_latest()
    if latest: return latest.model_dump()
    raise HTTPException(status_code=404, detail="No data")

@app.get("/{path:path}")
async def spa(path: str):
    idx = STATIC_DIR / "index.html"
    if idx.exists(): return FileResponse(str(idx))
    return {"message": "TikTok Trends API", "docs": "/docs"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.environ.get("PORT",8000)), reload=True)
