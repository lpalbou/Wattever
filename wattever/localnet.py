"""Requests to inference servers on this computer or the local network.

Two Windows behaviours distort or break measurements of local servers:
- A system proxy (VPN clients, Clash, Fiddler, corporate settings) is read from the registry by urllib and also
  applied to 127.0.0.1 and private addresses, so local requests fail or take a detour.
- "localhost" resolves to ::1 first. Most local servers listen on IPv4 only, and Windows retries a refused
  connection for about two seconds before trying 127.0.0.1. Every benchmark request opens a new connection,
  so each one would carry that delay in its time to first token.
`install()` makes urllib bypass proxies for loopback and private hosts, and on Windows sends localhost requests
to 127.0.0.1 when a server listens there. Remote endpoints keep the system proxy.
"""
import ipaddress
import socket
import sys
import threading
import time
import urllib.parse
import urllib.request

_LOCAL_NAMES = {"localhost", "localhost.localdomain"}
_probe_cache = {}
_probe_lock = threading.Lock()


def is_local_host(host):
    """Loopback, private, link-local or a bare local name (no dots)."""
    host = (host or "").strip("[]").lower()
    if not host: return False
    if host in _LOCAL_NAMES or host.endswith(".localhost") or host.endswith(".local") or "." not in host and ":" not in host:
        return True
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return False
    return address.is_loopback or address.is_private or address.is_link_local


def _ipv4_listening(port, timeout=0.25):
    key = port
    with _probe_lock:
        cached = _probe_cache.get(key)
        if cached and time.monotonic() - cached[1] < 30: return cached[0]
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=timeout):
            result = True
    except OSError:
        result = False
    with _probe_lock: _probe_cache[key] = (result, time.monotonic())
    return result


class LocalProxyBypass(urllib.request.ProxyHandler):
    """The system proxy for remote hosts only."""
    def proxy_open(self, req, proxy, type):
        if is_local_host(urllib.parse.urlsplit(req.full_url).hostname): return None
        return super().proxy_open(req, proxy, type)


class WindowsLocalhost(urllib.request.BaseHandler):
    """Sends http://localhost:PORT to 127.0.0.1 when an IPv4 server listens there (Windows only)."""
    handler_order = 100  # Before the proxy handler, so the rewritten host is what it sees.
    windows = sys.platform == "win32"

    def http_request(self, req):
        parts = urllib.parse.urlsplit(req.full_url)
        if self.windows and (parts.hostname or "").lower() == "localhost":
            port = parts.port or (443 if parts.scheme == "https" else 80)
            if parts.scheme == "http" and _ipv4_listening(port):
                req.add_unredirected_header("Host", parts.netloc)
                req.full_url = urllib.parse.urlunsplit(parts._replace(netloc="127.0.0.1:%d" % port))
        return req


def handlers():
    """Handlers for urllib.request.build_opener that keep local requests direct."""
    return [WindowsLocalhost(), LocalProxyBypass()]


def install():
    """Make plain urllib.request.urlopen calls use the local-aware handlers."""
    urllib.request.install_opener(urllib.request.build_opener(*handlers()))
