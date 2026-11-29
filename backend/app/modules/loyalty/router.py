"""HTTP-адреса «Карты гостей». Управлять видами карт и штампами вручную — право «loyalty».
Кассир (право «sales») может найти карту гостя, выдать новую и выдать подарок."""
from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.common.errors import AppError
from app.common import live
from app.core.dependencies import require_any_permission, require_permission
from app.database import get_db
from app.modules.loyalty import service
from app.modules.loyalty.schemas import (
    CardDetailOut, CardIn, CardOut, CardUpdate, JoinedOut, JoinIn, JoinInfoOut, ProgramIn, ProgramOut, PublicCardOut,
    StampIn,
)
from app.modules.users.models import User

router = APIRouter(prefix="/loyalty", tags=["Карты гостей"])
can_manage = require_permission("loyalty")
can_use = require_any_permission("loyalty", "sales")


@router.get("/programs", response_model=list[ProgramOut])
def list_programs(actor: User = Depends(can_use), db: Session = Depends(get_db)):
    return service.list_programs(db, actor)


@router.post("/programs", response_model=ProgramOut, status_code=201)
def create_program(data: ProgramIn, actor: User = Depends(can_manage), db: Session = Depends(get_db)):
    return service.create_program(db, actor, data)


@router.put("/programs/{program_id}", response_model=ProgramOut)
def update_program(program_id: int, data: ProgramIn, actor: User = Depends(can_manage), db: Session = Depends(get_db)):
    return service.update_program(db, actor, program_id, data)


@router.get("/cards", response_model=list[CardOut])
def list_cards(program_id: int | None = Query(None), q: str = Query("", max_length=60),
               include_hidden: bool = Query(False), actor: User = Depends(can_use), db: Session = Depends(get_db)):
    return service.list_cards(db, actor, program_id, q, include_hidden)


@router.get("/cards/by-token/{token}", response_model=CardOut)
def find_by_token(token: str, actor: User = Depends(can_use), db: Session = Depends(get_db)):
    return service.find_by_token(db, actor, token)


@router.post("/cards", response_model=CardOut, status_code=201)
def create_card(data: CardIn, actor: User = Depends(can_use), db: Session = Depends(get_db)):
    return service.create_card(db, actor, data)


@router.get("/cards/{card_id}", response_model=CardDetailOut)
def card_detail(card_id: int, actor: User = Depends(can_use), db: Session = Depends(get_db)):
    return service.card_detail(db, actor, card_id)


@router.patch("/cards/{card_id}", response_model=CardOut)
def update_card(card_id: int, data: CardUpdate, actor: User = Depends(can_manage), db: Session = Depends(get_db)):
    return service.update_card(db, actor, card_id, data)


@router.post("/cards/{card_id}/stamps", response_model=CardOut)
def manual_stamps(card_id: int, data: StampIn, actor: User = Depends(can_manage), db: Session = Depends(get_db)):
    return service.manual_stamps(db, actor, card_id, data)


@router.post("/cards/{card_id}/redeem", response_model=CardOut)
def redeem(card_id: int, actor: User = Depends(can_use), db: Session = Depends(get_db)):
    return service.redeem(db, actor, card_id)


# ---------- Для гостя: без входа ----------
public = APIRouter(prefix="/public", tags=["Карта гостя (без входа)"])
JOINS_PER_HOUR = 10


def _limit_joins(request: Request) -> None:
    """Не больше 10 новых карт в час с одного адреса — защита от мусора."""
    ip = request.client.host if request.client else "?"
    try:
        r = live.sync_redis()
        key = f"loyalty_join:{ip}"
        count = r.incr(key)
        if count == 1:
            r.expire(key, 3600)
        if count > JOINS_PER_HOUR:
            raise AppError(429, "too_many_joins")
    except AppError:
        raise
    except Exception:  # Redis недоступен — не мешаем гостю
        pass


@public.get("/cards/{token}", response_model=PublicCardOut)
def public_card(token: str, db: Session = Depends(get_db)):
    return service.public_card(db, token)


@public.get("/cards/{token}/manifest.webmanifest")
def card_manifest(token: str, db: Session = Depends(get_db)):
    """Чтобы значок на экране телефона гостя открывал именно его карту."""
    card = service.public_card(db, token)
    return JSONResponse({
        "name": f"{card.program.name_ru} · {card.tenant_name}", "short_name": card.program.name_ru[:12],
        "start_url": f"/c/{token}", "scope": f"/c/{token}", "display": "standalone",
        "background_color": "#0d1330", "theme_color": "#1b3a8c",
        "icons": [{"src": "/icon-192.png", "sizes": "192x192", "type": "image/png"},
                  {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png"}],
    }, media_type="application/manifest+json")


@public.get("/join/{token}", response_model=JoinInfoOut)
def join_info(token: str, db: Session = Depends(get_db)):
    return service.join_info(db, token)


@public.post("/join/{token}", response_model=JoinedOut, status_code=201)
def join(token: str, data: JoinIn, request: Request, db: Session = Depends(get_db)):
    service.join_info(db, token)  # сначала проверим, что карта есть — потом считаем попытку
    _limit_joins(request)
    return JoinedOut(token=service.join(db, token, data))
