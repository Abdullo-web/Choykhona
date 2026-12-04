"""Единый формат ошибок: сервер отвечает {"code": "..."}, а сайт переводит код в текст на RU/TJ."""
import re
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


class AppError(Exception):
    """Понятная ошибка бизнес-логики: статус HTTP + код ошибки."""

    def __init__(self, status: int, code: str, **extra):
        self.status = status
        self.code = code
        self.extra = extra


HTTP_CODES = {401: "not_authenticated", 403: "forbidden", 404: "not_found", 405: "method_not_allowed"}


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError):
        return JSONResponse({"code": exc.code, **exc.extra}, status_code=exc.status)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError):
        errors = exc.errors()
        fields = [".".join(str(p) for p in e["loc"][1:]) for e in errors]
        # Наши проверки называют ошибку кодом (phone_invalid, login_invalid…) — отдаём его, сайт покажет понятный текст
        reason = str((errors[0].get("ctx") or {}).get("error", "")) if errors else ""
        code = reason if re.fullmatch(r"[a-z_]{3,40}", reason) else "validation_error"
        return JSONResponse({"code": code, "fields": fields}, status_code=422)

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException):
        return JSONResponse({"code": HTTP_CODES.get(exc.status_code, "http_error")}, status_code=exc.status_code)
