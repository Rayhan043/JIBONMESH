from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "sqlite:///./jibonmesh.db"
    secret_key: str = Field(min_length=1)
    sync_api_key: str = Field(min_length=1)
    admin_username: str = Field(min_length=1)
    admin_password: str = Field(min_length=1)
    model_dir: str = "models"
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    token_expire_minutes: int = 720

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
