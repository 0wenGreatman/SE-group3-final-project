"""Client identity for direct serving or explicitly trusted HTTP edges."""
from ipaddress import ip_address

from .domain import require


def client_ip(request, source="direct"):
    if source == "direct":
        return request.client.host if request.client else "unknown"
    if source not in {"railway", "cloud-run"}:
        raise ValueError("Unsupported client IP source")
    # Railway overwrites X-Real-IP. Direct Cloud Run appends the client address
    # to X-Forwarded-For; only that final hop is trusted, never its prefix.
    # Extra proxies/load balancers are not supported by this trust boundary.
    header = "x-forwarded-for" if source == "cloud-run" else "x-real-ip"
    values = request.headers.getlist(header)
    require(len(values) == 1, "無法確認連線來源，請稍後再試", 503)
    try:
        value = (values[0].rsplit(",", 1)[-1] if source == "cloud-run" else values[0]).strip()
        if "%" in value:
            raise ValueError()
        address = ip_address(value)
    except ValueError:
        require(False, "無法確認連線來源，請稍後再試", 503)
    return str(getattr(address, "ipv4_mapped", None) or address)
