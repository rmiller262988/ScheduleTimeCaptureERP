import os
from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from config import settings
from db_base import Base

_SCHEMA_READY = False


@lru_cache(maxsize=4)
def get_engine(database_url: str | None = None):
	url = database_url or settings.DATABASE_URL
	if database_url is None and "PYTEST_CURRENT_TEST" in os.environ:
		# Keep tests self-contained and independent from external database state.
		url = "sqlite+pysqlite:///./.pytest_app.db"
	if not url:
		# Default to in-memory SQLite for local and test safety.
		url = "sqlite+pysqlite:///:memory:"
	connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
	engine_kwargs = {"future": True, "connect_args": connect_args}
	if url == "sqlite+pysqlite:///:memory:":
		engine_kwargs["poolclass"] = StaticPool
	return create_engine(url, **engine_kwargs)


@lru_cache(maxsize=4)
def get_session_factory(database_url: str | None = None):
	engine = get_engine(database_url)
	return sessionmaker(autocommit=False, autoflush=False, bind=engine)


def ensure_schema_ready() -> None:
	global _SCHEMA_READY
	if _SCHEMA_READY:
		return
	import db_models  # noqa: F401
	import audit_eventmodel  # noqa: F401
	import feature_store_models  # noqa: F401

	Base.metadata.create_all(bind=get_engine())
	_SCHEMA_READY = True


def get_db():
	ensure_schema_ready()
	db = get_session_factory()()
	try:
		yield db
	except Exception:
		db.rollback()
		raise
	finally:
		db.close()
