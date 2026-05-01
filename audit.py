import json
import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from audit_eventmodel import AuditEvent

logger = logging.getLogger(__name__)


def record_audit_event(
	db: Session,
	*,
	actor: str,
	action: str,
	entity: str,
	entity_id: str | None = None,
	tenant_id: str | None = None,
	metadata: dict[str, Any] | None = None,
) -> None:
	"""Persist an audit event as best effort.

	Audit logging failures must not break business operations.
	"""
	try:
		payload = json.dumps(metadata or {}, separators=(",", ":"), sort_keys=True)
		db.add(
			AuditEvent(
				tenant_id=tenant_id,
				actor=actor,
				action=action,
				entity=entity,
				entity_id=entity_id,
				timestamp=datetime.now(timezone.utc),
				metadata_json=payload,
			)
		)
		db.commit()
	except Exception:
		db.rollback()
		logger.exception(
			"audit_event_persist_failed actor=%s action=%s entity=%s entity_id=%s",
			actor,
			action,
			entity,
			entity_id,
		)
