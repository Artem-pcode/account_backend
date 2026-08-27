import secrets

from fastapi import Header, HTTPException, status

from .config import settings


async def require_api_key(x_api_key: str = Header(..., alias="X-API-Key")) -> str:
    for key in settings.api_keys:
        if secrets.compare_digest(x_api_key, key):
            return x_api_key
    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Неверный или отсутствующий X-API-Key")
