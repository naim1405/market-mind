from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


class Settings(BaseSettings):
    APP_NAME:str = "Market Mind AI"
    DEBUG: bool = True
    PORT: int = 8000
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    # db
    DB_HOST: str = "db"
    DB_PORT: int = 5432
    DB_USER: str = "postgres"
    DB_PASSWORD: SecretStr = SecretStr(secret_value="postgres")
    DB_NAME: str = "market_mind_ai"
    DB_SCHEMA: str = "public"


    # meta
    META_APP_ID: str
    META_REDIRECT_URI: str ="http://localhost:8000/api/v1/auth/facebook/callback"
    META_APP_SECRET: str
    META_APP_CONFIG_ID: str
    META_WEBHOOK_TOKEN: str

    FRONTEND_URL: str = "http://localhost:3000"

    # jwt
    JWT_SECRET: SecretStr = Field(min_length=32)
    JWT_REFRESH_SECRET: SecretStr = Field(min_length=32)
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_MINUTES: int = 30
    REFRESH_TOKEN_DAYS: int = 7
    MCP_TOKEN_DAYS: int = 90

    # llm
    AI_PROVIDER:str="google_genai"
    AI_API_KEY:str
    AI_MODEL:str="gemini-3.5-flash-lite"

    # local embedder, if empty switch to google embedding api
    EMBEDDINGS_URL: str | None = None
    # google embedder
    EMBEDDING_MODEL: str = "gemini-embedding-001"
    EMBEDDING_DIM: int = 768

    # cloudinary (product images, uploaded straight from the browser)
    CLOUDINARY_CLOUD_NAME: str
    CLOUDINARY_API_KEY: str
    CLOUDINARY_API_SECRET: SecretStr

    # redis
    #
    REDIS_URL: str
    TASK_RESULT_TTL: int = 86400

    # Platform admin: regular user prompoted to admin during startup
    ADMIN_EMAIL: str | None = None

    # Api url for Oauth
    API_URL: str = "http://localhost:8000"

    @property
    def DATABASE_URL(self) -> URL:
        return URL.create(
            drivername="postgresql+asyncpg",
            username=self.DB_USER,
            password=self.DB_PASSWORD.get_secret_value(),
            host=self.DB_HOST,
            port=self.DB_PORT,
            database=self.DB_NAME,
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
