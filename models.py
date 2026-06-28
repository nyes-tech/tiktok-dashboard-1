"""
TikTok Trends Dashboard — Data Models (Pydantic)
=================================================
Shared schema used by scraper, API, and frontend.
"""
from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


# ── Meta ──────────────────────────────────────────────────────

class Meta(BaseModel):
    date: str
    region: str
    window_start: str
    window_end: str
    fetched_at: str
    source: str
    schema_version: str = "1.0.0"


# ── KPI ───────────────────────────────────────────────────────

class KPI(BaseModel):
    videos_tracked: int
    total_views: int
    total_likes: int
    total_shares: int
    total_comments: int
    avg_engagement_rate: float
    active_creators: int
    viral_velocity_pct: float
    deltas: Optional[dict] = None


# ── Video ─────────────────────────────────────────────────────

class Video(BaseModel):
    id: str
    title: str
    creator: str
    creator_followers: int
    thumbnail_hue: int
    duration_sec: int
    views: int
    likes: int
    comments: int
    shares: int
    engagement_rate: float
    growth_24h_pct: float
    velocity: float
    primary_hashtag: str
    primary_keyword: str
    sparkline: List[int]
    posted_at: str
    rank: int


# ── Keyword ───────────────────────────────────────────────────

class Keyword(BaseModel):
    rank: int
    term: str
    volume: int
    growth_pct: float
    related_videos: int
    category: str


# ── Hashtag ───────────────────────────────────────────────────

class Hashtag(BaseModel):
    rank: int
    tag: str
    posts: int
    total_views: int
    growth_pct: float
    trend: List[int]


# ── Hourly Activity ───────────────────────────────────────────

class HourlyActivity(BaseModel):
    hour: str
    videos: int
    views: int
    engagement: float


# ── Full Dashboard Data ───────────────────────────────────────

class DashboardData(BaseModel):
    meta: Meta
    kpi: KPI
    videos: List[Video]
    keywords: List[Keyword]
    hashtags: List[Hashtag]
    hourly_activity: List[HourlyActivity]

    class Config:
        json_schema_extra = {
            "example": {
                "meta": {
                    "date": "2026-06-26",
                    "region": "US",
                    "window_start": "2026-06-26T00:00:00-04:00",
                    "window_end": "2026-06-26T23:59:59-04:00",
                    "fetched_at": "2026-06-26T09:22:15-04:00",
                    "source": "tiktok.com/discover",
                    "schema_version": "1.0.0"
                }
            }
        }


# ── API Response Wrappers ─────────────────────────────────────

class TrendsResponse(BaseModel):
    success: bool
    data: Optional[DashboardData] = None
    message: str = ""
    cached: bool = False


class HealthResponse(BaseModel):
    status: str
    scraper_available: bool
    last_scrape: Optional[str] = None
    next_scheduled: Optional[str] = None
    uptime_seconds: float = 0.0
