from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', env_file_encoding='utf-8-sig', extra='ignore')
    mongo_uri: str = 'mongodb://localhost:27017'
    mongo_database: str = 'eduna'
    jwt_secret: str = ''
    teacher_invite_code: str = ''
    frontend_url: str = 'http://localhost:5173'
    api_url: str = 'http://127.0.0.1:8000'
    ollama_url: str = 'http://localhost:11434'
    llm_model: str = 'qwen3.5:4b'
    ocr_model: str = 'qwen3.5:4b'
    embedding_model: str = 'nomic-embed-text'
    storage_dir: str = 'storage'
    prediction_model_path: str = 'storage/performance-model.json'
    cookie_secure: bool = False
    smtp_host: str = ''
    smtp_port: int = 587
    smtp_user: str = ''
    smtp_password: str = ''
    smtp_from: str = ''
    smtp_starttls: bool = True


@lru_cache
def settings():
    return Settings()
