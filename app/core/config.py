import os
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    PROJECT_NAME: str = "GSK SmartLeadHub"
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL", 
        "postgresql+asyncpg://postgres:postgres@localhost:5432/smartleadhub"
    )
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    N8N_WEBHOOK_URL: str = os.getenv("N8N_WEBHOOK_URL", "http://n8n:5678/webhook/webhook/lead-sync")
    
    # Meta WhatsApp Cloud API credentials
    WHATSAPP_PHONE_NUMBER_ID: str = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "")
    WHATSAPP_ACCESS_TOKEN: str = os.getenv("WHATSAPP_ACCESS_TOKEN", "")
    WHATSAPP_VERSION: str = os.getenv("WHATSAPP_VERSION", "v19.0")

    class Config:
        env_file = ".env"
        extra = "ignore"

settings = Settings()
