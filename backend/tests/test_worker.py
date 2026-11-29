"""Проверки этапа 13: имя автоматической копии и удаление старых (ручные копии не трогаются)."""
from datetime import datetime

from app.worker import backup_path, remove_old_backups


def test_backup_name():
    assert backup_path(datetime(2026, 11, 27, 3, 0)).name == "auto_2026-11-27_03-00.dump"


def test_keeps_last_and_ignores_manual(tmp_path):
    for day in range(1, 18):
        (tmp_path / f"auto_2026-11-{day:02d}_03-00.dump").write_text("x")
    (tmp_path / "before_stage5_2026-11-26_12-24.dump").write_text("manual")
    removed = remove_old_backups(tmp_path, keep=14)
    assert [p.name for p in removed] == ["auto_2026-11-01_03-00.dump", "auto_2026-11-02_03-00.dump", "auto_2026-11-03_03-00.dump"]
    assert len(list(tmp_path.glob("auto_*.dump"))) == 14
    assert (tmp_path / "before_stage5_2026-11-26_12-24.dump").exists()
