import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI

from app.db.database import engine, Base
from app.api.webhooks import router as webhooks_router
from app.api.campaigns import router as campaigns_router
from app.core.config import settings

# Logging Setup
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("main")

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application Lifespan Event:
    Automatically creates all database tables on startup.
    """
    logger.info("Initializing database tables...")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables initialized successfully.")
    yield
    logger.info("Shutting down application resources...")
    await engine.dispose()

app = FastAPI(
    title=settings.PROJECT_NAME,
    description="AI-Powered WhatsApp Lead Routing & Marketing Automation Backend",
    version="1.0.0",
    lifespan=lifespan
)

# Register API Routers
app.include_router(webhooks_router, prefix="/api")
app.include_router(campaigns_router, prefix="/api")

@app.get("/health", tags=["Health"])
async def health_check():
    """Health check endpoint."""
    return {"status": "ok", "service": settings.PROJECT_NAME}
