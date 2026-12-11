from typing import Any

import httpx

from src.core.exceptions import IntegrationError

# One client per process: connections are reused and every call has a timeout.
http_client = httpx.AsyncClient(
    timeout=httpx.Timeout(10, connect=3),
    limits=httpx.Limits(max_connections=100, max_keepalive_connections=20),
    transport=httpx.AsyncHTTPTransport(retries=2),  # retries connection errors only
)


class BaseClient:
    """Base of HTTP integrations: set `base_url`, then call `self.request(...)`."""

    base_url: str

    async def request(self, method: str, path: str, **kwargs: Any) -> Any:
        try:
            response = await http_client.request(method, f"{self.base_url}{path}", **kwargs)
            response.raise_for_status()
            return response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise IntegrationError(f"{type(self).__name__} request failed") from exc
