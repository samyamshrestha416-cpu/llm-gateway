from pydantic_settings import BaseSettings,SettingsConfigDict
from pydantic import Field 
class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env",extra = "ignore")

    gemini_api_key : str
    default_model : str = "gemini-3.5-flash-lite"
    max_retries : int = 4

    #part 3
    database_url :str
    secret_key :str = Field(min_length=32)
    access_token_minutes: int = 30
    max_history_messages : int = 20

settings = Settings()
# run to check :uv run python -c "from app.config import settings; print(settings.default_model)"