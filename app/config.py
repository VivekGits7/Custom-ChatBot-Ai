from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    DATABASE_URL: str
    OPENAI_API_KEY: str
    OPENAI_MODEL: str
    OPENAI_MAX_TOKEN: int

    class Config:
        env_file = "app/.env"

settings = Settings()
