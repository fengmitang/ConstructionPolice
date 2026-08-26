from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "ConstructionPolice"
    environment: str = "development"
    debug: bool = False
    log_level: str = "INFO"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="CONSTRUCTION_POLICE_",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
