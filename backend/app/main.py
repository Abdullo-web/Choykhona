"""Точка входа сервера: подключает все разделы, CORS, заголовки безопасности и единый формат ошибок."""
from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

import app.models  # noqa: F401 — все таблицы и связи между ними
from app.common.errors import register_error_handlers
from app.common.request_context import current_ip
from app.config import settings
from app.database import get_db
from app.modules.assistant.router import router as assistant_router
from app.modules.auth.router import router as auth_router
from app.modules.categories.router import router as categories_router
from app.modules.guests.router import router as guests_router
from app.modules.home.router import router as home_router
from app.modules.journal.router import router as journal_router
from app.modules.live.router import router as live_router
from app.modules.loyalty.router import public as loyalty_public_router
from app.modules.loyalty.router import router as loyalty_router
from app.modules.menu.router import router as menu_router
from app.modules.money.router import router as money_router
from app.modules.inventory.router import router as inventory_router
from app.modules.payroll.router import router as payroll_router
from app.modules.export.router import router as export_router
from app.modules.kazan.router import router as kazan_router
from app.modules.kitchen.router import router as kitchen_router
from app.modules.helpbot.router import router as helpbot_router
from app.modules.reservations.router import router as reservations_router
from app.modules.verification.router import router as verification_router
from app.modules.notifications.router import admin as messages_admin_router
from app.modules.notifications.router import router as notifications_router
from app.modules.platform.router import public as platform_public_router
from app.modules.platform.router import router as platform_router
from app.modules.reports.router import router as reports_router
from app.modules.sales.router import router as sales_router
from app.modules.shifts.router import router as shifts_router
from app.modules.stock.router import router as stock_router
from app.modules.tables.router import public as tables_public_router
from app.modules.tables.router import router as tables_router
from app.modules.suppliers.router import router as suppliers_router
from app.modules.users.router import router as users_router

app = FastAPI(
    title="Чайхана CRM — API",
    version="1.0.0",
    docs_url="/docs" if settings.docs_enabled else None,
    redoc_url="/redoc" if settings.docs_enabled else None,
    openapi_url="/openapi.json" if settings.docs_enabled else None,
)

DOCS_PATHS = ("/docs", "/redoc", "/openapi.json")
# DELETE без тела: чужой сайт не может отправить его формой, а fetch с чужого сайта блокирует CORS.
JSON_METHODS = {"POST", "PUT", "PATCH"}


@app.middleware("http")
async def security_middleware(request: Request, call_next):
    current_ip.set(request.client.host if request.client else "")  # для журнала действий
    # Изменяющие запросы — только JSON: чужой сайт не сможет отправить их обычной HTML-формой.
    if request.method in JSON_METHODS and request.url.path.startswith("/api/"):
        if not request.headers.get("content-type", "").startswith("application/json"):
            return JSONResponse({"code": "json_required"}, status_code=415)
    response = await call_next(request)
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    if not request.url.path.startswith(DOCS_PATHS):  # Swagger грузит свои скрипты — ему строгая политика мешает
        response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


# CORS добавляется последним, поэтому срабатывает первым (и для ответов-ошибок тоже).
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,  # чтобы браузер отправлял cookie входа
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Content-Type"],
)
register_error_handlers(app)

app.include_router(auth_router, prefix="/api")
app.include_router(users_router, prefix="/api")
app.include_router(journal_router, prefix="/api")
app.include_router(categories_router, prefix="/api")
app.include_router(money_router, prefix="/api")
app.include_router(stock_router, prefix="/api")
app.include_router(suppliers_router, prefix="/api")
app.include_router(menu_router, prefix="/api")
app.include_router(sales_router, prefix="/api")
app.include_router(guests_router, prefix="/api")
app.include_router(home_router, prefix="/api")
app.include_router(reports_router, prefix="/api")
app.include_router(assistant_router, prefix="/api")
app.include_router(loyalty_router, prefix="/api")
app.include_router(loyalty_public_router, prefix="/api")
app.include_router(messages_admin_router, prefix="/api")  # до platform_router
app.include_router(platform_router, prefix="/api")
app.include_router(notifications_router, prefix="/api")
app.include_router(export_router, prefix="/api")
app.include_router(kazan_router, prefix="/api")
app.include_router(kitchen_router, prefix="/api")
app.include_router(helpbot_router, prefix="/api")
app.include_router(reservations_router, prefix="/api")
app.include_router(verification_router, prefix="/api")
app.include_router(platform_public_router, prefix="/api")
app.include_router(tables_router, prefix="/api")
app.include_router(shifts_router, prefix="/api")
app.include_router(inventory_router, prefix="/api")
app.include_router(payroll_router, prefix="/api")
app.include_router(tables_public_router, prefix="/api")
app.include_router(live_router)  # WebSocket /api/ws


@app.get("/api/health", tags=["Служебное"])
def health(db: Session = Depends(get_db)):
    """Проверка: сервер работает и база отвечает."""
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "ok"}
