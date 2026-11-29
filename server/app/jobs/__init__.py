"""Scheduled jobs (W5-3): season close, partitions and retention, run by one Celery worker with
beat (``app.jobs.worker``). The work itself is in plain functions that tests call directly."""
