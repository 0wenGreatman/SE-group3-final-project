"""Client identity for direct serving or Railway's HTTP edge (not a TCP proxy)."""
from ipaddress import ip_address

from .domain import require


def client_ip(request, source="direct"):
    if source == "direct":
        return request.client.host if request.client else "unknown"
    # Railway overwrites X-Real-IP at its HTTP edge. Never use X-Forwarded-For,
    # whose client-supplied prefix must not become a rate-limit identity.
    values = request.headers.getlist("x-real-ip")
    require(len(values) == 1, "無法確認連線來源，請稍後再試", 503)
    try:
        value = values[0].strip()
        if "%" in value:
            raise ValueError()
        address = ip_address(value)
    except ValueError:
        require(False, "無法確認連線來源，請稍後再試", 503)
    return str(getattr(address, "ipv4_mapped", None) or address)
