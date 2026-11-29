"""Scheduled jobs — APScheduler.

Daily (EGX close, ~15:30 Africa/Cairo): refresh prices + regenerate
opportunities. Weekly (Sunday 06:00): retrain all models walk-forward
and update the model registry. Jobs call the same functions as
run_pipeline.py so scheduled and manual runs can never drift apart.
"""
from __future__ import annotations

import logging

from apscheduler.schedulers.background import BackgroundScheduler

log = logging.getLogger("egx.scheduler")


def daily_refresh() -> None:
    from run_pipeline import refresh_data_and_signals
    log.info("daily refresh starting")
    refresh_data_and_signals()
    log.info("daily refresh done")


def weekly_retrain() -> None:
    from run_pipeline import retrain_models
    log.info("weekly retrain starting")
    retrain_models()
    log.info("weekly retrain done")


def start_scheduler() -> BackgroundScheduler:
    sched = BackgroundScheduler(timezone="Africa/Cairo")
    sched.add_job(daily_refresh, "cron", hour=16, minute=0, id="daily_refresh")
    sched.add_job(weekly_retrain, "cron", day_of_week="sun", hour=6, minute=0, id="weekly_retrain")
    sched.start()
    return sched
