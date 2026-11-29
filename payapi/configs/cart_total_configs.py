import http

import pydantic

from .http_configs import EndpointConfig, HttpServiceConfig, RetryConfig


class CartTotalServiceConfig(HttpServiceConfig):
    """The existing service that calculates how much to pay for a cart"""

    base_url: pydantic.HttpUrl = pydantic.HttpUrl('http://localhost:8001')
    cart_total: EndpointConfig = EndpointConfig(
        path='/carts/total',
        # A POST that only calculates, so it is safe to retry
        retry=RetryConfig(allowed_methods={http.HTTPMethod.POST}),
    )
