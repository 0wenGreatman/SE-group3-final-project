import pytest
from starlette.requests import Request
from app.client_ip import client_ip
from app.domain import Problem
from app.config import Settings


def request(headers=()):
    return Request({"type": "http", "client": ("127.0.0.1", 1234),
                    "headers": [(k.encode(), v.encode()) for k, v in headers]})


def test_direct_ignores_all_forwarded_headers():
    assert client_ip(request([("x-real-ip", "203.0.113.1"),
                              ("x-forwarded-for", "203.0.113.2")])) == "127.0.0.1"


@pytest.mark.parametrize("value,expected", [
    ("203.0.113.1", "203.0.113.1"),
    ("2001:db8:0::1", "2001:db8::1"),
    ("::ffff:203.0.113.1", "203.0.113.1"),
])
def test_railway_uses_canonical_edge_identity(value, expected):
    assert client_ip(request([("x-real-ip", value),
                              ("x-forwarded-for", "1.1.1.1, 8.8.8.8")]), "railway") == expected


@pytest.mark.parametrize("values", [[], [""], ["bad"], ["1.1.1.1, 2.2.2.2"],
                                     ["fe80::1%eth0"], ["1.1.1.1", "2.2.2.2"]])
def test_railway_invalid_identity_fails_closed(values):
    with pytest.raises(Problem) as error:
        client_ip(request([("x-real-ip", value) for value in values]), "railway")
    assert error.value.status == 503


@pytest.mark.parametrize("value,expected", [
    ("203.0.113.1", "203.0.113.1"),
    ("1.1.1.1, 203.0.113.1", "203.0.113.1"),
    ("spoof, 1.1.1.1,  203.0.113.1 ", "203.0.113.1"),
    (", 203.0.113.1", "203.0.113.1"),
    ("spoof, 2001:db8:0::1", "2001:db8::1"),
    ("spoof, ::ffff:203.0.113.1", "203.0.113.1"),
])
def test_cloud_run_uses_only_canonical_final_hop(value, expected):
    assert client_ip(request([("x-forwarded-for", value),
                              ("x-real-ip", "8.8.8.8")]), "cloud-run") == expected


@pytest.mark.parametrize("values", [
    [], [""], ["bad"], ["203.0.113.1,"], ["203.0.113.1,  "],
    ["203.0.113.1, bad"], ["203.0.113.1, fe80::1%eth0"],
    ["203.0.113.1:1234"], ["[2001:db8::1]"],
    ["1.1.1.1", "2.2.2.2"], ["1.1.1.1", "1.1.1.1"],
])
def test_cloud_run_invalid_identity_fails_closed(values):
    headers = [("x-forwarded-for", value) for value in values]
    headers.append(("x-real-ip", "8.8.8.8"))
    with pytest.raises(Problem) as error:
        client_ip(request(headers), "cloud-run")
    assert error.value.status == 503


@pytest.mark.parametrize("source", ["direct", "railway", "cloud-run"])
def test_supported_sources_validate(source):
    Settings(client_ip_source=source, database_url="mysql+pymysql://user@localhost/test",
             mail_transport="smtp", environment="production", dev_tools=False,
             cookie_secure=True).validate()


@pytest.mark.parametrize("source", ["", "Cloud-Run", "forwarded", "cloud-run "])
def test_unsupported_sources_refuse_startup(source):
    with pytest.raises(ValueError, match="CLIENT_IP_SOURCE must be"):
        Settings(client_ip_source=source).validate()


def test_parser_does_not_treat_unknown_source_as_railway():
    with pytest.raises(ValueError, match="Unsupported client IP source"):
        client_ip(request([("x-real-ip", "203.0.113.1")]), "unsupported")
