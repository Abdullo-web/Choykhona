"""Подготовка проверок: отдельная база <имя>_test, перед каждой проверкой таблицы создаются заново."""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

import app.models  # noqa: F401
from app.database import Base, engine, get_db
from app.main import app

TEST_DB_NAME = f"{engine.url.database}_test"
test_engine = create_engine(engine.url.set(database=TEST_DB_NAME))
TestSession = sessionmaker(bind=test_engine, expire_on_commit=False)


@pytest.fixture(scope="session", autouse=True)
def _create_test_database():
    admin = create_engine(engine.url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        if not conn.scalar(text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": TEST_DB_NAME}):
            conn.execute(text(f'CREATE DATABASE "{TEST_DB_NAME}"'))
    admin.dispose()
    yield
    test_engine.dispose()


@pytest.fixture(autouse=True)
def _fresh_tables():
    from app.modules.notifications import reminders

    reminders._cache.clear()  # база новая — id людей повторяются, старый кэш 🔔 не годится
    Base.metadata.drop_all(test_engine)
    Base.metadata.create_all(test_engine)

    def _get_test_db():
        with TestSession() as session:
            yield session

    app.dependency_overrides[get_db] = _get_test_db
    yield
    app.dependency_overrides.clear()


@pytest.fixture(autouse=True)
def _no_real_ai(monkeypatch):
    """Проверки никогда не ходят в настоящий Groq (ключ из .env тратил бы бесплатный лимит)."""
    from app.config import settings

    monkeypatch.setattr(settings, "groq_api_key", "")


@pytest.fixture(autouse=True)
def _tmp_uploads(tmp_path, monkeypatch):
    """Фото чеков в проверках — во временную папку, а не в настоящую data/uploads."""
    from app.config import settings

    monkeypatch.setattr(settings, "uploads_dir", str(tmp_path / "uploads"))


@pytest.fixture(autouse=True)
def _fake_redis(monkeypatch):
    """Учебный Redis в памяти вместо настоящего (общий для публикации и подписки)."""
    import fakeredis

    from app.common import live

    server = fakeredis.FakeServer()
    sync_client = fakeredis.FakeRedis(server=server)
    monkeypatch.setattr(live, "sync_redis", lambda: sync_client)
    monkeypatch.setattr(live, "async_redis", lambda: fakeredis.aioredis.FakeRedis(server=server))
    return sync_client


@pytest.fixture
def db():
    with TestSession() as session:
        yield session


def new_client() -> TestClient:
    """Отдельный «браузер» со своими cookie."""
    return TestClient(app, headers={"X-Reason": "test"})  # причина для удалений и отмен


@pytest.fixture
def owner() -> TestClient:
    """Клиент, вошедший как владелец (после первого запуска)."""
    client = new_client()
    r = client.post("/api/auth/setup", json={"name": "Хозяин", "login": "owner", "password": "secret1"})
    assert r.status_code == 201, r.text
    return client
