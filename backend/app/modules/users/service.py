"""Бизнес-правила сотрудников: создание, изменение, мягкое удаление и все запреты из раздела 3."""
from sqlalchemy.orm import Session

from app.common.errors import AppError
from app.core.permissions import OWNER, PERMISSIONS, ROLES, effective_permissions, is_custom, sort_permissions
from app.core.security import hash_password
from app.common.live import notify_access_changed
from app.modules.journal.actions import log_action
from app.modules.users.models import User
from app.modules.users.repository import UserRepository
from app.modules.users.schemas import RoleInfo, RolesOut, UserCreate, UserOut, UserUpdate


def to_out(user: User) -> UserOut:
    return UserOut(
        id=user.id, name=user.name, login=user.login, role=user.role,
        permissions=effective_permissions(user.role, user.permissions),
        is_custom=is_custom(user.role, user.permissions),
        shift_start=user.shift_start, shift_end=user.shift_end, is_active=user.is_active,
    )


def roles_info() -> RolesOut:
    return RolesOut(permissions=PERMISSIONS, roles=[RoleInfo(key=k, permissions=v) for k, v in ROLES.items()])


def list_users(db: Session, actor: User) -> list[UserOut]:
    return [to_out(u) for u in UserRepository(db).list_in_tenant(actor.tenant_id)]


def _check_can_grant(actor: User, role: str, old_perms: set[str], new_perms: set[str]) -> None:
    """Нельзя выдать роль «Владелец» или право, которого нет у самого себя."""
    if actor.role == OWNER:
        return
    if role == OWNER:
        raise AppError(403, "cannot_grant")
    actor_perms = set(effective_permissions(actor.role, actor.permissions))
    if not (new_perms - old_perms) <= actor_perms:
        raise AppError(403, "cannot_grant")


def create_user(db: Session, actor: User, data: UserCreate) -> UserOut:
    repo = UserRepository(db)
    if repo.login_taken(data.login):
        raise AppError(409, "login_taken")
    perms = ROLES[data.role] if data.permissions is None else data.permissions
    perms = effective_permissions(data.role, perms)
    _check_can_grant(actor, data.role, set(), set(perms))
    user = repo.add(
        User(
            tenant_id=actor.tenant_id, name=data.name, login=data.login, login_lower=data.login.lower(),
            password_hash=hash_password(data.password), role=data.role, permissions=perms,
            shift_start=data.shift_start, shift_end=data.shift_end, is_active=data.is_active,
        )
    )
    log_action(db, actor, "user_create", {"name": user.name, "login": user.login, "role": user.role,
                                          "permissions": len(user.permissions)})
    db.commit()
    return to_out(user)


def _get_target(db: Session, actor: User, user_id: int) -> User:
    target = UserRepository(db).get_in_tenant(actor.tenant_id, user_id)
    if not target:
        raise AppError(404, "not_found")
    if target.role == OWNER and actor.role != OWNER:
        raise AppError(403, "forbidden")  # владельца может менять только владелец
    return target


def _hhmm(t) -> str | None:
    return t.strftime("%H:%M") if t else None


def _snapshot(u: User) -> dict:
    return {"name": u.name, "login": u.login, "role": u.role, "permissions": sorted(u.permissions),
            "shift": f"{_hhmm(u.shift_start)}–{_hhmm(u.shift_end)}" if u.shift_start and u.shift_end else None,
            "active": u.is_active}


def _diff(old: dict, new: dict) -> dict:
    """Что поменялось у сотрудника: «было → стало»; у прав — какие добавили и какие сняли."""
    changes = {}
    for key in ("name", "login", "role", "shift", "active"):
        if old[key] != new[key]:
            changes[key] = [old[key], new[key]]
    added = sorted(set(new["permissions"]) - set(old["permissions"]))
    removed = sorted(set(old["permissions"]) - set(new["permissions"]))
    if added or removed:
        changes["permissions"] = {"added": added, "removed": removed,
                                  "count": [len(old["permissions"]), len(new["permissions"])]}
    return changes


def update_user(db: Session, actor: User, user_id: int, data: UserUpdate) -> UserOut:
    repo = UserRepository(db)
    target = _get_target(db, actor, user_id)
    sent = data.model_fields_set

    new_role = data.role if "role" in sent and data.role else target.role
    if "permissions" in sent and data.permissions is not None:
        new_perms = data.permissions
    elif new_role != target.role:
        new_perms = ROLES[new_role]
    else:
        new_perms = target.permissions
    new_perms = effective_permissions(new_role, new_perms)
    new_active = data.is_active if "is_active" in sent and data.is_active is not None else target.is_active

    access_changed = (
        new_role != target.role or set(new_perms) != set(target.permissions) or new_active != target.is_active
    )
    shift_changed = ("shift_start" in sent and data.shift_start != target.shift_start) or (
        "shift_end" in sent and data.shift_end != target.shift_end
    )
    if target.id == actor.id and (access_changed or shift_changed):
        raise AppError(403, "cannot_change_self")  # нельзя отключить, понизить себя или снять себе смену
    if target.role == OWNER and new_role != OWNER and repo.count_owners(actor.tenant_id) <= 1:
        raise AppError(409, "last_owner")
    if access_changed:
        _check_can_grant(actor, new_role, set(target.permissions), set(new_perms))

    if "login" in sent and data.login and data.login.lower() != target.login_lower:
        if repo.login_taken(data.login, exclude_id=target.id):
            raise AppError(409, "login_taken")
    before = _snapshot(target)
    if "login" in sent and data.login:
        target.login, target.login_lower = data.login, data.login.lower()
    if "name" in sent and data.name:
        target.name = data.name
    if "shift_start" in sent:
        target.shift_start = data.shift_start
    if "shift_end" in sent:
        target.shift_end = data.shift_end
    if "password" in sent and data.password:
        target.password_hash = hash_password(data.password)
        target.token_version += 1  # все его входы закрываются
    target.role, target.permissions, target.is_active = new_role, sort_permissions(new_perms), new_active
    changes = _diff(before, _snapshot(target))
    if "password" in sent and data.password:
        changes["password"] = True
    if changes:
        log_action(db, actor, "user_update", {"name": target.name, "changes": changes})
    db.commit()
    if changes:
        notify_access_changed(target.id)  # у сотрудника кнопки обновятся сразу (или его выкинет)
    return to_out(target)


def delete_user(db: Session, actor: User, user_id: int) -> None:
    """Мягкое удаление: пропадает из списка и не может войти, но имя в старых записях остаётся."""
    repo = UserRepository(db)
    target = _get_target(db, actor, user_id)
    if target.id == actor.id:
        raise AppError(403, "cannot_change_self")
    if target.role == OWNER and repo.count_owners(actor.tenant_id) <= 1:
        raise AppError(409, "last_owner")
    target.is_deleted = True
    target.is_active = False
    target.token_version += 1
    log_action(db, actor, "user_delete", {"name": target.name, "login": target.login})
    db.commit()
    notify_access_changed(target.id)
