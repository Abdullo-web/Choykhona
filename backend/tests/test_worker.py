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



def test_photos_archived_and_rotated(tmp_path, monkeypatch):
    import tarfile

    from app.config import settings
    from app.worker import archive_photos

    uploads = tmp_path / "uploads" / "1"
    uploads.mkdir(parents=True)
    (uploads / "check.jpg").write_bytes(b"\xff\xd8\xff photo")
    monkeypatch.setattr(settings, "uploads_dir", str(tmp_path / "uploads"))
    backups = tmp_path / "backups"
    backups.mkdir()
    dump = backups / "auto_2026-12-04_03-00.dump"
    dump.write_bytes(b"db")
    archive = archive_photos(dump)
    assert archive.name == "auto_2026-12-04_03-00_photos.tar.gz"
    with tarfile.open(archive) as tar:
        assert "uploads/1/check.jpg" in tar.getnames()
    for day in range(1, 4):  # старые архивы фото удаляются так же, как старые копии базы
        (backups / f"auto_2026-11-0{day}_03-00_photos.tar.gz").write_bytes(b"x")
    remove_old_backups(backups, keep=2)
    assert sorted(p.name for p in backups.glob("*_photos.tar.gz")) == ["auto_2026-11-03_03-00_photos.tar.gz", "auto_2026-12-04_03-00_photos.tar.gz"]
