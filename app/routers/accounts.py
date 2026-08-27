from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from .. import crud, schemas
from ..database import get_session
from ..security import require_api_key

router = APIRouter(prefix="/accounts", tags=["accounts"], dependencies=[Depends(require_api_key)])

@router.post("", response_model=schemas.AccountPublic, status_code=201)
async def create_account(payload: schemas.AccountCreate, session: AsyncSession = Depends(get_session)):
    account = await crud.create_account(
        session, payload.email, payload.email_password, payload.username, payload.account_password,
        payload.status_id,
    )
    return crud.account_to_public_dict(account)


@router.post("/bulk", response_model=list[schemas.AccountPublic], status_code=201)
async def create_accounts_bulk(payload: schemas.AccountBulkCreate, session: AsyncSession = Depends(get_session)):
    accounts = await crud.create_accounts_bulk(session, payload.accounts)
    return [crud.account_to_public_dict(a) for a in accounts]


@router.post("/bulk-from-lines", response_model=list[schemas.AccountPublic], status_code=201)
async def create_accounts_from_lines(
    payload: schemas.AccountLineImport,
    status_id: int | None = Query(default=None, description="Статус для всех строк, если не задан — дефолтный"),
    session: AsyncSession = Depends(get_session),
):
    items: list[schemas.AccountCreate] = []
    errors: list[str] = []

    for i, raw_line in enumerate(payload.lines, start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(":")
        if len(parts) != 4:
            errors.append(f"строка {i}: ожидалось 4 поля через ':', получено {len(parts)}")
            continue
        email, email_password, username, account_password = parts
        items.append(schemas.AccountCreate(
            email=email, email_password=email_password, username=username,
            account_password=account_password, status_id=status_id,
        ))

    if errors:
        raise HTTPException(status_code=422, detail={"parse_errors": errors})
    if not items:
        return []

    accounts = await crud.create_accounts_bulk(session, items, status_id)
    return [crud.account_to_public_dict(a) for a in accounts]


@router.get("/count", response_model=schemas.AccountCountOut)
async def count_accounts(status_id: int, session: AsyncSession = Depends(get_session)):
    return await crud.count_accounts(session, status_id)


@router.get("", response_model=list[schemas.AccountPublic])
async def list_accounts(
    status_id: int,
    limit: int = Query(default=50, gt=0, le=1000, description="Сколько вернуть за раз"),
    offset: int = Query(default=0, ge=0),
    available_only: bool = Query(default=True, description="Только незарезервированные (для просмотра пула)"),
    session: AsyncSession = Depends(get_session),
):
    accounts = await crud.list_accounts(session, status_id, limit, offset, available_only)
    return [crud.account_to_public_dict(a) for a in accounts]


@router.get("/{account_id}", response_model=schemas.AccountPublic)
async def get_account(account_id: int, session: AsyncSession = Depends(get_session)):
    account = await crud.get_account_by_id(session, account_id)
    if account is None:
        raise HTTPException(status_code=404, detail="Аккаунт не найден")
    return crud.account_to_public_dict(account)


@router.get("/by-email/{email}", response_model=schemas.AccountPublic)
async def get_account_by_email(email: str, session: AsyncSession = Depends(get_session)):
    account = await crud.get_account_by_email(session, email)
    if account is None:
        raise HTTPException(status_code=404, detail="Аккаунт не найден")
    return crud.account_to_public_dict(account)


@router.post("/claim", response_model=schemas.ClaimResponse)
async def claim_accounts(payload: schemas.ClaimRequest, session: AsyncSession = Depends(get_session)):
    claim_token, accounts = await crud.claim_accounts(session, payload.status_id, payload.count)
    return {
        "claim_token": claim_token,
        "accounts": [crud.account_to_public_dict(a) for a in accounts],
    }


@router.post("/finalize", response_model=schemas.FinalizeResponse)
async def finalize_claim(payload: schemas.FinalizeRequest, session: AsyncSession = Depends(get_session)):
    results = await crud.finalize_claim(session, payload.claim_token, payload.results)
    return {"results": results}
