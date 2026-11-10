import pytest
from starlette.requests import Request
from app.client_ip import client_ip
from app.domain import Problem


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
