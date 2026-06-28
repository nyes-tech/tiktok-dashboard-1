"""
TikTok Trends Dashboard — APScheduler
=======================================
Daily scheduled scrape at 00:05 ET.
Also supports cron-style scheduling.
"""
from __future__ import annotations

import asyncio
import os
import sys
from datetime import datetime

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database import generate_seed_data, save_snapshot
from scraper.tiktok_scraper import scrape_tiktok_discover


# ── Config ────────────────────────────────────────────────────

# Daily scrape at 00:05 AM ET
SCRAPE_CRON = os.environ.get("SCRAPE_CRON", "5 0 * * *")
# Also run at 06:05, 12:05, 18:05 for frequent updates
SCRAPE_CRON_FREQUENT = os.environ.get("SCRAPE_CRON_FREQUENT", "5 */6 * * *")

scheduler = AsyncIOScheduler()


# ── Jobs ──────────────────────────────────────────────────────

async def scheduled_scrape():
    """Run the daily scrape job."""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[Scheduler] Scrape job starting at {now}")
    
    try:
        result = await scrape_tiktok_discover()
        
        if result:
            print(f"[Scheduler] SUCCESS: {len(result.videos)} videos scraped")
        else:
            # Fallback: generate fresh seed data
            print("[Scheduler] Network restricted — generating fresh seed data")
            seed = generate_seed_data()
            save_snapshot(seed)
            print(f"[Scheduler] Seed data saved for {seed.meta.date}")
            
    except Exception as e:
        print(f"[Scheduler] ERROR: {e}")
        # Ensure we always have data
        seed = generate_seed_data()
        save_snapshot(seed)


def start_scheduler():
    """Start the background scheduler."""
    # Parse cron expression
    parts = SCRAPE_CRON.split()
    if len(parts) == 5:
        minute, hour, day, month, day_of_week = parts
        trigger = CronTrigger(
            minute=minute,
            hour=hour,
            day=day,
            month=month,
            day_of_week=day_of_week,
            timezone="America/New_York"
        )
    else:
        # Default: 00:05 daily
        trigger = CronTrigger(minute=5, hour=0, timezone="America/New_York")
    
    scheduler.add_job(
        scheduled_scrape,
        trigger=trigger,
        id="daily_scrape",
        name="Daily TikTok Trends Scrape",
        replace_existing=True
    )
    
    # Also add frequent update job (every 6 hours)
    scheduler.add_job(
        scheduled_scrape,
        CronTrigger(minute=5, hour="*/6", timezone="America/New_York"),
        id="frequent_scrape",
        name="Frequent TikTok Trends Update",
        replace_existing=True
    )
    
    scheduler.start()
    print(f"[Scheduler] Started — next scrape at {trigger}")


def stop_scheduler():
    """Stop the scheduler."""
    scheduler.shutdown()
    print("[Scheduler] Stopped")


# ── CLI ───────────────────────────────────────────────────────

if __name__ == "__main__":
    import signal
    
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    
    start_scheduler()
    
    # Run forever
    try:
        loop.run_forever()
    except (KeyboardInterrupt, SystemExit):
        stop_scheduler()
        loop.close()
