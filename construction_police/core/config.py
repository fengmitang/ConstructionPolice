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
    qdrant_url: AnyHttpUrl = Field(
        default="http://qdrant:6333",
        validation_alias="QDRANT_URL",
    )
    qdrant_timeout: float = Field(default=10, gt=0, validation_alias="QDRANT_TIMEOUT")
    qdrant_rule_collection: str = Field(
        default="construction_police_rules",
        min_length=1,
        validation_alias="QDRANT_RULE_COLLECTION",
    )
    qdrant_dense_vector_name: str = Field(
        default="dense",
        min_length=1,
        validation_alias="QDRANT_DENSE_VECTOR_NAME",
    )
    qdrant_dense_vector_size: int = Field(
        default=1024,
        gt=0,
        le=65536,
        validation_alias="QDRANT_DENSE_VECTOR_SIZE",
    )
    qdrant_upsert_batch_size: int = Field(
        default=64,
        ge=1,
        le=1000,
        validation_alias="QDRANT_UPSERT_BATCH_SIZE",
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
