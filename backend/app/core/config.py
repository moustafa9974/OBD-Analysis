from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    DATABASE_URL: str = "sqlite:///./obd_insurance.db"
    API_PREFIX: str = "/api/v1"
    GITHUB_TOKEN: str = ""

    class Config:
        env_file = ".env"

settings = Settings()
