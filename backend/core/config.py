from pydantic_settings import BaseSettings
from functools import lru_cache
from urllib.parse import quote_plus

class Settings(BaseSettings):
    DB_HOST: str = "localhost"
    DB_PORT: int = 3306
    DB_USER: str = "root"
    DB_PASSWORD: str = "NbaPredictor@123"
    DB_NAME: str = "nba_predictor"
    SECRET_KEY: str = "change-this-secret"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    ENV: str = "development"
    FRONTEND_URL: str = "http://localhost:5173"
    DB_CONNECT_RETRIES: int = 30
    DB_CONNECT_RETRY_SECONDS: int = 2
    DB_SSL: bool = False
    DB_SSL_CA: str = ""

    # Function: DATABASE_URL
    @property
    def DATABASE_URL(self) -> str:
        password = quote_plus(self.DB_PASSWORD)
        return (f"mysql+pymysql://{self.DB_USER}:{password}"
                f"@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}")

    class Config:
        env_file = ".env"

# Function: get_settings
@lru_cache()
def get_settings() -> Settings:
    return Settings()
