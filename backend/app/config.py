from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

ALLOWED_MODELS = ("deepseek-flash", "deepseek-v4-pro")


class Settings(BaseSettings):
    database_url: str = "mysql+pymysql://root:root@127.0.0.1:3306/deepseek_chat?charset=utf8mb4"
    jwt_secret: str = "dev-secret-change-me"
    jwt_expire_days: int = 7
    deepseek_base_url: str = "https://api.deepseek.com"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
