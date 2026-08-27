from functools import lru_cache

from pydantic import AnyHttpUrl, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "ConstructionPolice"
    environment: str = "development"
    debug: bool = False
    log_level: str = "INFO"
    cad_parser_url: AnyHttpUrl = Field(
        default="http://10.201.140.243:8080/api/detection/detect",
        validation_alias="CAD_PARSER_URL",
    )
    cad_parser_timeout: float = Field(
        default=60,
        gt=0,
        validation_alias="CAD_PARSER_TIMEOUT",
    )
    alignment_threshold: float = Field(
        default=0.8,
        ge=0,
        le=1,
        validation_alias="ALIGNMENT_THRESHOLD",
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="CONSTRUCTION_POLICE_",
        extra="ignore",
        populate_by_name=True,
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
