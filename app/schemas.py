import uuid

from pydantic import BaseModel, Field

class StatusCreate(BaseModel):
    name: str
    parent_id: int | None = None


class StatusOut(BaseModel):
    id: int
    code: str
    name: str
    parent_id: int | None

    model_config = {"from_attributes": True}


class AccountCreate(BaseModel):
    email: str
    email_password: str
    username: str
    account_password: str
    status_id: int | None = None


class AccountBulkCreate(BaseModel):
    accounts: list[AccountCreate]


class AccountLineImport(BaseModel):
    lines: list[str]


class AccountPublic(BaseModel):
    id: int
    email: str
    email_password: str
    username: str
    account_password: str
    status_id: int

    model_config = {"from_attributes": True}


class AccountCountOut(BaseModel):
    status_id: int
    total: int
    available: int


class ClaimRequest(BaseModel):
    status_id: int
    count: int = Field(gt=0, le=1000)


class ClaimResponse(BaseModel):
    claim_token: uuid.UUID
    accounts: list[AccountPublic]


class FinalizeItem(BaseModel):
    account_id: int
    action: str
    new_status_id: int | None = None


class FinalizeRequest(BaseModel):
    claim_token: uuid.UUID
    results: list[FinalizeItem]


class FinalizeResultItem(BaseModel):
    account_id: int
    ok: bool
    detail: str | None = None


class FinalizeResponse(BaseModel):
    results: list[FinalizeResultItem]
