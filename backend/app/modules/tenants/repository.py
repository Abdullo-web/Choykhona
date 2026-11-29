"""Работа с таблицей чайхан."""
from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.modules.tenants.models import Tenant


class TenantRepository:
    def __init__(self, db: Session):
        self.db = db

    def any_exists(self) -> bool:
        return self.db.scalar(select(exists().where(Tenant.id.isnot(None))))

    def add(self, tenant: Tenant) -> Tenant:
        self.db.add(tenant)
        self.db.flush()
        return tenant
