from tasks_celery_app import celery
from webhook_delivery import deliver_webhook


@celery.task(bind=True)
def replay_export(self, export_id: int):
    # Load export payload
    # Call correct adapter
    # Update status
    return {"export_id": export_id, "status": "REPLAYED"}


@celery.task(bind=True, autoretry_for=(Exception,), retry_kwargs={"max_retries": 5})
def redeliver_webhook(
    self,
    url: str,
    payload: dict,
    signing_secret: str | None = None,
    idempotency_key: str | None = None,
) -> dict:
    """Deliver an outbound webhook with automatic retry and optional idempotency key.

    If *idempotency_key* is supplied, the key is stamped into the payload so that
    the receiving endpoint can deduplicate repeated delivery attempts.
    """
    if idempotency_key:
        payload = {**payload, "idempotency_key": idempotency_key}
    result = deliver_webhook(url=url, payload=payload, signing_secret=signing_secret)
    if not result["delivered"]:
        raise self.retry(
            exc=RuntimeError(f"webhook delivery failed: {result.get('error')}"),
            countdown=2 ** self.request.retries,
        )
    return result