from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    app_env: str = "development"
    database_url: str = "sqlite:///./beautysalon.db"
    cors_origins: str = "http://localhost:3000"

    default_shop_name: str = "beautysalon."
    default_open_time: str = "08:00"
    default_close_time: str = "20:00"

    admin_username: str = "admin"
    admin_password: str = "beautysalon1234"
    admin_secret_key: str = "dev-secret-beautysalon-2026-change-in-prod"
    admin_token_expire_hours: int = 24

    line_mock_mode: bool = True
    line_channel_secret: str = ""
    line_channel_access_token: str = ""
    line_owner_user_id: str = ""
    line_liff_id: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> List[str]:
        return [
            origin.strip().rstrip("/")
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]


settings = Settings()
