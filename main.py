import logging
from contextlib import asynccontextmanager
from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.middleware.gzip import GZipMiddleware

import db_models  # noqa: F401
import audit_eventmodel  # noqa: F401
import feature_store_models  # noqa: F401
from ai_routes import router as ai_router
from auth import router as auth_router
from db_base import Base
from db_session import get_engine
from marketplace_azure import router as marketplace_router
from payments import router as payments_router
from Payroll_preview import router as payroll_preview_router
from schedules import router as schedules_router
from time_entries import router as time_entries_router

logging.basicConfig(
	level=logging.INFO,
	format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)

@asynccontextmanager
async def lifespan(_app: FastAPI):
	engine = get_engine()
	Base.metadata.create_all(bind=engine)
	yield


from sqlalchemy.exc import OperationalError
from db_session import get_engine

app = FastAPI(title="Workforce System of Engagement", lifespan=lifespan)
app.add_middleware(GZipMiddleware, minimum_size=500)


@app.middleware("http")
async def add_request_timing(request: Request, call_next):
	request_id = str(uuid4())
	start = perf_counter()
	response = await call_next(request)
	duration_ms = (perf_counter() - start) * 1000

	response.headers["X-Request-Id"] = request_id
	response.headers["X-Process-Time-Ms"] = f"{duration_ms:.2f}"
	logging.info(
		"request_complete method=%s path=%s status=%s duration_ms=%.2f request_id=%s",
		request.method,
		request.url.path,
		response.status_code,
		duration_ms,
		request_id,
	)
	return response


@app.get("/healthz")
def healthz() -> dict:
	return {"status": "ok"}


# Readiness endpoint: checks DB connectivity
@app.get("/readyz")
def readyz() -> dict:
	try:
		engine = get_engine()
		with engine.connect() as conn:
			conn.execute("SELECT 1")
		return {"status": "ready"}
	except OperationalError:
		return {"status": "not ready", "db": "unreachable"}

app.include_router(auth_router, prefix="/api/v1/auth", tags=["Auth"])
app.include_router(marketplace_router, prefix="/api/v1/marketplace", tags=["Azure Marketplace"])
app.include_router(payments_router, prefix="/api/v1/payments", tags=["Payments"])
app.include_router(schedules_router, prefix="/api/v1/schedules", tags=["Schedules"])
app.include_router(time_entries_router, prefix="/api/v1/time", tags=["Time"])
app.include_router(payroll_preview_router, prefix="/api/v1/payroll", tags=["Payroll Preview"])
app.include_router(ai_router, prefix="/api/v1/ai", tags=["AI"])

