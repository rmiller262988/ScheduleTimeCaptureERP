import hashlib
import hmac
import json
import time

import httpx


def _sign_payload(payload: dict, secret: str) -> str:
    body = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    digest = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def deliver_webhook(
    url: str,
    payload: dict,
    signing_secret: str | None = None,
    max_retries: int = 3,
    timeout_seconds: float = 5.0,
) -> dict:
    headers = {"content-type": "application/json"}
    if signing_secret:
        headers["x-signature"] = _sign_payload(payload, signing_secret)

    last_error = None
    for attempt in range(1, max_retries + 1):
        try:
            response = httpx.post(url, json=payload, headers=headers, timeout=timeout_seconds)
            if 200 <= response.status_code < 300:
                return {
                    "delivered": True,
                    "status_code": response.status_code,
                    "attempt": attempt,
                }

            # Retry on transient server errors.
            if response.status_code >= 500 and attempt < max_retries:
                time.sleep(0.1 * attempt)
                continue

            return {
                "delivered": False,
                "status_code": response.status_code,
                "attempt": attempt,
                "error": response.text,
            }
        except httpx.HTTPError as exc:
            last_error = str(exc)
            if attempt < max_retries:
                time.sleep(0.1 * attempt)

    return {
        "delivered": False,
        "status_code": None,
        "attempt": max_retries,
        "error": last_error or "unknown_http_error",
    }