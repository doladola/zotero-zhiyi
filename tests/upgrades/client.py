"""Restricted test transport. Never connect to a host supplied by the feed."""
from http.client import HTTPSConnection
from urllib.parse import urljoin, urlsplit


def fetch(url, servers, context, limit, timeout=3):
    origins = {s.base: s.server_port for s in servers}
    seen = set()
    for _ in range(4):
        if url in seen:
            raise ValueError("Redirect loop")
        seen.add(url)
        parsed = urlsplit(url)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        if origin not in origins or parsed.query or parsed.fragment or "\\" in url:
            raise ValueError("Unapproved test URL")
        conn = HTTPSConnection("127.0.0.1", origins[origin], context=context, timeout=timeout)
        try:
            conn.request("GET", parsed.path or "/")
            with conn.getresponse() as response:
                if response.status in (301, 302, 303, 307, 308):
                    locations = response.headers.get_all("Location", [])
                    if len(locations) != 1 or not locations[0]:
                        raise ValueError("Missing or ambiguous redirect")
                    url = urljoin(url, locations[0])
                    continue
                if response.status != 200:
                    raise ValueError("Unexpected HTTP status")
                lengths = response.headers.get_all("Content-Length", [])
                if (response.getheader("Transfer-Encoding") is not None or len(lengths) != 1
                        or not lengths[0].isascii() or not lengths[0].isdigit()
                        or not 0 < int(lengths[0]) <= limit):
                    raise ValueError("Invalid response size")
                body = response.read(limit + 1)
                if len(body) != int(lengths[0]):
                    raise ValueError("Truncated response")
                return body
        finally:
            conn.close()
    raise ValueError("Too many redirects")
