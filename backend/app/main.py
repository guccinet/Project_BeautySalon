import asyncio
from contextlib import asynccontextmanager, suppress
import logging

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import settings
from app.database import Base, SessionLocal, engine, ensure_schema_columns, get_db
from app.routers import admin, line_webhook, public
from app.services.reminder_service import process_due_reminders
from app.services.seed import seed_initial_data

logger = logging.getLogger("beautysalon.scheduler")


async def _reminder_loop() -> None:
    while True:
        try:
            with SessionLocal() as db:
                sent_ids = process_due_reminders(db)
                if sent_ids:
                    logger.info("Sent 30-min reminders for bookings: %s", sent_ids)
        except Exception as exc:
            logger.warning("Reminder scheduler error: %s", exc)
        await asyncio.sleep(60)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    ensure_schema_columns(engine)
    with SessionLocal() as db:
        seed_initial_data(db)

    reminder_task = asyncio.create_task(_reminder_loop())
    try:
        yield
    finally:
        reminder_task.cancel()
        with suppress(asyncio.CancelledError):
            await reminder_task


app = FastAPI(
    title="beautysalon. Queue & Loyalty API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(public.router)
app.include_router(admin.auth_router)
app.include_router(admin.router)
app.include_router(line_webhook.router)


@app.get("/health")
def health_check(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "connected", "line_mock_mode": settings.line_mock_mode}
