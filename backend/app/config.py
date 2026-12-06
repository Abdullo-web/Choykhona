"""Настройки сервера. Значения берутся из файла .env (в корне проекта) или из переменных окружения."""
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # ../.env — когда сервер запускают из папки backend; .env — запасной вариант.
    model_config = SettingsConfigDict(env_file=("../.env", ".env"), extra="ignore")

    database_url: str
    jwt_secret: str
    jwt_days: int = 30  # сколько дней живёт вход
    cookie_name: str = "crm_session"
    cookie_secure: bool = False  # true — когда сайт работает по HTTPS
    docs_enabled: bool = True  # Swagger /docs (на настоящем сервере выключаем)
    cors_origins: str = "http://localhost:5173,http://localhost:3000"
    default_timezone: str = "Asia/Dushanbe"
    # Защита от подбора пароля. Блокируем ТОГО, КТО подбирает (его адрес), а не сам логин —
    # иначе чужой человек мог бы 8 раз ввести неверный пароль и закрыть вход хозяину.
    login_max_attempts: int = 8  # неверных попыток к одному логину с одного адреса
    login_max_attempts_ip: int = 30  # неверных попыток с одного адреса ко ВСЕМ логинам (перебор логинов)
    login_max_attempts_total: int = 100  # к одному логину со всех адресов (подбор с многих адресов сразу)
    login_block_minutes: int = 10  # на сколько минут блокировать
    uploads_dir: str = "../data/uploads"  # фото чеков (в Docker — /data/uploads)
    max_photo_mb: int = 4
    redis_url: str = "redis://localhost:6380/0"  # «почтовый ящик» для живых прав и фоновых задач
    backups_dir: str = "../data/backups"  # резервные копии (в Docker — /backups)
    backups_keep: int = 14  # сколько последних автоматических копий хранить
    # AI-помощник (кнопка внизу). Ключ — бесплатно на console.groq.com → API Keys. Пусто — отвечает только про программу, поиском по инструкции.
    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"  # список моделей: console.groq.com/docs/models
    helpbot_user_hourly: int = 30  # вопросов в час на человека
    helpbot_tenant_daily: int = 300  # вопросов в день на чайхану

    @field_validator("jwt_secret")
    @classmethod
    def _strong_secret(cls, value: str) -> str:
        """С коротким или примерным секретом вход можно подделать — такой сервер не запускаем."""
        if len(value) < 32 or "change-me" in value:
            raise ValueError("JWT_SECRET слишком простой: нужна длинная случайная строка (см. README)")
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
