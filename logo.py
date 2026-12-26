"""Load a logo once from an address the shop owner entered: the image itself, or the shop's start page.

The image is stored locally afterwards (replies.save_signature); mails never point to this address.
Only https and only public hosts, checked again on every redirect.
"""

from __future__ import annotations

import ipaddress
import json
import re
import socket
import urllib.error
import urllib.request
from html.parser import HTMLParser
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit

from . import replies

TIMEOUT = 15
MAX_HTML = 3_000_000
AGENT = "Mozilla/5.0 (compatible; logo-loader)"


def _check_host(url: str) -> None:
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname or parts.username:
        raise replies.ReplySettingsError("logo_url: a complete address starting with https://")
    try:
        found = {info[4][0] for info in socket.getaddrinfo(parts.hostname, parts.port or 443)}
    except (OSError, UnicodeError, ValueError):
        raise replies.ReplySettingsError("logo_url: this address was not found") from None
    if not found or any(not ipaddress.ip_address(ip.split("%")[0]).is_global for ip in found):
        raise replies.ReplySettingsError("logo_url: only public web addresses are possible")


class _Redirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _check_host(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _get(url: str) -> tuple[bytes, str, str]:
    """(content, content type, final address)."""
    _check_host(url)
    request = urllib.request.Request(url, headers={
        "User-Agent": AGENT, "Accept": "image/png,image/jpeg,text/html;q=0.8"})
    try:
        with urllib.request.build_opener(_Redirects()).open(request, timeout=TIMEOUT) as response:
            kind = response.headers.get_content_type()
            limit = MAX_HTML if kind == "text/html" else replies.LOGO_MAX_BYTES
            data = response.read(limit + 1)
            return data[:limit] if kind == "text/html" else data, kind, response.geturl()
    except urllib.error.HTTPError as exc:
        raise replies.ReplySettingsError(f"logo_url: the server answered with error {exc.code}") from None
    except (urllib.error.URLError, OSError, ValueError) as exc:
        if isinstance(exc, replies.ReplySettingsError):
            raise
        raise replies.ReplySettingsError("logo_url: the address could not be loaded") from None


def _small(url: str) -> str:
    """Shopify's image server delivers any width: ask for one that is enough for a mail."""
    parts = urlsplit(url)
    if parts.hostname != "cdn.shopify.com" and "/cdn/shop/" not in parts.path:
        return url
    query = [(k, v) for k, v in parse_qsl(parts.query) if k not in ("width", "height", "crop")]
    return urlunsplit(parts._replace(query=urlencode([*query, ("width", "600")])))


class _LogoFinder(HTMLParser):
    def __init__(self):
        super().__init__()
        self.images: list[str] = []
        self.data: list[str] = []
        self._json = False

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        self._json = tag == "script" and a.get("type", "").lower() == "application/ld+json"
        if tag == "img" and "logo" in " ".join(a.get(k, "") for k in ("class", "id", "alt", "src")).lower():
            src = a.get("src") or a.get("data-src") or a.get("srcset", "").split(",")[0].split(" ")[0]
            if src and not src.startswith("data:"):
                self.images.append(src)

    def handle_data(self, data):
        if self._json:
            self.data.append(data)

    def handle_endtag(self, tag):
        if tag == "script":
            self._json = False


def _json_logos(node) -> list[str]:
    if isinstance(node, list):
        return [u for item in node for u in _json_logos(item)]
    if not isinstance(node, dict):
        return []
    logo = node.get("logo")
    logo = logo.get("url") if isinstance(logo, dict) else logo
    return ([logo] if isinstance(logo, str) and logo else []) + _json_logos(node.get("@graph"))


def find_in_page(html: str, base: str) -> list[str]:
    """Addresses of the logo on a web page: images marked as logo first, then the page's own data."""
    finder = _LogoFinder()
    finder.feed(html)
    stated = []
    for block in finder.data:
        try:
            stated += _json_logos(json.loads(block))
        except ValueError:
            continue
    urls = [urljoin(base, u) for u in finder.images + stated]
    return list(dict.fromkeys(re.sub(r"^http://", "https://", u) for u in urls))


def fetch(address: str, get=_get) -> dict:
    """{"logo": data URL, "logo_url"}. Accepts an image address or a shop page. ``logo_url`` is the address
    that was entered, not the image found there: reloading then gets the shop's current logo."""
    address = str(address or "").strip()
    if address and "://" not in address:
        address = "https://" + address
    if not replies.clean_logo_url(address):
        raise replies.ReplySettingsError("logo_url: please enter an address")
    data, kind, final = get(_small(address))
    if kind != "text/html":
        return {"logo": replies.logo_data_url(replies.check_logo(data)), "logo_url": address}
    problem = None
    for url in find_in_page(data.decode("utf-8", "replace"), final)[:3]:
        try:
            image, _, _ = get(_small(replies.clean_logo_url(url)))
            return {"logo": replies.logo_data_url(replies.check_logo(image)), "logo_url": address}
        except replies.ReplySettingsError as exc:
            problem = problem or exc
    raise problem or replies.ReplySettingsError(
        "logo_url: no logo was found on this page, enter the address of the image")
