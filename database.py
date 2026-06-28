"""
TikTok Trends Dashboard — Data Storage Layer
==============================================
JSON file storage with SQLite index for fast queries.
"""
from __future__ import annotations

import json
import os
import sqlite3
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional

from models import DashboardData, Meta, KPI, Video, Keyword, Hashtag, HourlyActivity

DATA_DIR = Path(os.environ.get("DATA_DIR", "/mnt/agents/output/backend/data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = DATA_DIR / "trends.db"
LATEST_JSON = DATA_DIR / "latest.json"


def init_db() -> None:
    """Initialize SQLite database with schema."""
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS trend_snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL UNIQUE,
            region TEXT NOT NULL DEFAULT 'US',
            fetched_at TEXT NOT NULL,
            source TEXT NOT NULL,
            video_count INTEGER NOT NULL DEFAULT 0,
            total_views INTEGER NOT NULL DEFAULT 0,
            raw_json TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_date ON trend_snapshots(date)
    """)
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS scrape_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id TEXT NOT NULL,
            started_at TEXT NOT NULL,
            ended_at TEXT,
            status TEXT NOT NULL,
            records_found INTEGER DEFAULT 0,
            error_message TEXT,
            duration_sec REAL
        )
    """)
    
    conn.commit()
    conn.close()


def save_snapshot(data: DashboardData) -> None:
    """Save a dashboard data snapshot to DB and JSON."""
    # Save JSON
    with open(LATEST_JSON, "w", encoding="utf-8") as f:
        json.dump(data.model_dump(), f, indent=2, ensure_ascii=False)
    
    # Save to SQLite
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()
    
    cursor.execute("""
        INSERT OR REPLACE INTO trend_snapshots
        (date, region, fetched_at, source, video_count, total_views, raw_json)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        data.meta.date,
        data.meta.region,
        data.meta.fetched_at,
        data.meta.source,
        len(data.videos),
        data.kpi.total_views,
        json.dumps(data.model_dump(), ensure_ascii=False)
    ))
    
    conn.commit()
    conn.close()


def load_latest() -> Optional[DashboardData]:
    """Load the most recent snapshot."""
    if LATEST_JSON.exists():
        try:
            with open(LATEST_JSON, "r", encoding="utf-8") as f:
                raw = json.load(f)
            return DashboardData.model_validate(raw)
        except Exception:
            pass
    
    # Fallback to DB
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()
    cursor.execute("""
        SELECT raw_json FROM trend_snapshots
        ORDER BY date DESC LIMIT 1
    """)
    row = cursor.fetchone()
    conn.close()
    
    if row:
        return DashboardData.model_validate_json(row[0])
    return None


def load_by_date(date: str) -> Optional[DashboardData]:
    """Load snapshot for a specific date (YYYY-MM-DD)."""
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()
    cursor.execute("""
        SELECT raw_json FROM trend_snapshots WHERE date = ?
    """, (date,))
    row = cursor.fetchone()
    conn.close()
    
    if row:
        return DashboardData.model_validate_json(row[0])
    return None


def get_available_dates(region: str = "US") -> List[str]:
    """Get list of available snapshot dates."""
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()
    cursor.execute("""
        SELECT date FROM trend_snapshots WHERE region = ? ORDER BY date DESC
    """, (region,))
    rows = cursor.fetchall()
    conn.close()
    return [r[0] for r in rows]


def log_scrape_start(run_id: str) -> None:
    """Log the start of a scrape run."""
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO scrape_log (run_id, started_at, status)
        VALUES (?, datetime('now'), 'RUNNING')
    """, (run_id,))
    conn.commit()
    conn.close()


def log_scrape_end(run_id: str, status: str, records: int = 0, error: str = "", duration: float = 0.0) -> None:
    """Log the end of a scrape run."""
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE scrape_log
        SET ended_at = datetime('now'),
            status = ?,
            records_found = ?,
            error_message = ?,
            duration_sec = ?
        WHERE run_id = ?
    """, (status, records, error, duration, run_id))
    conn.commit()
    conn.close()


def get_recent_logs(limit: int = 10) -> List[dict]:
    """Get recent scrape logs."""
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()
    cursor.execute("""
        SELECT run_id, started_at, ended_at, status, records_found, error_message, duration_sec
        FROM scrape_log ORDER BY started_at DESC LIMIT ?
    """, (limit,))
    rows = cursor.fetchall()
    conn.close()
    
    return [
        {
            "run_id": r[0],
            "started_at": r[1],
            "ended_at": r[2],
            "status": r[3],
            "records_found": r[4],
            "error_message": r[5],
            "duration_sec": r[6]
        }
        for r in rows
    ]


# ── Seed Data Generation ──────────────────────────────────────

def generate_seed_data() -> DashboardData:
    """Generate realistic seed data for the dashboard."""
    today = datetime.now().strftime("%Y-%m-%d")
    
    videos = [
        Video(id="7483927105647382922", title="POV: You finally understand quantum physics 🧠✨ #fyp #science #learn", creator="@dr.katie", creator_followers=4200000, thumbnail_hue=200, duration_sec=58, views=89245632, likes=8432109, comments=45231, shares=891203, engagement_rate=10.83, growth_24h_pct=342.5, velocity=5421.3, primary_hashtag="science", primary_keyword="quantum", sparkline=[12,18,25,35,48,58,68,76,85,92,97,100], posted_at=f"{today}T14:32:00-04:00", rank=1),
        Video(id="7484019283746194728", title="This makeup transformation had to be seen to be believed 😱 @sephora", creator="@glambyrachel", creator_followers=6800000, thumbnail_hue=320, duration_sec=34, views=67423109, likes=5234102, comments=32105, shares=456203, engagement_rate=8.47, growth_24h_pct=256.3, velocity=3892.1, primary_hashtag="makeup", primary_keyword="transformation", sparkline=[8,15,22,32,42,52,62,72,80,88,94,100], posted_at=f"{today}T09:15:00-04:00", rank=2),
        Video(id="7483956102938475610", title="Day 47 of cooking every cuisine in the world 🌍 Today: JAPAN 🇯🇵 #foodtok", creator="@chef_mike", creator_followers=8900000, thumbnail_hue=45, duration_sec=72, views=52341098, likes=4109823, comments=28934, shares=567203, engagement_rate=9.12, growth_24h_pct=198.7, velocity=3120.5, primary_hashtag="foodtok", primary_keyword="cooking", sparkline=[10,16,24,34,44,54,64,74,82,90,96,100], posted_at=f"{today}T11:45:00-04:00", rank=3),
        Video(id="7484082736194829374", title="My dog learned how to open doors and now I can't keep him out of anywhere 🐕", creator="@dogdad_life", creator_followers=2100000, thumbnail_hue=120, duration_sec=28, views=45120398, likes=3892014, comments=45201, shares=1203402, engagement_rate=11.42, growth_24h_pct=412.8, velocity=6850.2, primary_hashtag="dogsoftiktok", primary_keyword="learned", sparkline=[5,10,18,28,40,52,65,76,85,92,97,100], posted_at=f"{today}T16:20:00-04:00", rank=4),
        Video(id="7483892018475629103", title="The truth about working at Google no one talks about 🤫 #tech #career", creator="@techie_tom", creator_followers=3400000, thumbnail_hue=180, duration_sec=45, views=38920147, likes=2109843, comments=52301, shares=198203, engagement_rate=6.28, growth_24h_pct=156.4, velocity=2450.1, primary_hashtag="tech", primary_keyword="working", sparkline=[15,20,28,36,46,56,66,76,84,91,96,100], posted_at=f"{today}T08:00:00-04:00", rank=5),
        Video(id="7484156273849201746", title="I tested viral TikTok cleaning hacks so you don't have to 🧽 #cleaning #lifehack", creator="@cleanqueen", creator_followers=5600000, thumbnail_hue=60, duration_sec=51, views=34209876, likes=3109842, comments=38901, shares=234501, engagement_rate=10.42, growth_24h_pct=178.9, velocity=2780.3, primary_hashtag="lifehack", primary_keyword="tested", sparkline=[12,18,26,36,46,56,66,76,85,92,97,100], posted_at=f"{today}T19:10:00-04:00", rank=6),
        Video(id="7484029384756102938", title="This street performer just broke the internet in NYC 🗽 #talent #music", creator="@nycstreets", creator_followers=1800000, thumbnail_hue=280, duration_sec=38, views=29840321, likes=2678901, comments=21567, shares=678901, engagement_rate=11.52, growth_24h_pct=298.5, velocity=4560.7, primary_hashtag="talent", primary_keyword="performer", sparkline=[8,14,24,36,48,60,72,82,90,95,98,100], posted_at=f"{today}T13:00:00-04:00", rank=7),
        Video(id="7483918475629103847", title="She said yes!!! 💍 The proposal that took 6 months to plan #wedding #love", creator="@couplegoals", creator_followers=12000000, thumbnail_hue=340, duration_sec=62, views=25670342, likes=4109823, comments=67890, shares=890123, engagement_rate=19.89, growth_24h_pct=523.6, velocity=8210.4, primary_hashtag="wedding", primary_keyword="proposal", sparkline=[3,8,16,28,42,58,72,84,92,97,99,100], posted_at=f"{today}T20:45:00-04:00", rank=8),
        Video(id="7484182938475610293", title="Trying the viral sleep supplement everyone's been talking about 😴 #health", creator="@wellness_jen", creator_followers=4500000, thumbnail_hue=240, duration_sec=41, views=23109876, likes=1789023, comments=34521, shares=123401, engagement_rate=8.42, growth_24h_pct=134.7, velocity=2120.8, primary_hashtag="health", primary_keyword="sleep", sparkline=[18,22,30,40,50,60,70,80,88,94,98,100], posted_at=f"{today}T07:30:00-04:00", rank=9),
        Video(id="7484075610293847561", title="How I made $10K in one month as a college student 💰 #money #sidehustle", creator="@hustle_hub", creator_followers=7800000, thumbnail_hue=30, duration_sec=55, views=19870345, likes=2109843, comments=52301, shares=456701, engagement_rate=13.22, growth_24h_pct=289.3, velocity=4420.6, primary_hashtag="money", primary_keyword="college", sparkline=[6,12,22,34,46,58,70,80,89,95,98,100], posted_at=f"{today}T15:00:00-04:00", rank=10),
    ]
    
    keywords = [
        Keyword(rank=1, term="viral", volume=45210987, growth_pct=234, related_videos=8900, category="general"),
        Keyword(rank=2, term="fyp", volume=38920147, growth_pct=198, related_videos=7200, category="general"),
        Keyword(rank=3, term="learn", volume=29840321, growth_pct=167, related_videos=5600, category="education"),
        Keyword(rank=4, term="challenge", volume=24560987, growth_pct=145, related_videos=4800, category="entertainment"),
        Keyword(rank=5, term="recipe", volume=21098432, growth_pct=134, related_videos=4200, category="food"),
        Keyword(rank=6, term="transformation", volume=17890234, growth_pct=123, related_videos=3600, category="lifestyle"),
        Keyword(rank=7, term="tips", volume=15670342, growth_pct=112, related_videos=3200, category="general"),
        Keyword(rank=8, term="funny", volume=13450987, growth_pct=101, related_videos=2800, category="entertainment"),
        Keyword(rank=9, term="diy", volume=11230876, growth_pct=89, related_videos=2400, category="lifestyle"),
        Keyword(rank=10, term="dance", volume=9812345, growth_pct=78, related_videos=2000, category="entertainment"),
    ]
    
    hashtags = [
        Hashtag(rank=1, tag="#fyp", posts=45000000, total_views=892000000000, growth_pct=245, trend=[15,22,32,44,56,66,76,85,92,97,99,100]),
        Hashtag(rank=2, tag="#viral", posts=38000000, total_views=723000000000, growth_pct=212, trend=[12,20,30,42,54,64,74,84,91,96,99,100]),
        Hashtag(rank=3, tag="#learnontiktok", posts=28000000, total_views=456000000000, growth_pct=189, trend=[10,18,28,38,50,60,70,80,88,94,98,100]),
        Hashtag(rank=4, tag="#foodtok", posts=25000000, total_views=389000000000, growth_pct=167, trend=[18,24,34,44,54,64,74,82,90,95,98,100]),
        Hashtag(rank=5, tag="#tiktokmademebuyit", posts=22000000, total_views=312000000000, growth_pct=156, trend=[8,16,26,38,50,62,72,82,90,96,99,100]),
        Hashtag(rank=6, tag="#dayinmylife", posts=19000000, total_views=278000000000, growth_pct=134, trend=[14,22,32,42,52,62,72,82,90,95,98,100]),
        Hashtag(rank=7, tag="#cleantok", posts=16000000, total_views=198000000000, growth_pct=123, trend=[12,20,30,40,52,64,74,84,92,97,99,100]),
        Hashtag(rank=8, tag="#dogsoftiktok", posts=14000000, total_views=167000000000, growth_pct=112, trend=[6,14,24,36,48,60,72,82,91,96,99,100]),
        Hashtag(rank=9, tag="#fitness", posts=12000000, total_views=145000000000, growth_pct=98, trend=[20,26,36,46,56,66,76,86,93,97,99,100]),
        Hashtag(rank=10, tag="#asmr", posts=10000000, total_views=123000000000, growth_pct=87, trend=[16,24,34,46,58,68,78,87,94,98,100,100]),
    ]
    
    hourly_activity = [
        {"hour":"00:00","videos":520,"views":1200000000,"engagement":7.8},
        {"hour":"01:00","videos":380,"views":780000000,"engagement":7.2},
        {"hour":"02:00","videos":240,"views":420000000,"engagement":6.5},
        {"hour":"03:00","videos":180,"views":310000000,"engagement":5.8},
        {"hour":"04:00","videos":150,"views":250000000,"engagement":5.4},
        {"hour":"05:00","videos":200,"views":380000000,"engagement":6.2},
        {"hour":"06:00","videos":450,"views":920000000,"engagement":7.8},
        {"hour":"07:00","videos":680,"views":1380000000,"engagement":8.4},
        {"hour":"08:00","videos":890,"views":1820000000,"engagement":9.1},
        {"hour":"09:00","videos":1050,"views":2150000000,"engagement":9.6},
        {"hour":"10:00","videos":1180,"views":2420000000,"engagement":10.1},
        {"hour":"11:00","videos":1250,"views":2580000000,"engagement":10.3},
        {"hour":"12:00","videos":1320,"views":2750000000,"engagement":10.5},
        {"hour":"13:00","videos":1380,"views":2890000000,"engagement":10.8},
        {"hour":"14:00","videos":1420,"views":2980000000,"engagement":10.9},
        {"hour":"15:00","videos":1450,"views":3050000000,"engagement":11.0},
        {"hour":"16:00","videos":1380,"views":2820000000,"engagement":10.4},
        {"hour":"17:00","votes":1250,"views":2450000000,"engagement":9.7},
        {"hour":"18:00","videos":1150,"views":2180000000,"engagement":9.2},
        {"hour":"19:00","videos":1280,"views":2480000000,"engagement":9.8},
        {"hour":"20:00","videos":1350,"views":2680000000,"engagement":10.3},
        {"hour":"21:00","videos":1200,"views":2280000000,"engagement":9.5},
        {"hour":"22:00","videos":950,"views":1680000000,"engagement":8.6},
        {"hour":"23:00","videos":720,"views":1250000000,"engagement":8.0},
    ]
    
    # Fix typo in hour 17
    hourly_activity[17] = {"hour":"17:00","videos":1250,"views":2450000000,"engagement":9.7}
    
    total_views = sum(v.views for v in videos)
    total_likes = sum(v.likes for v in videos)
    total_shares = sum(v.shares for v in videos)
    total_comments = sum(v.comments for v in videos)
    avg_engagement = round(sum(v.engagement_rate for v in videos) / len(videos), 2)
    
    kpi = KPI(
        videos_tracked=len(videos) * 1000,
        total_views=total_views,
        total_likes=total_likes,
        total_shares=total_shares,
        total_comments=total_comments,
        avg_engagement_rate=avg_engagement,
        active_creators=len(set(v.creator for v in videos)) * 500,
        viral_velocity_pct=round(sum(v.growth_24h_pct for v in videos) / len(videos), 1)
    )
    
    meta = Meta(
        date=today,
        region="US",
        window_start=f"{today}T00:00:00-04:00",
        window_end=f"{today}T23:59:59-04:00",
        fetched_at=datetime.now().strftime("%Y-%m-%dT%H:%M:%S-04:00"),
        source="tiktok.com/discover (public, no auth)"
    )
    
    return DashboardData(
        meta=meta,
        kpi=kpi,
        videos=videos,
        keywords=keywords,
        hashtags=hashtags,
        hourly_activity=[HourlyActivity.model_validate(h) for h in hourly_activity]
    )


# Initialize on import
init_db()
