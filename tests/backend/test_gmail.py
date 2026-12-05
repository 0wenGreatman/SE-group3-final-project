import base64
from dataclasses import replace
from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
import json
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from sqlalchemy import Column, DateTime, Integer, MetaData, String, Table, Text, create_engine, select

from app.config import Settings
from app.domain import now
from app.gmail import GmailDeliveryError, SEND_URL, TOKEN_URL, send_gmail
from app.mail import deliver_pending
from scripts.authorize_gmail import SCOPE, authorization_url, parse_callback, save_credentials


def gmail_settings():
    return replace(Settings(), mail_transport="gmail", gmail_sender="sender@example.com",
                   gmail_credentials_file="", gmail_client_id="client-id",
                   gmail_client_secret="test-client-secret", gmail_refresh_token="test-refresh-token",
                   database_url="mysql+pymysql://local@localhost/test", dev_tools=False, cookie_secure=True)


def message():
    value = EmailMessage()
    value["From"], value["To"], value["Subject"] = "JoinPal <sender@example.com>", "recipient@example.com", "驗證信"
    value.set_content("驗證連結：http://127.0.0.1:5173/#/verify/test-token")
    return value


def test_gmail_refresh_and_mime():
    requests = []
    def handle(request):
        requests.append(request)
        if str(request.url) == TOKEN_URL:
            values = parse_qs(request.content.decode())
            assert values["grant_type"] == ["refresh_token"]
            assert values["refresh_token"] == ["test-refresh-token"]
            return httpx.Response(200, json={"access_token": "test-access-token"})
        assert str(request.url) == SEND_URL
        assert request.headers["authorization"] == "Bearer test-access-token"
        raw = json.loads(request.content)["raw"]
        decoded = BytesParser(policy=policy.default).parsebytes(base64.urlsafe_b64decode(raw))
        assert decoded["To"] == "recipient@example.com"
        assert decoded["Subject"] == "驗證信"
        assert "/#/verify/test-token" in decoded.get_content()
        return httpx.Response(200, json={"id": "message-id"})
    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        send_gmail(message(), gmail_settings(), client=client)
    assert len(requests) == 2


@pytest.mark.parametrize("failure", ["refresh_400", "send_401", "send_429", "send_500", "timeout", "bad_json", "missing_id", "invalid_token"])
def test_gmail_errors_are_sanitized(failure):
    def handle(request):
        if failure == "timeout":
            raise httpx.ReadTimeout("sensitive-token-and-body", request=request)
        if str(request.url) == TOKEN_URL:
            if failure == "refresh_400":
                return httpx.Response(400, json={"error": "sensitive-token-and-body"})
            if failure == "invalid_token":
                return httpx.Response(200, json={"access_token": None})
            return httpx.Response(200, json={"access_token": "test-access"})
        if failure == "bad_json":
            return httpx.Response(200, text="sensitive-token-and-body")
        if failure == "missing_id":
            return httpx.Response(200, json={})
        return httpx.Response(int(failure.split("_")[1]), text="sensitive-token-and-body")
    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        with pytest.raises(GmailDeliveryError) as raised:
            send_gmail(message(), gmail_settings(), client=client)
        assert str(raised.value) == "Gmail delivery failed"


def test_http_client_setup_failure_is_sanitized(monkeypatch):
    def fail(**kwargs):
        raise ValueError("bad proxy sensitive credentials")
    monkeypatch.setattr("app.gmail.httpx.Client", fail)
    with pytest.raises(GmailDeliveryError, match="^Gmail delivery failed$"):
        send_gmail(message(), gmail_settings())


@pytest.fixture
def outbox():
    engine = create_engine("sqlite://")
    table = Table("api_mail_outbox", MetaData(), Column("mail_id", String, primary_key=True),
                  Column("recipient", String), Column("subject", String), Column("body", Text),
                  Column("created_at", DateTime), Column("sent_at", DateTime),
                  Column("attempts", Integer), Column("last_error", String))
    table.metadata.create_all(engine)
    with engine.begin() as conn:
        conn.execute(table.insert().values(mail_id="one", recipient="recipient@example.com", subject="Verify",
                                          body="secret verification link", created_at=now(), attempts=0))
    yield SimpleNamespace(engine=engine, table=lambda name: table), table
    engine.dispose()


def test_gmail_failure_retains_outbox_then_success_clears_body(outbox, monkeypatch, caplog):
    db, table = outbox
    def fail(*args):
        raise GmailDeliveryError("sensitive token")
    monkeypatch.setattr("app.mail.send_gmail", fail)
    assert deliver_pending(db, gmail_settings()) == 0
    with db.engine.connect() as conn:
        row = conn.execute(select(table)).mappings().one()
        assert row["attempts"] == 1 and row["sent_at"] is None
        assert row["body"] == "secret verification link"
        assert row["last_error"] == "Mail delivery failed"
    assert "sensitive" not in caplog.text
    sent = []
    monkeypatch.setattr("app.mail.send_gmail", lambda msg, settings: sent.append(msg))
    assert deliver_pending(db, gmail_settings()) == 1
    with db.engine.connect() as conn:
        row = conn.execute(select(table)).mappings().one()
        assert row["attempts"] == 2 and row["sent_at"] is not None
        assert row["body"] == "[delivered]" and row["last_error"] is None
    assert sent[0]["From"] == "JoinPal <sender@example.com>"
    assert deliver_pending(db, gmail_settings()) == 0


