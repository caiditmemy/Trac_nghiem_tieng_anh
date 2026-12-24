from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from notification_service import requestid
from notification_service.config import get_settings
from notification_service.db import engine
from notification_service.errors import register_error_handlers
from notification_service.events import Consumer
from notification_service.reminders import ReminderJob
from notification_service.routes import router

requestid.setup_logging()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Background threads: events from RabbitMQ, and the due-date reminders
    settings = get_settings()
    app.state.events = Consumer(settings.rabbitmq_url) if settings.rabbitmq_url else None
    app.state.reminders = ReminderJob(settings.reminder_interval_seconds) if settings.reminder_interval_seconds > 0 else None
    for job in (app.state.events, app.state.reminders):
        if job:
            job.start()
    yield
    for job in (app.state.events, app.state.reminders):
        if job:
            job.stop()


app = FastAPI(
    title="NamBeDe Notification Service",
    description="Thông báo cho sinh viên: bài tập mới, bài sắp hết hạn. Service chỉ nhận sự kiện từ RabbitMQ "
    "(exercise.assigned, exercise.submitted, user.deleted), không gọi service nào. Qua gateway: /api/notifications.",
    version="0.1.0",
    lifespan=lifespan,
    swagger_ui_parameters={"persistAuthorization": True},  # keep the token after a page reload
)
register_error_handlers(app)
requestid.install(app)


@app.get("/health", tags=["Hệ thống"], summary="Service và database còn chạy không (không cần token)")
def health() -> Any:
    # RabbitMQ is reported but does not make the service DOWN: events wait in the queue until it is back
    consumer = getattr(app.state, "events", None)
    events = "OFF" if consumer is None else "UP" if consumer.connected else "DOWN"
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return JSONResponse(status_code=503, content={"status": "DOWN", "db": "DOWN", "events": events})
    return {"status": "UP", "db": "UP", "events": events}


app.include_router(router)
