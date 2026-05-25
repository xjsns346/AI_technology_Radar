from celery import Celery
from api.app.core.config import get_settings

settings = get_settings()

app = Celery(
    "tech_radar",
    broker=settings.redis_url,
    backend=settings.redis_url,
)

app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Shanghai",
    enable_utc=True,
    beat_schedule_filename="/tmp/celerybeat-schedule",
    worker_max_tasks_per_child=100,
    task_track_started=True,
    task_acks_late=True,                           # 失败可重试
    task_reject_on_worker_lost=True,
)

app.conf.beat_schedule = {
    "collect-rss": {
        "task": "scheduler.tasks.collect_rss",
        "schedule": 3600.0,
    },
    "screen-phase1": {
        "task": "scheduler.tasks.screen_phase1",
        "schedule": 900.0,
    },
    "fetch-phase2": {
        "task": "scheduler.tasks.fetch_phase2",
        "schedule": 1800.0,
    },
    "analyze-phase2": {
        "task": "scheduler.tasks.analyze_phase2",
        "schedule": 600.0,
    },
    "generate-weekly": {
        "task": "scheduler.tasks.generate_weekly",
        "schedule": 86400.0,
    },
}
