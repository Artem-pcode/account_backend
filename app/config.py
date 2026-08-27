from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = Field(alias="DATABASE_URL")

    api_keys_raw: str = Field(alias="API_KEYS")

    encryption_key: str = Field(alias="ENCRYPTION_KEY")

    reservation_timeout_minutes: int = Field(default=30, alias="RESERVATION_TIMEOUT_MINUTES")

    model_config = SettingsConfigDict(env_file=".env", populate_by_name=True, extra="ignore")

    @property
    def api_keys(self) -> list[str]:
        return [k.strip() for k in self.api_keys_raw.split(",") if k.strip()]


settings = Settings()
