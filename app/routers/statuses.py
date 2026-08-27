from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from .. import crud, schemas
from ..database import get_session
from ..security import require_api_key

router = APIRouter(prefix="/statuses", tags=["statuses"], dependencies=[Depends(require_api_key)])


@router.post("", response_model=schemas.StatusOut, status_code=201)
async def create_status(payload: schemas.StatusCreate, session: AsyncSession = Depends(get_session)):
    try:
        return await crud.create_status(session, payload.name, payload.parent_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("", response_model=list[schemas.StatusOut])
async def list_statuses(session: AsyncSession = Depends(get_session)):
    return await crud.list_statuses(session)
