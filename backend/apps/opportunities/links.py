import hashlib
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


def normalized_link(url):
    if not url:
        return ""
    parts = urlsplit(url)
    pairs = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
             if not k.lower().startswith("utm_") and k.lower() not in {"fbclid", "gclid"}]
    host = (parts.hostname or "").lower().rstrip(".")
    if parts.port and (parts.scheme, parts.port) not in {("https", 443), ("http", 80)}:
        host += f":{parts.port}"
    return urlunsplit((parts.scheme.lower(), host, parts.path.rstrip("/") or "/", urlencode(sorted(pairs)), ""))


def link_key(url):
    return hashlib.sha256(normalized_link(url).encode()).hexdigest() if url else ""


def social_host(host):
    return any(host == domain or host.endswith("." + domain)
               for domain in ("facebook.com", "fb.com", "fb.me", "linkedin.com", "lnkd.in"))
