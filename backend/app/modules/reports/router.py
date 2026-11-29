"""HTTP-адрес раздела «Отчёты» (право «reports»)."""
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import require_permission
from app.database import get_db
from app.modules.reports.schemas import ReportOut
from app.modules.reports.service import build_report
from app.modules.users.models import User

router = APIRouter(prefix="/reports", tags=["Отчёты"])


@router.get("", response_model=ReportOut)
def report(date_from: date = Query(...), date_to: date = Query(...),
           actor: User = Depends(require_permission("reports")), db: Session = Depends(get_db)):
    return build_report(db, actor, date_from, date_to)
