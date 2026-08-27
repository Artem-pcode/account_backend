import datetime as dt
import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from . import models
from .config import settings
from .crypto import decrypt, encrypt

DEFAULT_ROOT_STATUS_NAME = "default"


async def ensure_default_status(session: AsyncSession) -> models.AccountStatus:
    result = await session.execute(
        select(models.AccountStatus)
        .where(models.AccountStatus.parent_id.is_(None))
        .order_by(models.AccountStatus.id)
        .limit(1)
    )
    status_obj = result.scalar_one_or_none()
    if status_obj:
        return status_obj

    status_obj = models.AccountStatus(code="1", name=DEFAULT_ROOT_STATUS_NAME, parent_id=None)
    session.add(status_obj)
    await session.commit()
    await session.refresh(status_obj)
    return status_obj


async def _next_code(session: AsyncSession, parent_id: int | None) -> str:
    if parent_id is None:
        result = await session.execute(
            select(func.count()).select_from(models.AccountStatus).where(models.AccountStatus.parent_id.is_(None))
        )
        n = result.scalar_one()
        return str(n + 1)

    parent = await session.get(models.AccountStatus, parent_id)
    if parent is None:
        raise ValueError(f"Родительский статус {parent_id} не найден")

    result = await session.execute(
        select(func.count()).select_from(models.AccountStatus).where(models.AccountStatus.parent_id == parent_id)
    )
    n = result.scalar_one()
    return f"{parent.code}.{n + 1}"


async def create_status(session: AsyncSession, name: str, parent_id: int | None) -> models.AccountStatus:
    code = await _next_code(session, parent_id)
    status_obj = models.AccountStatus(code=code, name=name, parent_id=parent_id)
    session.add(status_obj)
    await session.commit()
    await session.refresh(status_obj)
    return status_obj


async def list_statuses(session: AsyncSession) -> list[models.AccountStatus]:
    result = await session.execute(select(models.AccountStatus).order_by(models.AccountStatus.id))
    return list(result.scalars().all())


def _to_public_dict(account: models.Account) -> dict:
    return {
        "id": account.id,
        "email": account.email,
        "email_password": decrypt(account.email_password_encrypted),
        "username": account.username,
        "account_password": decrypt(account.account_password_encrypted),
        "status_id": account.status_id,
    }


account_to_public_dict = _to_public_dict


async def create_account(
    session: AsyncSession, email: str, email_password: str, username: str, account_password: str,
    status_id: int | None = None,
) -> models.Account:
    if status_id is None:
        status_id = (await ensure_default_status(session)).id

    account = models.Account(
        email=email,
        email_password_encrypted=encrypt(email_password),
        username=username,
        account_password_encrypted=encrypt(account_password),
        status_id=status_id,
    )
    session.add(account)
    await session.commit()
    await session.refresh(account)
    return account


async def create_accounts_bulk(
    session: AsyncSession, items: list, default_status_id: int | None = None,
) -> list[models.Account]:
    if default_status_id is None:
        default_status_id = (await ensure_default_status(session)).id

    accounts = [
        models.Account(
            email=item.email,
            email_password_encrypted=encrypt(item.email_password),
            username=item.username,
            account_password_encrypted=encrypt(item.account_password),
            status_id=item.status_id or default_status_id,
        )
        for item in items
    ]
    session.add_all(accounts)
    await session.commit()
    for account in accounts:
        await session.refresh(account)
    return accounts


async def get_account_by_id(session: AsyncSession, account_id: int) -> models.Account | None:
    return await session.get(models.Account, account_id)


async def get_account_by_email(session: AsyncSession, email: str) -> models.Account | None:
    result = await session.execute(select(models.Account).where(models.Account.email == email))
    return result.scalar_one_or_none()


def _stale_cutoff() -> dt.datetime:
    return dt.datetime.utcnow() - dt.timedelta(minutes=settings.reservation_timeout_minutes)


async def count_accounts(session: AsyncSession, status_id: int) -> dict:
    stale_before = _stale_cutoff()

    total = (
        await session.execute(
            select(func.count()).select_from(models.Account).where(models.Account.status_id == status_id)
        )
    ).scalar_one()

    available = (
        await session.execute(
            select(func.count())
            .select_from(models.Account)
            .where(
                models.Account.status_id == status_id,
                (models.Account.reserved_token.is_(None)) | (models.Account.reserved_at < stale_before),
            )
        )
    ).scalar_one()

    return {"status_id": status_id, "total": total, "available": available}


async def list_accounts(
    session: AsyncSession, status_id: int, limit: int, offset: int, available_only: bool = True,
) -> list[models.Account]:
    stmt = select(models.Account).where(models.Account.status_id == status_id)
    if available_only:
        stale_before = _stale_cutoff()
        stmt = stmt.where(
            (models.Account.reserved_token.is_(None)) | (models.Account.reserved_at < stale_before)
        )
    stmt = stmt.order_by(models.Account.id).limit(limit).offset(offset)
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def claim_accounts(session: AsyncSession, status_id: int, count: int) -> tuple[uuid.UUID, list[models.Account]]:
    stale_before = _stale_cutoff()

    stmt = (
        select(models.Account)
        .where(
            models.Account.status_id == status_id,
            (models.Account.reserved_token.is_(None)) | (models.Account.reserved_at < stale_before),
        )
        .order_by(models.Account.id)
        .limit(count)
        .with_for_update(skip_locked=True)
    )
    result = await session.execute(stmt)
    accounts = list(result.scalars().all())

    token = uuid.uuid4()
    if not accounts:
        return token, []

    now = dt.datetime.utcnow()
    for account in accounts:
        account.reserved_token = token
        account.reserved_at = now

    await session.commit()
    for account in accounts:
        await session.refresh(account)

    return token, accounts


async def finalize_claim(session: AsyncSession, claim_token: uuid.UUID, results: list) -> list[dict]:
    output = []

    for item in results:
        account = await session.get(models.Account, item.account_id)

        if account is None:
            output.append({"account_id": item.account_id, "ok": False, "detail": "аккаунт не найден"})
            continue

        if account.reserved_token != claim_token:
            output.append({
                "account_id": item.account_id,
                "ok": False,
                "detail": "аккаунт не зарезервирован по этому claim_token "
                          "(резерв мог истечь по таймауту или это чужой claim)",
            })
            continue

        if item.action == "delete":
            await session.delete(account)
            output.append({"account_id": item.account_id, "ok": True, "detail": "удалён"})

        elif item.action == "release":
            if item.new_status_id is not None:
                account.status_id = item.new_status_id
            account.reserved_token = None
            account.reserved_at = None
            output.append({
                "account_id": item.account_id, "ok": True,
                "detail": f"возвращён в оборот со статусом {account.status_id}",
            })

        else:
            output.append({
                "account_id": item.account_id, "ok": False,
                "detail": f"неизвестное действие '{item.action}' (ожидается 'release' или 'delete')",
            })

    await session.commit()
    return output
