"""Check-in recovery when the API commits and the client loses the HTTP response."""

from contextlib import closing
from datetime import timedelta

import httpx
import pytest
from fastapi.testclient import TestClient

from app.domain import TZ
from test_api import HEADERS, app, client, fresh_rate_limits, login, my_registration, post, registered_event
from test_registration_write_failures import committed_check_in
from test_registrations import clock


def drop_first_response(app, path):
    dropped_statuses = []

    async def wrapped(scope, receive, send):
        if (scope["type"] != "http" or scope["method"] != "POST"
                or scope["path"] != path or dropped_statuses):
            await app(scope, receive, send)
            return

        messages = []

        async def discard(message):
            messages.append(message)

        # Let FastAPI finish generating the response without forwarding it to the client.
        await app(scope, receive, discard)
        status, = (message["status"] for message in messages if message["type"] == "http.response.start")
        assert status == 200
        assert messages[-1]["type"] == "http.response.body"
        assert not messages[-1].get("more_body", False)
        dropped_statuses.append(status)
        raise httpx.ReadError("check-in response lost after commit")

    return wrapped, dropped_statuses


@pytest.mark.parametrize("method, operator", [
    pytest.param("SELF", "zoro", id="IT-08.02-self-response-lost"),
    pytest.param("MANUAL", "luffy", id="IT-08.03-manual-response-lost"),
])
def test_check_in_response_loss_preserves_original_record(app, client, clock, method, operator):
    event_id, registration_id = registered_event(app, client)
    self_path = f"/events/{event_id}/check-in"
    path = self_path
    if method == "MANUAL":
        login(client, operator)
        path = f"/registrations/{registration_id}/check-in"

    api_path = "/api" + path
    wrapped, dropped_statuses = drop_first_response(app, api_path)
    engine = app.state.db.engine
    with closing(TestClient(wrapped, headers=HEADERS)) as lossy, engine.connect() as observer:
        lossy.cookies.update(client.cookies)
        assert committed_check_in(observer, registration_id) == ([], [])

        with pytest.raises(httpx.ReadError, match="check-in response lost after commit"):
            lossy.post(api_path, json={})
        assert dropped_statuses == [200]

        first_commit = committed_check_in(observer, registration_id)
        check_ins, audits = first_commit
        check_in, = check_ins
        assert (check_in["operator_id"], check_in["method"]) == (operator, method)
        assert check_in["checked_at"] == clock[0]
        checked_at = int(check_in["checked_at"].replace(tzinfo=TZ).timestamp() * 1000)
        already = {"status": "ALREADY", "checkedAt": checked_at}

        # Retry later in the same window so a timestamp overwritten on retry would differ.
        clock[0] += timedelta(minutes=1)
        if method == "MANUAL":
            audit, = audits
            assert (audit["actor_id"], audit["action"], audit["outcome"], audit["occurred_at"]) == (
                operator, "MANUAL_CHECK_IN", "SUCCESS", check_in["checked_at"],
            )
            post(lossy, path, expected=409)
            row = my_registration(lossy, registration_id)
            assert (row["checkedInAt"], row["checkInMethod"]) == (checked_at, method)
            login(lossy, "zoro")
            assert post(lossy, self_path) == already
        else:
            assert audits == []
            assert post(lossy, self_path) == already

        row = my_registration(lossy, registration_id)
        assert (row["checkedInAt"], row["checkInMethod"]) == (checked_at, method)
        assert committed_check_in(observer, registration_id) == first_commit
