"""Direct, destination-pinned HTTPS research fetcher.

Direct connections only: resolve each hop, vet every DNS result, connect to a
vetted numeric address, and verify TLS against the original host. Live deployment requires separate security review and target-runner tests.
"""
import http.client
import ipaddress
import socket
import ssl
from urllib.parse import urljoin, urlsplit, urlunsplit


class FetchError(Exception):
    pass


def _target(url):
    try:
        if not isinstance(url, str) or any(ord(c) < 33 or ord(c) == 127 for c in url):
            raise ValueError('control or whitespace')
        p = urlsplit(url)
        if p.scheme != 'https' or not p.hostname or p.username is not None or p.password is not None or p.port not in (None, 443):
            raise ValueError('invalid HTTPS URL')
        # Zone IDs are unnecessary for global destinations and must never be
        # interpreted by a local interface. Preserve the original TLS name.
        host = p.hostname.encode('idna').decode('ascii')
        if '%' in host or '\\' in p.netloc:
            raise ValueError('invalid hostname')
        results = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
        addresses = []
        for family, socktype, proto, _, sockaddr in results:
            if family not in (socket.AF_INET, socket.AF_INET6) or socktype != socket.SOCK_STREAM:
                raise ValueError('unsupported DNS answer')
            ip = ipaddress.ip_address(sockaddr[0])
            if (ip.version == 4) != (family == socket.AF_INET):
                raise ValueError('mismatched DNS answer')
            if not ip.is_global or ip.is_multicast or ip.is_reserved or getattr(ip, 'ipv4_mapped', None):
                raise ValueError('non-public DNS answer')
            address = (str(ip), 443) if family == socket.AF_INET else (str(ip), 443, 0, 0)
            if family == socket.AF_INET6 and len(sockaddr) >= 4 and sockaddr[3] != 0:
                raise ValueError('scoped IPv6 address')
            addresses.append((family, socktype, proto, address))
        if not addresses:
            raise ValueError('empty DNS response')
        path = urlunsplit(('', '', p.path or '/', p.query, ''))
        return host, path, addresses[0]
    except Exception:
        raise FetchError('Invalid or non-public HTTPS destination') from None


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, host, address, timeout, context):
        super().__init__(host, port=443, timeout=timeout, context=context)
        self._address = address

    def connect(self):
        family, socktype, proto, sockaddr = self._address
        sock = socket.socket(family, socktype, proto)
        try:
            sock.settimeout(self.timeout)
            sock.connect(sockaddr)
            # Certificate hostname checking and SNI use the original host, not
            # the numeric endpoint. No proxy or second hostname resolution.
            self.sock = self._context.wrap_socket(sock, server_hostname=self.host)
        except Exception:
            sock.close()
            raise


def fetch(url, limit=240000, timeout=25, max_redirects=5):
    if not isinstance(limit, int) or isinstance(limit, bool) or limit <= 0 or limit > 1000000:
        raise FetchError('Invalid response limit')
    if not isinstance(max_redirects, int) or isinstance(max_redirects, bool) or not 0 <= max_redirects <= 5:
        raise FetchError('Invalid redirect limit')
    context = ssl.create_default_context()
    current = url
    for hop in range(max_redirects + 1):
        host, path, address = _target(current)
        conn = _PinnedHTTPSConnection(host, address, timeout, context)
        try:
            conn.request('GET', path, headers={'User-Agent':'NirvanaEditorialPilot/1.0', 'Accept':'text/html,application/json'})
            response = conn.getresponse()
            if response.status in (301, 302, 303, 307, 308):
                location = response.getheader('Location')
                if not location or hop == max_redirects:
                    raise FetchError('Invalid or excessive redirect')
                current = urljoin(current, location)
                continue
            if not 200 <= response.status < 300:
                raise FetchError('Public source returned an unsuccessful status')
            return current, response.read(limit).decode('utf-8', 'replace'), response.headers
        except FetchError:
            raise
        except Exception:
            raise FetchError('Public source could not be loaded') from None
        finally:
            conn.close()
    raise FetchError('Invalid or excessive redirect')"""Direct, destination-pinned HTTPS research fetcher.

Direct connections only: resolve each hop, vet every DNS result, connect to a
vetted numeric address, and verify TLS against the original host. Live deployment requires separate security review and target-runner tests.
"""
import http.client
import ipaddress
import socket
import ssl
from urllib.parse import urljoin, urlsplit, urlunsplit


