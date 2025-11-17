# app/main.py (Updated - Initialize DB on startup)
from fastapi import FastAPI
from app.routers import chatbot_router
from app.logger import get_logger
from app.database import init_db


log = get_logger(__name__)
app = FastAPI(
    title="Advanced Ai Chat bot",
    description="Advanced Chat bot Ai that Give Relevant Questions with Answer and Youtube links",
    version="1.0.0",
)


@app.on_event("startup")
async def on_startup():
    log.info("🚀 Starting Advanced Ai Chat bot backend...")
    try:
        init_db()
        log.info("✅ Database initialized successfully.")
    except Exception as e:
        log.error(f"❌ Failed to initialize database: {e}")

@app.on_event("shutdown")
async def on_shutdown():
    log.info("👋 Shutting down Advanced Ai Chat bot backend...")

app.include_router(chatbot_router.router)

@app.get("/")
async def root():
    return "❇️ Welcome to the Advanced Ai Chat bot API. Visit /docs for API documentation."