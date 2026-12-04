"""HTTP-адреса «Зарплата» (право «Сотрудники и доступ»)."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.danger import confirm_danger
from app.core.dependencies import require_permission
from app.database import get_db
from app.modules.payroll import service
from app.modules.payroll.schemas import EmployeeDetailOut, EmployeeOut, EntryIn, SalaryIn
from app.modules.users.models import User

router = APIRouter(prefix="/payroll", tags=["Зарплата"])
can_pay = require_permission("users")


@router.get("", response_model=list[EmployeeOut])
def list_employees(actor: User = Depends(can_pay), db: Session = Depends(get_db)):
    return service.list_employees(db, actor)


@router.get("/{user_id}", response_model=EmployeeDetailOut)
def detail(user_id: int, actor: User = Depends(can_pay), db: Session = Depends(get_db)):
    return service.detail(db, actor, user_id)


@router.put("/{user_id}/salary", response_model=EmployeeDetailOut)
def set_salary(user_id: int, data: SalaryIn, actor: User = Depends(can_pay), db: Session = Depends(get_db)):
    return service.set_salary(db, actor, user_id, data)


@router.post("/{user_id}/entries", response_model=EmployeeDetailOut, status_code=201)
def add_entry(user_id: int, data: EntryIn, actor: User = Depends(can_pay), db: Session = Depends(get_db)):
    return service.add_entry(db, actor, user_id, data)


@router.delete("/entries/{entry_id}", response_model=EmployeeDetailOut)
def delete_entry(entry_id: int, actor: User = Depends(can_pay), _confirmed: User = Depends(confirm_danger), db: Session = Depends(get_db)):
    return service.delete_entry(db, actor, entry_id)
