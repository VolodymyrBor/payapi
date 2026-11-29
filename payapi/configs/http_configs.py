import http

import httpx_retries
import pydantic

from payapi.core import annotations


class RetryConfig(pydantic.BaseModel):
    """When and how often a request to an endpoint is retried"""

    total: pydantic.NonNegativeInt = 3  # Retries after the first attempt
    backoff_factor: pydantic.NonNegativeFloat = 0.5  # Waits up to `backoff_factor * 2 ** retry` seconds (jittered)
    max_backoff_wait: pydantic.PositiveFloat = 5  # Seconds, the longest wait between two attempts
    status_forcelist: set[http.HTTPStatus] = {  # Responses that are retried, besides timeouts and network errors
        http.HTTPStatus.TOO_MANY_REQUESTS,
        http.HTTPStatus.BAD_GATEWAY,
        http.HTTPStatus.SERVICE_UNAVAILABLE,
        http.HTTPStatus.GATEWAY_TIMEOUT,
    }
    allowed_methods: set[http.HTTPMethod] = {  # Methods that are retried, by default the idempotent ones
        http.HTTPMethod.GET,
        http.HTTPMethod.HEAD,
        http.HTTPMethod.PUT,
        http.HTTPMethod.DELETE,
        http.HTTPMethod.OPTIONS,
        http.HTTPMethod.TRACE,
    }

    def to_retry(self) -> httpx_retries.Retry:
        return httpx_retries.Retry(
            total=self.total,
            backoff_factor=self.backoff_factor,
            max_backoff_wait=self.max_backoff_wait,
            status_forcelist=self.status_forcelist,
            allowed_methods=self.allowed_methods,
        )


class EndpointConfig(pydantic.BaseModel):
    path: annotations.NotEmptyStr  # Relative to the service `base_url`, e.g. `/carts/total`
    retry: RetryConfig = RetryConfig()


class HttpServiceConfig(pydantic.BaseModel):
    """An HTTP service. Subclasses add an `EndpointConfig` field per endpoint."""

    base_url: pydantic.HttpUrl
    timeout: pydantic.PositiveFloat = 5  # Seconds, for each attempt
