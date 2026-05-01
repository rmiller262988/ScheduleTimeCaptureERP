from urllib.parse import urlsplit, urlunsplit

from celery import Celery

from config import settings


def _with_redis_db(url: str, db_index: int) -> str:
    """Return a Redis URL with its DB index path replaced safely."""
    parts = urlsplit(url)
    segments = [segment for segment in parts.path.split("/") if segment]
    if segments and segments[-1].isdigit():
        segments = segments[:-1]
    new_path = "/" + "/".join([*segments, str(db_index)])
    return urlunsplit((parts.scheme, parts.netloc, new_path, parts.query, parts.fragment))

_broker_url = settings.REDIS_URL or "redis://redis:6379/0"
# Use database 1 for the result backend to keep it separate from the app cache.
_backend_url = _with_redis_db(_broker_url, 1)

celery = Celery(
    "workforce",
    broker=_broker_url,
    backend=_backend_url,
)