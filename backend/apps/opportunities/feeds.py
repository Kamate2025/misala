"""Read a configured HTTPS feed. Feed entries are never fetched."""
import ipaddress
import socket
import ssl
import time
from datetime import date
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import urllib3
from defusedxml import ElementTree
from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils.html import strip_tags

from .links import social_host
from .models import web_url

FIXTURE_URL = "https://walkthrough.invalid/misala-feed.xml"
MAX_BYTES = 2 * 1024 * 1024


def adapter_for(source):
    if not source.enabled or source.method != "automated" or source.kind != "rss":
        return ""
    if source.url == FIXTURE_URL:
        return "Local RSS fixture" if settings.MISALA_LOCAL_TOOLS else ""
    parts = urlsplit(source.url)
    host = (parts.hostname or "").lower().rstrip(".")
    if not host or parts.scheme != "https" or parts.username or parts.password or parts.port not in (None, 443) or social_host(host):
        return ""
    return "RSS / Atom"


def fetch_feed(url):
    start = time.monotonic()
    original = urlsplit(url).hostname
    for _ in range(3):
        dest = urlsplit(url)
        if dest.scheme != "https" or dest.hostname != original or dest.port not in (443, None) or dest.username or dest.password:
            raise ValueError("Invalid feed redirect")
        addresses = [ipaddress.ip_address(row[4][0]) for row in socket.getaddrinfo(original, 443, type=socket.SOCK_STREAM)]
        if not addresses or any(not ip.is_global or ip.is_multicast or getattr(ip, "ipv4_mapped", None) for ip in addresses):
            raise ValueError("Invalid feed destination")
        # Connect to the checked address, retaining the configured host for TLS and HTTP.
        pool = urllib3.HTTPSConnectionPool(str(addresses[0]), port=443, server_hostname=original,
                                          assert_hostname=original, cert_reqs=ssl.CERT_REQUIRED)
        try:
            path = dest.path or "/"
            if dest.query:
                path += "?" + dest.query
            response = pool.urlopen("GET", path, headers={"Host": original, "User-Agent": "MISALA-FeedReader/1.0",
                                    "Accept-Encoding": "identity"}, redirect=False, retries=False, preload_content=False,
                                    timeout=urllib3.Timeout(connect=4, read=5))
            try:
                if response.status in (301, 302, 303, 307, 308):
                    location = response.headers.get("Location")
                    if not location:
                        raise ValueError("Invalid redirect")
                    url = urljoin(url, location)
                    continue
                if response.status != 200 or response.headers.get("Content-Encoding", "identity").lower() != "identity":
                    raise ValueError("Feed unavailable")
                body = bytearray()
                while True:
                    if time.monotonic() - start > 20 or len(body) > MAX_BYTES:
                        raise ValueError("Feed limit exceeded")
                    chunk = response.read1(32768, decode_content=False)
                    if not chunk:
                        return bytes(body)
                    body.extend(chunk)
            finally:
                response.close()
        finally:
            pool.close()
    raise ValueError("Too many redirects")


def read_entries(source):
    adapter = adapter_for(source)
    if adapter == "Local RSS fixture":
        data = Path(__file__).with_name("walkthrough.xml").read_bytes()
    elif adapter == "RSS / Atom":
        data = fetch_feed(source.url)
    else:
        raise ValueError("Source has no enabled adapter")
    root = ElementTree.fromstring(data)
    name = lambda node: node.tag.rsplit("}", 1)[-1].lower()
    if name(root) not in ("rss", "feed", "rdf"):
        raise ValueError("Unrecognized feed")
    return [node for node in root.iter() if name(node) in ("item", "entry")]


def entry_fields(node):
    fields = {}
    for child in node:
        tag = child.tag.rsplit("}", 1)[-1].lower()
        text = " ".join(strip_tags("".join(child.itertext())).split())
        if tag == "link" and child.get("rel", "alternate") == "alternate":
            fields["announcement"] = child.get("href") or text
        elif tag == "category":
            fields[tag] = child.get("term") or text
        elif tag != "link":
            fields.setdefault(tag, text)

    def url(key):
        value = fields.get(key, "").strip()
        if value:
            try:
                web_url(value)
                parts = urlsplit(value)
                if len(value) > 2000 or parts.username or parts.password:
                    return ""
                _ = parts.port
            except (ValidationError, ValueError):
                return ""
        return value

    deadline = fields.get("deadline")
    if deadline:
        deadline = date.fromisoformat(deadline)
    # The ordinary RSS/Atom link is an announcement. Only an explicit apply field supplies an application URL.
    item = {"title": fields.get("title", "")[:240], "organization": fields.get("organization", "")[:200],
            "description": (fields.get("description") or fields.get("summary") or fields.get("content", ""))[:32000],
            "announcement_url": url("announcement"), "application_url": url("applicationurl"),
            "location": fields.get("location", "")[:200], "eligibility": fields.get("eligibility", "")[:8000],
            "deadline": deadline}
    identifier = fields.get("guid") or fields.get("id") or item["announcement_url"] or item["application_url"]
    if not identifier:
        raise ValueError("No stable identity")
    return identifier, fields.get("category", ""), item
