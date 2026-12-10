from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    anthropic_api_key: str
    model: str
    cohere_api_key: str

    model_config = SettingsConfigDict(env_file=".env")

    max_input_tokens: int = 50_000

    history_budget: int = 40_000
    recent_budget: int = 4_000

    api_keys: dict[str, str] = {}

settings = Settings()