"""HTTP-адрес «Скачать Excel» (право «Отчёты»)."""
from datetime import date
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.dependencies import require_permission
from app.database import get_db
from app.modules.export import service
from app.modules.users.models import User

router = APIRouter(prefix="/export", tags=["Excel"])
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@router.get("/excel")
def excel(date_from: date = Query(...), date_to: date = Query(...), lang: str = Query("ru"),
          actor: User = Depends(require_permission("reports")), db: Session = Depends(get_db)):
    data = service.build_workbook(db, actor, date_from, date_to, lang)
    name = quote(service.filename(actor, date_from, date_to))
    return Response(data, media_type=XLSX, headers={
        "Content-Disposition": f"attachment; filename=\"report.xlsx\"; filename*=UTF-8''{name}",
        "Cache-Control": "no-store",
    })
