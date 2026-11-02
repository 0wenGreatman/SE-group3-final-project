"""Send-only Gmail REST transport. Never log provider responses or credentials."""
import base64
from email import policy

import httpx

TOKEN_URL = "https://oauth2.googleapis.com/token"
SEND_URL = "https://gmail.googleapis.com/gmail/v1/users/me/messages/send"


class GmailDeliveryError(Exception):
    pass


def send_gmail(message, settings, *, client=None):
    """Refresh for this delivery; retries are owned by the durable outbox."""
    try:
        if client is None:
            with httpx.Client(timeout=10, follow_redirects=False) as session:
                return send_gmail(message, settings, client=session)
        response = client.post(TOKEN_URL, data={
            "client_id": settings.gmail_client_id,
            "client_secret": settings.gmail_client_secret,
            "refresh_token": settings.gmail_refresh_token,
            "grant_type": "refresh_token",
        })
        response.raise_for_status()
        token = response.json()["access_token"]
        if not isinstance(token, str) or not token.strip():
            raise ValueError()
        raw = base64.urlsafe_b64encode(message.as_bytes(policy=policy.SMTP)).decode("ascii")
        response = client.post(SEND_URL, headers={"Authorization": "Bearer " + token}, json={"raw": raw})
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict) or not isinstance(payload.get("id"), str) or not payload["id"]:
            raise ValueError()
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        raise GmailDeliveryError("Gmail delivery failed") from None
