import abc
import http
from typing import Any, override

import httpx
import httpx_retries

from payapi.configs.http_configs import EndpointConfig, HttpServiceConfig

from .configurable import ConfigurableConnectionManager


class HttpClient[ConfigT: HttpServiceConfig](ConfigurableConnectionManager[ConfigT, httpx.Client], abc.ABC):
    """Connection pool to one HTTP service. Each request is retried as the config of its endpoint says."""

    def __init__(self, config: ConfigT, transport: httpx.BaseTransport | None = None):
        super().__init__(config)
        self.transport = transport

    def request(self, method: http.HTTPMethod, endpoint: EndpointConfig, **kwargs: Any) -> httpx.Response:
        """Send a request to the endpoint. `kwargs` go to `httpx.Client.request`, e.g. `json=...`.

        Raises `httpx.HTTPStatusError` for an error response and `httpx.RequestError` when the service
        can't be reached, once the retries are used up.
        """
        response = self._connected_conn.request(
            method,
            endpoint.path,
            extensions={'retry': endpoint.retry.to_retry()},
            **kwargs,
        )
        response.raise_for_status()
        return response

    @override
    def _create_connection(self) -> httpx.Client:
        return httpx.Client(
            base_url=str(self.config.base_url),
            timeout=self.config.timeout,
            transport=httpx_retries.RetryTransport(transport=self.transport or httpx.HTTPTransport()),
        )

    @override
    def close(self):
        self._connected_conn.close()
        super().close()
