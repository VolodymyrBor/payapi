import http

import pydantic

from .http_configs import EndpointConfig, HttpServiceConfig, RetryConfig


class PaymentProviderServiceConfig(HttpServiceConfig):
    """The external payment provider that charges the cards"""

    base_url: pydantic.HttpUrl = pydantic.HttpUrl('http://localhost:8002')
    charge: EndpointConfig = EndpointConfig(
        path='/charges',
        # A POST, safe to retry only because it carries an `Idempotency-Key`: the provider charges a key once
        retry=RetryConfig(allowed_methods={http.HTTPMethod.POST}),
    )