def test_exhausted_mail_is_not_sent(outbox, monkeypatch):
    db, table = outbox
    with db.engine.begin() as conn:
        conn.execute(table.update().values(attempts=20))
    monkeypatch.setattr("app.mail.send_gmail", lambda *args: pytest.fail("Must not send exhausted mail"))
    assert deliver_pending(db, gmail_settings()) == 0


def test_gmail_config_and_secret_repr(tmp_path):
    settings = gmail_settings()
    settings.validate()
    assert "test-client-secret" not in repr(settings)
    assert "test-refresh-token" not in repr(settings)
    with pytest.raises(ValueError):
        replace(settings, mail_transport="invalid").validate()
    with pytest.raises(ValueError):
        replace(settings, gmail_refresh_token="").validate()
    with pytest.raises(ValueError):
        replace(settings, gmail_sender="bad\nFrom: x").validate()
    path = tmp_path / "token.json"
    save_credentials(path, {"client_id": "file-id", "client_secret": "file-secret", "refresh_token": "file-refresh"})
    loaded = replace(settings, gmail_credentials_file=str(path))
    loaded.validate()
    assert loaded.gmail_client_id == "file-id"
    path.write_text("invalid", encoding="utf-8")
    with pytest.raises(ValueError, match="Cannot load Gmail credential file"):
        loaded.validate()


def test_oauth_pkce_scope_callback_and_storage(tmp_path):
    verifier = "a" * 64
    query = parse_qs(urlsplit(authorization_url("client", "http://127.0.0.1:8765/oauth/callback", "state", verifier, "sender@example.com")).query)
    assert query["scope"] == [SCOPE]
    assert query["code_challenge_method"] == ["S256"]
    assert query["code_challenge"] != [verifier]
    assert query["access_type"] == ["offline"]
    assert parse_callback("/oauth/callback?state=state&code=code", "state") == "code"
    for path in ("/other?state=state&code=x", "/oauth/callback?state=wrong&code=x",
                 "/oauth/callback?state=state", "/oauth/callback?state=state&state=state&code=x"):
        with pytest.raises(ValueError):
            parse_callback(path, "state")
    with pytest.raises(PermissionError):
        parse_callback("/oauth/callback?state=state&error=access_denied", "state")
    path = tmp_path / "private" / "token.json"
    save_credentials(path, {"refresh_token": "saved"})
    assert json.loads(path.read_text())["refresh_token"] == "saved"
    assert sorted(item.name for item in path.parent.iterdir()) == ["token.json"]
    with pytest.raises(FileExistsError):
        save_credentials(path, {"refresh_token": "must not replace"})
    assert json.loads(path.read_text())["refresh_token"] == "saved"


@pytest.mark.parametrize("outcome", ["ok", "denied", "timeout", "missing_refresh", "invalid_scope", "http_error", "raced_output"])
def test_authorization_lifecycle(tmp_path, monkeypatch, capsys, outcome):
    import io
    import scripts.authorize_gmail as helper
    client_file, output = tmp_path / "client.json", tmp_path / "tokens.json"
    client_file.write_text(json.dumps({"installed": {"client_id": "test-client", "client_secret": "test-secret"}}))
    monkeypatch.setattr(helper.secrets, "token_urlsafe", lambda size: "fixed-random-value")
    exchanges = []

    class FakeServer:
        def __init__(self, address, handler):
            assert address[0] == "127.0.0.1"
            self.handler, self.server_port = handler, 8765
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass
        def handle_request(self):
            handler = object.__new__(self.handler)
            suffix = "error=access_denied" if outcome == "denied" else "code=test-code"
            handler.path = "/oauth/callback?state=fixed-random-value&" + suffix
            handler.respond = lambda *args: None
            handler.do_GET()
    monkeypatch.setattr(helper, "HTTPServer", FakeServer)

    def exchange(url, **kwargs):
        exchanges.append(kwargs["data"])
        assert url == helper.TOKEN_URL
        assert kwargs["data"]["code_verifier"] == "fixed-random-value"
        if outcome == "http_error":
            raise httpx.ConnectError("secret provider details")
        if outcome == "raced_output":
            output.write_text("previous-token")
        data = {"refresh_token": "test-refresh", "scope": helper.SCOPE}
        if outcome == "missing_refresh":
            data.pop("refresh_token")
        if outcome == "invalid_scope":
            data["scope"] = None
        return httpx.Response(200, json=data, request=httpx.Request("POST", url))
    monkeypatch.setattr(helper.httpx, "post", exchange)
    if outcome == "ok":
        helper.authorize(client_file, output, "sender@example.com")
        assert json.loads(output.read_text())["refresh_token"] == "test-refresh"
    else:
        with pytest.raises((ValueError, FileExistsError)):
            helper.authorize(client_file, output, "sender@example.com", timeout=0 if outcome == "timeout" else 1)
        if outcome == "raced_output":
            assert output.read_text() == "previous-token"
        else:
            assert not output.exists()
    printed = capsys.readouterr().out
    assert "test-secret" not in printed and "test-refresh" not in printed and "test-code" not in printed
    if outcome in {"denied", "timeout"}:
        assert exchanges == []
