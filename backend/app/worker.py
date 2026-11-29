"""Фоновые задачи (Celery). Сейчас — ежедневная резервная копия базы в 03:00 по Душанбе.
Хранятся последние N автоматических копий (BACKUPS_KEEP), ручные копии не трогаются.
Позже сюда же — вечерний отчёт в Telegram."""
import logging
import os
import subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from celery import Celery
from celery.schedules import crontab
from sqlalchemy.engine import make_url

from app.config import settings

log = logging.getLogger(__name__)
AUTO_PREFIX = "auto_"

celery = Celery("chaikhana", broker=settings.redis_url)
celery.conf.timezone = settings.default_timezone
celery.conf.beat_schedule = {
    "daily-backup": {"task": "app.worker.backup_database", "schedule": crontab(hour=3, minute=0)},
}


def backup_path(now: datetime) -> Path:
    return Path(settings.backups_dir) / f"{AUTO_PREFIX}{now:%Y-%m-%d_%H-%M}.dump"


def remove_old_backups(folder: Path, keep: int) -> list[Path]:
    """Удаляет старые автоматические копии, оставляя `keep` последних. Возвращает удалённые."""
    autos = sorted(folder.glob(f"{AUTO_PREFIX}*.dump"))
    old = autos[:-keep] if keep > 0 else autos
    for path in old:
        path.unlink(missing_ok=True)
    return old


@celery.task(name="app.worker.backup_database")
def backup_database() -> str:
    """pg_dump всей базы в data/backups. Сначала пишет во временный файл — оборванная копия не останется."""
    url = make_url(settings.database_url)
    target = backup_path(datetime.now(ZoneInfo(settings.default_timezone)))
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(".partial")
    env = {**os.environ, "PGPASSWORD": url.password or ""}
    command = ["pg_dump", "-h", url.host, "-p", str(url.port or 5432), "-U", url.username, "-Fc",
               "-f", str(partial), url.database]
    subprocess.run(command, env=env, check=True, capture_output=True, timeout=600)
    partial.rename(target)
    removed = remove_old_backups(target.parent, settings.backups_keep)
    log.info("Резервная копия: %s (%d КБ), удалено старых: %d", target.name, target.stat().st_size // 1024, len(removed))
    return str(target)
