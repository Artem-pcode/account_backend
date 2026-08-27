from fastapi import FastAPI

from .routers import accounts, statuses

app = FastAPI(
    title="Account Pool API",
    description="Бэкенд для хранения и выдачи аккаунтов множеству клиентов без пересечений.",
    version="1.0.0",
    openapi_url=None,
    redoc_url=None,
)

app.include_router(statuses.router)
app.include_router(accounts.router)


@app.get("/health", tags=["health"])
async def health():
    return {"status": "ok"}