class FetchError(Exception):
    pass


def _target(url):
    try:
        if not isinstance(url, str) or any(ord(c) < 33 or ord(c) == 127 for c in url):
            raise ValueError('control or whitespace')
        p = urlsplit(url)
        if p.scheme != 'https' or not p.hostname or p.username is not None or p.password is not None or p.port not in (None, 443):
            raise ValueError('invalid HTTPS URL')
        # Zone IDs are unnecessary for global destinations and must never be
        # interpreted by a local interface. Preserve the original TLS name.
        host = p.hostname.encode('idna').decode('ascii')
        if '%' in host or '\\' in p.netloc:
            raise ValueError('invalid hostname')
        results = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
        addresses = []
        for family, socktype, proto, _, sockaddr in results:
            if family not in (socket.AF_INET, socket.AF_INET6) or socktype != socket.SOCK_STREAM:
                raise ValueError('unsupported DNS answer')
            ip = ipaddress.ip_address(sockaddr[0])
            if (ip.version == 4) != (family == socket.AF_INET):
                raise ValueError('mismatched DNS answer')
            if not ip.is_global or ip.is_multicast or ip.is_reserved or getattr(ip, 'ipv4_mapped', None):
                raise ValueError('non-public DNS answer')
            address = (str(ip), 443) if family == socket.AF_INET else (str(ip), 443, 0, 0)
            if family == socket.AF_INET6 and len(sockaddr) >= 4 and sockaddr[3] != 0:
                raise ValueError('scoped IPv6 address')
            addresses.append((family, socktype, proto, address))
        if not addresses:
            raise ValueError('empty DNS response')
        path = urlunsplit(('', '', p.path or '/', p.query, ''))
        return host, path, addresses[0]
    except Exception:
        raise FetchError('Invalid or non-public HTTPS destination') from None


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, host, address, timeout, context):
        super().__init__(host, port=443, timeout=timeout, context=context)
        self._address = address

    def connect(self):
        family, socktype, proto, sockaddr = self._address
        sock = socket.socket(family, socktype, proto)
        try:
            sock.settimeout(self.timeout)
            sock.connect(sockaddr)
            # Certificate hostname checking and SNI use the original host, not
            # the numeric endpoint. No proxy or second hostname resolution.
            self.sock = self._context.wrap_socket(sock, server_hostname=self.host)
        except Exception:
            sock.close()
            raise


def fetch(url, limit=240000, timeout=25, max_redirects=5):
    if not isinstance(limit, int) or isinstance(limit, bool) or limit <= 0 or limit > 1000000:
        raise FetchError('Invalid response limit')
    if not isinstance(max_redirects, int) or isinstance(max_redirects, bool) or not 0 <= max_redirects <= 5:
        raise FetchError('Invalid redirect limit')
    context = ssl.create_default_context()
    current = url
    for hop in range(max_redirects + 1):
        host, path, address = _target(current)
        conn = _PinnedHTTPSConnection(host, address, timeout, context)
        try:
            conn.request('GET', path, headers={'User-Agent':'NirvanaEditorialPilot/1.0', 'Accept':'text/html,application/json'})
            response = conn.getresponse()
            if response.status in (301, 302, 303, 307, 308):
                location = response.getheader('Location')
                if not location or hop == max_redirects:
                    raise FetchError('Invalid or excessive redirect')
                current = urljoin(current, location)
                continue
            if not 200 <= response.status < 300:
                raise FetchError('Public source returned an unsuccessful status')
            return current, response.read(limit).decode('utf-8', 'replace'), response.headers
        except FetchError:
            raise
        except Exception:
            raise FetchError('Public source could not be loaded') from None
        finally:
            conn.close()
    raise FetchError('Invalid or excessive redirect')
